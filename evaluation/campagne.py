import json 
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CIBLES={
    "postgres":"postgres",
    "kafka-consumer":"inventory-consumer",
    "panier":"cartservice",
    "reseau":"cartservice"
}
ATTENTE=90# secondes pour que les métriques se calment entre deux pannes
LIMITE=600  # secondes maximum pour réparer une panne
def kubectl(*args):
    return subprocess.run(["kubectl",*args],capture_output=True,text=True).stdout.strip()


def repare(panne):
    """Regarde l'état réel du cluster."""
    cible = CIBLES[panne]
    if panne == "reseau":
        return kubectl("get", "service", cible, "-o", "jsonpath={.spec.selector.app}") == cible
    return kubectl("get", "deployment", cible, "-o", "jsonpath={.status.availableReplicas}") == "1"  

def remettre(panne):
    """secours:remet le cluster en etat si le systeme n'a pas reussi"""
    cible=CIBLES[panne]
    if panne=="reseau":
        kubectl("patch", "service", cible, "-p", json.dumps({"spec": {"selector": {"app": cible}}}))
    else:
        kubectl("scale", "deployment", cible, "--replicas=1")
        
def archiver():
    """met les anciens journaux de cote (rien n'est supprime)"""
    dossier = ROOT / "evaluation" / "archives" / datetime.now().strftime("%Y%m%d-%H%M%S")
    for nom in ("chaos-engine/pannes.jsonl", "agents/coordinator/journal.jsonl",
                "agents/coordinator/fiabilite.json"):
        fichier = ROOT / nom
        if fichier.exists():
            dossier.mkdir(parents=True, exist_ok=True)
            fichier.rename(dossier / fichier.name)
            
def lancer(script, *args, reponse=None):
    subprocess.run([sys.executable, str(ROOT / script), *args], cwd=ROOT, input=reponse, text=True)


def main():
    tours = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    archiver()
    for panne in CIBLES:  # partir d'un cluster sain
        remettre(panne)

    for tour in range(1, tours + 1):
        for panne in CIBLES:
            print(f"\n===== Tour {tour}/{tours} : panne {panne} (attente {ATTENTE} s) =====")
            time.sleep(ATTENTE)
            lancer("chaos-engine/chaos.py", panne)
            for _ in range(30):  # attendre que la panne soit visible
                if not repare(panne):
                    break
                time.sleep(1)
            debut = time.time()
            while not repare(panne) and time.time() - debut < LIMITE:
                time.sleep(20)
                lancer("agents/coordinator/coordinator.py", reponse="o\n")  # accord simulé
            if not repare(panne):
                print(f"Échec : {panne} non réparé par le système, remise en état.")
                remettre(panne)

    print("\n===== Résultats =====")
    lancer("evaluation/evaluer.py")


if __name__ == "__main__":
    main()