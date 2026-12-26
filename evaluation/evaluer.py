"""Compare les pannes injectées avec le journal du Coordinator."""
import csv
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATTENDU = {  # la bonne réparation pour chaque panne
    "postgres": "relancer postgres",
    "kafka-consumer": "relancer inventory-consumer",
    "panier": "relancer cartservice",
    "reseau": "corriger le service cartservice",
}


def lire(chemin):
    lignes = (ROOT / chemin).read_text(encoding="utf-8").splitlines()
    return [json.loads(ligne) for ligne in lignes if ligne.strip()]


def heure(event):
    return datetime.fromisoformat(event["heure"])


def mesurer(panne, fin, journal):
    debut, attendu = heure(panne), ATTENDU[panne["panne"]]
    cible = attendu.split()[-1]
    fenetre = [e for e in journal if debut <= heure(e) < fin]
    vues = [e for e in fenetre if e.get("hypotheses")
            and any(cible in f"{h['action']} {h['cause']}" for h in e["hypotheses"])]
    decisions = [e for e in fenetre if e.get("decision") == "acceptée"]
    bonne = [e for e in decisions if e.get("action") == attendu]
    reparee = any(e.get("retabli") for e in bonne)
    # messages échangés depuis la panne jusqu'à la réparation confirmée
    limite = heure(bonne[-1]) if reparee else fin
    messages = sum(e.get("messages_a2a", 0) for e in fenetre if heure(e) <= limite)
    return {
        "panne": panne["panne"],
        "heure": panne["heure"],
        "detectee": bool(vues or bonne),
        "bonne_cause_en_premier": (vues[0]["hypotheses"][0]["action"] == attendu) if vues else "",
        "secondes_detection": int((heure(vues[0]) - debut).total_seconds()) if vues else "",
        "reparee": reparee,
        "secondes_reparation": int((heure(bonne[-1]) - debut).total_seconds()) if reparee else "",
        "actions_inutiles": len(decisions) - len(bonne),
        "messages_a2a": messages,
    }


def main():
    pannes = lire("chaos-engine/pannes.jsonl")
    journal = lire("agents/coordinator/journal.jsonl")
    fins = [heure(p) for p in pannes[1:]] + [datetime.max]
    resultats = [mesurer(p, fin, journal) for p, fin in zip(pannes, fins)]
    if not resultats:
        raise SystemExit("Aucune panne enregistrée.")

    with open(Path(__file__).with_name("resultats.csv"), "w", newline="", encoding="utf-8-sig") as f:
        ecrivain = csv.DictWriter(f, fieldnames=resultats[0].keys(), delimiter=";")
        ecrivain.writeheader()
        ecrivain.writerows(resultats)

    for r in resultats:
        print(r)
    total = len(resultats)
    print(f"\nPannes : {total}")
    print(f"Détectées : {sum(r['detectee'] for r in resultats)}/{total}")
    print(f"Réparées  : {sum(r['reparee'] for r in resultats)}/{total}")


if __name__ == "__main__":
    main()