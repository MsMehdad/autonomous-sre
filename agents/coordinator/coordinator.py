"""
COORDINATOR : Collecte (A2A) -> Classement -> Contrôle -> Accord humain
              -> Réparation -> Vérification -> Journal
"""
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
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
ALLOWED = ({f"relancer {n}" for n in DEPLOYMENTS}
           | {f"corriger le service {n}" for n in NETWORK_SERVICES}
           | {"redemarrer CoreDNS"})

# ---------- Score de confiance ----------
FIABILITE = Path(__file__).with_name("fiabilite.json")


def fiabilite(agent):
    valeurs = json.loads(FIABILITE.read_text(encoding="utf-8")) if FIABILITE.exists() else {}
    return valeurs.get(agent, 0.8)


def noter(agent, a_dit_vrai):
    valeurs = json.loads(FIABILITE.read_text(encoding="utf-8")) if FIABILITE.exists() else {}
    r = valeurs.get(agent, 0.8)
    valeurs[agent] = round(r + 0.1 * (1 - r) if a_dit_vrai else r * 0.7, 3)
    FIABILITE.write_text(json.dumps(valeurs, indent=2), encoding="utf-8")


def score(message):
    return message["confiance"] * fiabilite(message["agent"])


def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


# ---------- Collecte par A2A ----------
def collect():
    """Interroge les agents en parallèle. Un message par action proposée."""
    with ThreadPoolExecutor() as pool:
        reponses = dict(zip(AGENTS, pool.map(envoyer, AGENTS)))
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


def main():
    messages = collect()
    for m in messages:
        record(dict(m))
    for m in {m["agent"]: m for m in messages}.values():
        etat = {True: "INCIDENT", False: "ok", None: "INCONNU"}[m["incident"]]
        print(f"[{etat}] {m['agent']} (fiabilité {fiabilite(m['agent'])}) : {m['observation']}")

    incidents = sorted((m for m in messages if m["incident"]), key=score, reverse=True)
    if not incidents:
        inconnu = any(m["incident"] is None for m in messages)
        print("\nImpossible de conclure." if inconnu else "\nAucun incident détecté.")
        return

    print("\nHypothèses, de la plus probable à la moins probable :")
    for number, m in enumerate(incidents, 1):
        print(f"{number}. [{m['agent']}] {m.get('cause_probable') or m['observation']} (score {score(m):.2f})")

    for best in (m for m in incidents if m["action_proposee"]):
        action = best["action_proposee"]
        if action not in ALLOWED:
            print(f"Action non autorisée : {action}")
            continue
        target = action.split()[-1]
        if action.startswith("relancer"):  # contrôle avant d'agir
            vrai = est_arrete(target)
            noter(best["agent"], vrai)
            if not vrai:
                print(f"Rejetée : {target} n'est pas arrêté ({best['agent']} s'est trompé).")
                continue
        break
    else:
        print("Aucune réparation sûre : un humain doit examiner.")
        return

    if input(f"\nVoulez-vous {action} ? (o/n) ").strip().lower() != "o":
        record({"agent": "coordinator", "decision": "refusée", "action": action})
        print("Aucune action effectuée.")
        return

    if action.startswith("relancer"):
        subprocess.run(["kubectl", "scale", "deployment", target, "--replicas=1"], check=True)
        subprocess.run(["kubectl", "rollout", "status", f"deployment/{target}", "--timeout=90s"])
    elif action == "redemarrer CoreDNS":
        dns = ["deployment/coredns", "-n", "kube-system"]
        subprocess.run(["kubectl", "rollout", "restart", *dns], check=True)
        subprocess.run(["kubectl", "rollout", "status", *dns, "--timeout=90s"])
    else:
        patch = json.dumps({"spec": {"selector": {"app": target}}})
        subprocess.run(["kubectl", "patch", "service", target, "-p", patch], check=True)

    success = False
    for _ in range(12):  # les métriques arrivent avec un peu de retard
        time.sleep(10)
        after = [m for m in collect() if m["agent"] == best["agent"]]
        success = (all(m["incident"] is not None for m in after)
                   and not any(m["action_proposee"] == action for m in after))
        if success:
            break
    record({"agent": "coordinator", "decision": "acceptée", "action": action, "retabli": success})
    print("Réparation réussie" if success else "Non confirmée : un humain doit examiner.")


if __name__ == "__main__":
    main()