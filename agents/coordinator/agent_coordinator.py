"""
COORDINATOR - Autonomous SRE

Cycle : Collecte (A2A) -> Corrélation -> Décision -> Accord humain
        -> Remédiation -> Vérification -> Journal.
"""
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "communication/a2a"))
from client import AGENTS, envoyer


def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def collecter():
    """Interroge tous les agents en parallèle."""
    with ThreadPoolExecutor() as pool:
        return dict(zip(AGENTS, pool.map(envoyer, AGENTS)))


def correler(messages):
    """Regroupe les deployments arrêtés et les agents qui les signalent."""
    arretes = {}
    for agent, message in messages.items():
        for name in message.get("deployments_arretes", []):
            arretes.setdefault(name, []).append(agent)
    return arretes


def verifier(name, temoins):
    """Redemande l'avis des agents qui ont signalé la panne."""
    for _ in range(12):
        time.sleep(10)
        avis = [envoyer(agent) for agent in temoins]
        if all(m["incident"] is not None and name not in m.get("deployments_arretes", [])
               for m in avis):
            return True
    return False


def main():
    messages = collecter()
    for agent, message in messages.items():
        etat = {True: "INCIDENT", False: "ok", None: "INCONNU"}[message["incident"]]
        print(f"[{etat}] {agent} (confiance {message['confiance']}) : {message['observation']}")
        record(dict(message))

    arretes = correler(messages)
    if not arretes:
        if any(m["incident"] for m in messages.values()):
            print("\nIncident sans cause identifiée : aucune action automatique.")
        elif any(m["incident"] is None for m in messages.values()):
            print("\nImpossible de conclure : un agent n'a pas pu répondre.")
        else:
            print("\nAucun incident.")
        return

    for name, temoins in arretes.items():
        print(f"\nCause : {name} est arrêté (signalé par {', '.join(temoins)})")
        if messages.get("application", {}).get("incident"):
            print("Les erreurs applicatives sont traitées comme des symptômes possibles.")
        if input(f"Voulez-vous relancer {name} ? (o/n) ").strip().lower() != "o":
            record({"agent": "coordinator", "decision": "refusée", "deploiement": name})
            continue
        subprocess.run(["kubectl", "scale", "deployment", name, "--replicas=1", "-n", "default"],
                       check=True)
        success = verifier(name, temoins)
        record({"agent": "coordinator", "decision": "acceptée", "deploiement": name,
                "temoins": temoins, "retabli": success})
        print("Réparation réussie" if success else "La réparation n'a pas résolu l'incident")


if __name__ == "__main__":
    main()