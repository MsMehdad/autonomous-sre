"""
CHAOS ENGINE - injecte des pannes répétables.

Usage (depuis la racine du projet) :
    python chaos-engine/chaos.py liste
    python chaos-engine/chaos.py arret|memoire|version|reseau <deployment>
    python chaos-engine/chaos.py restaurer
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

DOSSIER = Path(__file__).parent
ETAT = DOSSIER / "pannes.json"   # de quoi annuler chaque panne
TYPES = ("arret", "memoire", "version", "reseau")


def kubectl(*arguments):
    resultat = subprocess.run(["kubectl", *arguments, "-n", "default"],
                              capture_output=True, text=True)
    if resultat.returncode != 0:
        raise SystemExit(f"Erreur kubectl : {resultat.stderr.strip()}")
    return resultat.stdout


def lire_objet(sorte, nom):
    return json.loads(kubectl("get", sorte, nom, "-o", "json"))


def scale(nom, replicas):
    kubectl("scale", "deployment", nom, f"--replicas={replicas}")


def selecteur(nom, valeur):
    """Change le sélecteur d'un Service (quels pods reçoivent le trafic)."""
    patch = json.dumps({"spec": {"selector": valeur}})
    kubectl("patch", "service", nom, "--type=merge", "-p", patch)


def preparer(type_panne, nom):
    """Lit l'état actuel, pour pouvoir le restaurer."""
    if type_panne == "reseau":
        return {"type": type_panne, "selecteur": lire_objet("service", nom)["spec"]["selector"]}
    objet = lire_objet("deployment", nom)
    return {"type": type_panne,
            "replicas": objet["spec"]["replicas"],
            "template": objet["spec"]["template"]}   # la configuration saine des pods


def injecter(type_panne, nom):
    if type_panne == "reseau":
        selecteur(nom, {"app": "panne-reseau"})   # le Service ne trouve plus de pod
        return
    scale(nom, 0)                                 # retire les anciens pods
    if type_panne == "arret":
        return
    if type_panne == "memoire":
        kubectl("set", "resources", "deployment", nom,
                "--limits=memory=8Mi", "--requests=memory=8Mi")
    else:  # version
        kubectl("set", "image", f"deployment/{nom}", "*=image-inexistante:v2")
    scale(nom, 1)                                 # démarre le pod défectueux


def annuler(nom, sauvegarde):
    if sauvegarde["type"] == "reseau":
        selecteur(nom, sauvegarde["selecteur"])
        return
    if sauvegarde["type"] != "arret":
        patch = json.dumps([{"op": "replace", "path": "/spec/template",
                             "value": sauvegarde["template"]}])
        kubectl("patch", "deployment", nom, "--type=json", "-p", patch)
    scale(nom, sauvegarde["replicas"])


def record(action, type_panne, nom):
    event = {"action": action, "type": type_panne, "deploiement": nom,
             "heure": datetime.now().isoformat(timespec="seconds")}
    with open(DOSSIER / "journal.jsonl", "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def sauver(pannes):
    ETAT.write_text(json.dumps(pannes, indent=2), encoding="utf-8")


def main():
    arguments = sys.argv[1:]
    pannes = json.loads(ETAT.read_text(encoding="utf-8")) if ETAT.exists() else {}

    if arguments == ["liste"]:
        print(kubectl("get", "deployments"))
    elif arguments == ["restaurer"]:
        for nom in list(pannes):
            annuler(nom, pannes[nom])
            record("restauration", pannes[nom]["type"], nom)
            print(f"{nom} restauré")
            del pannes[nom]
            sauver(pannes)
    elif len(arguments) == 2 and arguments[0] in TYPES:
        type_panne, nom = arguments
        if nom in pannes:
            raise SystemExit(f"{nom} a déjà une panne : lance d'abord 'restaurer'.")
        pannes[nom] = preparer(type_panne, nom)
        sauver(pannes)          # sauvegarde AVANT de casser
        injecter(type_panne, nom)
        record("panne", type_panne, nom)
        print(f"Panne '{type_panne}' injectée sur {nom}")
    else:
        raise SystemExit("Usage : python chaos.py liste | restaurer | "
                         f"{'|'.join(TYPES)} <deployment>")


if __name__ == "__main__":
    main()