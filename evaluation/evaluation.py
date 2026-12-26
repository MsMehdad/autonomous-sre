"""
EVALUATION - rejoue les mêmes pannes et mesure les résultats.

Usage (à la racine, demarrer.py arrêté) :
    python evaluation/evaluation.py [--essais 1] [--attente 90] [--centralise]

--centralise : teste uniquement l'agent centralisé.
"""
import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
sys.path.append(str(ROOT / "communication/a2a"))
from client import AGENTS
from demarrer import ACCES, attendre, ouvert

# (type de panne, service visé) ; (None, None) = aucune panne
SCENARIOS = [
    (None, None),
    ("arret", "emailservice"),
    ("memoire", "recommendationservice"),
    ("version", "currencyservice"),
    ("reseau", "cartservice"),
    ("arret", "inventory-consumer"),
    ("arret", "postgres"),
]

# configuration : variables d'environnement données aux agents
CONFIGS = {
    "multi_agents": {},
    "menteur_fausse": {"MENTEUR": "network", "MENTEUR_MODE": "fausse",
                       "MENTEUR_CIBLE": "adservice"},
    "menteur_cache": {"MENTEUR": "network", "MENTEUR_MODE": "cache"},
}


def environnement(variables):
    env = {k: v for k, v in os.environ.items() if not k.startswith("MENTEUR")}
    env.update(variables, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    return env


def lancer(commande, env, journal):
    return subprocess.Popen(commande, cwd=ROOT, env=env,
                            stdout=journal, stderr=subprocess.STDOUT)


def chaos(*arguments):
    subprocess.run([sys.executable, str(ROOT / "chaos-engine/chaos.py"), *arguments],
                   cwd=ROOT, check=True)


def coordinator(script="agents/coordinator/agent_coordinator.py"):
    """Lance le Coordinator (ou l'agent centralisé) et note à quelle seconde chaque ligne apparaît."""
    env = environnement({"AUTO": "1"})
    debut = time.time()
    processus = subprocess.Popen(
        [sys.executable, str(ROOT / script)],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace")
    lignes = []
    for ligne in processus.stdout:
        lignes.append((round(time.time() - debut, 1), ligne.strip()))
    processus.wait()
    if processus.returncode != 0:
        print("\n".join(l for _, l in lignes))
        raise SystemExit("Le Coordinator a échoué.")
    return lignes


def mesurer(lignes, cible):
    suspect = None
    resultat = {"detecte": False, "cause_identifiee": False, "temps_identification_s": "",
                "retabli": False, "actions_inutiles": 0, "fausses_alertes": 0,
                "demandes_a2a": "", "duree_s": lignes[-1][0]}
    for seconde, ligne in lignes:
        if ligne.startswith("Suspect :"):
            suspect = ligne.split()[2]
            if suspect == cible:
                resultat["detecte"] = True
        elif ligne.startswith("Cause :") and suspect == cible:
            resultat["cause_identifiee"] = True
            resultat["temps_identification_s"] = seconde
        elif ligne.startswith("Action proposée") and suspect != cible:
            resultat["actions_inutiles"] += 1
        elif ligne.startswith("Kubernetes ne confirme pas"):
            resultat["fausses_alertes"] += 1
        elif ligne == "Réparation réussie" and suspect == cible:
            resultat["retabli"] = True
        elif ligne.startswith("Demandes A2A"):
            resultat["demandes_a2a"] = int(ligne.split()[-1])
    return resultat


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--essais", type=int, default=1)
    options.add_argument("--attente", type=int, default=90)
    options.add_argument("--centralise", action="store_true")
    options = options.parse_args()

    if options.centralise:   # un seul programme : aucun serveur d'agent
        configs, serveurs = {"centralise": {}}, {}
        script = "agents/centralise/agent_centralise.py"
    else:
        configs, serveurs = CONFIGS, AGENTS
        script = "agents/coordinator/agent_coordinator.py"
    if not (ROOT / script).exists():
        raise SystemExit(f"Fichier introuvable : {script}")

    if any(ouvert(port) for port in AGENTS.values()):
        raise SystemExit("Des agents tournent déjà : arrête-les avant l'évaluation.")

    dossier = Path(__file__).parent
    (ROOT / "logs").mkdir(exist_ok=True)
    scores = ROOT / "trust/scores.json"
    if scores.exists() and not options.centralise:
        shutil.copy(scores, dossier / "scores_avant.json")

    sortie = dossier / f"resultats_{'centralise_' if options.centralise else ''}{datetime.now():%Y%m%d_%H%M}.csv"
    journal = open(ROOT / "logs/evaluation.log", "w", encoding="utf-8")
    acces, lignes_csv = [], []
    try:
        for port, commande in ACCES.items():
            if not ouvert(port):
                acces.append(lancer(commande, environnement({}), journal))
                if not attendre(port):
                    raise SystemExit(f"Port {port} inaccessible (logs/evaluation.log)")

        for config, variables in configs.items():
            if serveurs:
                scores.unlink(missing_ok=True)   # chaque configuration repart de zéro
            agents = []
            try:
                for nom, port in serveurs.items():
                    agents.append(lancer(
                        [sys.executable, str(ROOT / "communication/a2a/server.py"), nom],
                        environnement(variables), journal))
                    if not attendre(port):
                        raise SystemExit(f"Agent {nom} non démarré (logs/evaluation.log)")

                for essai in range(1, options.essais + 1):
                    for type_panne, cible in SCENARIOS:
                        nom_panne = type_panne or "aucune"
                        print(f"\n=== {config} | {nom_panne} | essai {essai} ===")
                        try:
                            if type_panne:
                                chaos(type_panne, cible)
                            time.sleep(options.attente)
                            resultat = mesurer(coordinator(script), cible)
                        finally:
                            chaos("restaurer")
                        ligne = {"config": config, "panne": nom_panne,
                                 "essai": essai, **resultat}
                        print(ligne)
                        lignes_csv.append(ligne)
                        with open(sortie, "w", newline="", encoding="utf-8-sig") as f:
                            table = csv.DictWriter(f, fieldnames=list(ligne), delimiter=";")
                            table.writeheader()
                            table.writerows(lignes_csv)
                        time.sleep(options.attente)   # laisse le cluster se rétablir
            finally:
                for p in agents:
                    p.terminate()
                    p.wait()
    finally:
        for p in acces:
            p.terminate()
        journal.close()
    print(f"\nRésultats : {sortie}")


if __name__ == "__main__":
    main()