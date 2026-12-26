"""
COORDINATOR : Collecte (A2A) -> Classement -> Contrôle -> Accord humain
              -> Réparation -> Vérification -> Journal
"""
import asyncio
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # dossier autonomous-sre
sys.path.append(str(ROOT / "communication" / "a2a"))
from client import AGENTS, envoyer  # communication A2A

DEPLOYMENTS = [
    "frontend", "cartservice", "redis-cart", "productcatalogservice",
    "checkoutservice", "paymentservice", "shippingservice", "currencyservice",
    "emailservice", "recommendationservice", "adservice",
    "order-db-service", "inventory-consumer", "notification-consumer",
    "postgres", "kafka",
]
NETWORK_SERVICES = [
    "frontend", "cartservice", "redis-cart", "productcatalogservice",
    "order-db-service", "postgres", "kafka",
]
CENTRALISE = bool(os.getenv("CENTRALISE"))  # comparaison : un seul agent, sans A2A

ALLOWED = ({f"relancer {n}" for n in DEPLOYMENTS}
           | {f"corriger le service {n}" for n in NETWORK_SERVICES}
           | {"redemarrer CoreDNS"})

# Niveaux de risque : ces actions demandent un accord, les autres sont automatiques
RISQUE_ELEVE = {"redemarrer CoreDNS"}

# ---------- Score de confiance ----------
FIABILITE = Path(__file__).with_name("fiabilite.json")


def fiabilite(agent):
    if CENTRALISE:
        return 1.0  # pas de score de confiance
    valeurs = json.loads(FIABILITE.read_text(encoding="utf-8")) if FIABILITE.exists() else {}
    return valeurs.get(agent, 0.8)


def noter(agent, a_dit_vrai):
    if CENTRALISE:
        return
    valeurs = json.loads(FIABILITE.read_text(encoding="utf-8")) if FIABILITE.exists() else {}
    r = valeurs.get(agent, 0.8)
    valeurs[agent] = round(r + 0.1 * (1 - r) if a_dit_vrai else r * 0.7, 3)
    FIABILITE.write_text(json.dumps(valeurs, indent=2), encoding="utf-8")


def score(message):
    return message["confiance"] * fiabilite(message["agent"])


def grouper(incidents):
    """Une hypothèse par action : les agents d'accord sont ses témoins."""
    groupes = {}
    for m in incidents:
        cle = m["action_proposee"] or m.get("cause_probable") or m["observation"]
        groupes.setdefault(cle, []).append(m)
    hypotheses = [{
        "cause": temoins[0].get("cause_probable") or temoins[0]["observation"],
        "action": temoins[0]["action_proposee"],
        "temoins": [m["agent"] for m in temoins],
        # plus il y a de témoins fiables, plus le score approche 1
        "score": 1 - prod(1 - score(m) for m in temoins),
    } for temoins in groupes.values()]
    return sorted(hypotheses, key=lambda h: h["score"], reverse=True)


def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def observer_centralise():
    """Un seul programme lit toutes les données, avec les mêmes règles, sans A2A."""
    from server import charger_agent, executer
    reponses = {}
    for name in AGENTS:
        try:
            reponses[name] = asyncio.run(executer(name, charger_agent(name)))
        except Exception as error:
            reponses[name] = {"incident": None, "observation": repr(error), "confiance": 0.0}
    return reponses


# ---------- Collecte par A2A ----------
def collect():
    """Interroge les agents en parallèle. Un message par action proposée."""
    if CENTRALISE:
        reponses = observer_centralise()
    else:
        with ThreadPoolExecutor() as pool:
            reponses = dict(zip(AGENTS, pool.map(envoyer, AGENTS)))
        # une demande et une réponse par agent
        record({"agent": "coordinator", "messages_a2a": 2 * len(AGENTS)})
    messages = []
    for name, m in reponses.items():
        actions = list(m.get("actions", []))
        actions += [f"relancer {d}" for d in m.get("deployments_arretes", [])
                    if f"relancer {d}" not in actions]
        for action in actions or [None]:
            messages.append({**m, "agent": name, "action_proposee": action})
    return messages


def est_arrete(name):
    sortie = subprocess.run(
        ["kubectl", "get", "deployment", name, "-o", "jsonpath={.spec.replicas}"],
        capture_output=True, text=True, check=True).stdout
    return int(sortie) == 0


# ---------- Vérification et retour arrière ----------
def kubectl(*args):
    return subprocess.run(["kubectl", *args], capture_output=True, text=True, check=True).stdout


def services_en_panne():
    """Deployments demandés mais sans aucun pod disponible."""
    pannes = set()
    for args in (["-n", "default"], ["coredns", "-n", "kube-system"]):
        data = json.loads(kubectl("get", "deployments", *args, "-o", "json"))
        for d in data.get("items", [data]):
            if d["spec"]["replicas"] > 0 and not d["status"].get("availableReplicas"):
                pannes.add(d["metadata"]["name"])
    return pannes


def reparer(action, target):
    if action.startswith("relancer"):
        kubectl("scale", "deployment", target, "--replicas=1")
        subprocess.run(["kubectl", "rollout", "status", f"deployment/{target}", "--timeout=90s"])
    elif action == "redemarrer CoreDNS":
        kubectl("rollout", "restart", "deployment/coredns", "-n", "kube-system")
        subprocess.run(["kubectl", "rollout", "status", "deployment/coredns", "-n", "kube-system",
                        "--timeout=90s"])
    else:
        kubectl("patch", "service", target, "-p", json.dumps({"spec": {"selector": {"app": target}}}))


def annuler(action, target, ancien_selecteur):
    """Défait l'action que le Coordinator vient de faire."""
    if action.startswith("relancer"):
        kubectl("scale", "deployment", target, "--replicas=0")
    elif action == "redemarrer CoreDNS":
        kubectl("rollout", "undo", "deployment/coredns", "-n", "kube-system")
    else:
        patch = [{"op": "replace", "path": "/spec/selector", "value": json.loads(ancien_selecteur)}]
        kubectl("patch", "service", target, "--type=json", "-p", json.dumps(patch))


def retabli(action, target, temoins):
    """Pour une relance, on croit le cluster et non les agents (un agent peut mentir)."""
    for _ in range(12):
        time.sleep(10)
        if action.startswith("relancer"):
            if target not in services_en_panne():
                return True
        else:  # réseau ou DNS : on redemande aux témoins
            after = [m for m in collect() if m["agent"] in temoins]
            if (all(m["incident"] is not None for m in after)
                    and not any(m["action_proposee"] == action for m in after)):
                return True
    return False


def main():
    messages = collect()
    for m in messages:
        record(dict(m))
    for m in {m["agent"]: m for m in messages}.values():
        etat = {True: "INCIDENT", False: "ok", None: "INCONNU"}[m["incident"]]
        print(f"[{etat}] {m['agent']} (fiabilité {fiabilite(m['agent'])}) : {m['observation']}")

    incidents = [m for m in messages if m["incident"]]
    if not incidents:
        inconnu = any(m["incident"] is None for m in messages)
        print("\nImpossible de conclure." if inconnu else "\nAucun incident détecté.")
        return

    hypotheses = grouper(incidents)
    print("\nHypothèses, de la plus probable à la moins probable :")
    for number, h in enumerate(hypotheses, 1):
        print(f"{number}. {h['cause']} (score {h['score']:.2f}, témoins : {', '.join(h['temoins'])})")
    record({"agent": "coordinator", "hypotheses": hypotheses})

    for h in (h for h in hypotheses if h["action"]):
        action = h["action"]
        if action not in ALLOWED:
            print(f"Action non autorisée : {action}")
            continue
        target = action.split()[-1]
        if action.startswith("relancer"):  # contrôle avant d'agir
            vrai = est_arrete(target)
            for agent in h["temoins"]:
                noter(agent, vrai)
            if not vrai:
                print(f"Rejetée : {target} n'est pas arrêté.")
                record({"agent": "coordinator", "decision": "rejetée", "action": action,
                        "temoins": h["temoins"]})
                continue
        break
    else:
        print("Aucune réparation sûre : un humain doit examiner.")
        return

    mode = "humain" if action in RISQUE_ELEVE else "automatique"
    if mode == "humain":
        if input(f"\nRisque élevé. Voulez-vous {action} ? (o/n) ").strip().lower() != "o":
            record({"agent": "coordinator", "decision": "refusée", "action": action})
            print("Aucune action effectuée.")
            return
    else:
        print(f"\nRisque faible : exécution automatique de « {action} ».")

    # état avant l'action, pour pouvoir revenir en arrière
    avant = services_en_panne()
    ancien_selecteur = (kubectl("get", "service", target, "-o", "jsonpath={.spec.selector}")
                        if action.startswith("corriger") else None)
    reparer(action, target)
    success = retabli(action, target, h["temoins"])

    # la situation a-t-elle empiré ? (un autre service est tombé après l'action)
    nouvelles = services_en_panne() - avant - {target}
    if os.getenv("SIMULER_AGGRAVATION"):  # pour démontrer le retour arrière
        nouvelles = {"panne-simulee"}
    record({"agent": "coordinator", "decision": "acceptée", "mode": mode, "action": action,
            "retabli": success and not nouvelles})
    if nouvelles:
        print(f"La situation a empiré ({', '.join(nouvelles)}) : retour arrière.")
        annuler(action, target, ancien_selecteur)
        record({"agent": "coordinator", "decision": "annulée", "action": action,
                "nouvelles_pannes": sorted(nouvelles)})
        print("Action annulée : un humain doit examiner.")
        return
    print("Réparation réussie" if success else "Non confirmée : un humain doit examiner.")


if __name__ == "__main__":
    main()