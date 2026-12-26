"""
COORDINATOR - Autonomous SRE

Cycle : Collecte (A2A) -> Hypothèses -> Diagnostic -> Confiance
        -> Accord humain (si risque élevé) -> Remédiation -> Vérification -> Journal.
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "communication/a2a"))
sys.path.append(str(ROOT / "trust"))
from client import AGENTS, envoyer as appeler
from trust import fiabilite, noter


AUTO = os.getenv("AUTO") == "1"   # mode évaluation : aucune question
APPELS = []                        # demandes A2A envoyées
TEST_ECHEC = os.getenv("TEST_ECHEC") == "1"   # simule une réparation ratée
INCONNUE = "cause inconnue"


def envoyer(agent):
    APPELS.append(agent)
    return appeler(agent)


def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def collecter():
    """Interroge tous les agents en parallèle."""
    with ThreadPoolExecutor() as pool:
        return dict(zip(AGENTS, pool.map(envoyer, AGENTS)))


def cites(message):
    """Noms des services qu'un agent met en cause."""
    noms = set(message.get("deployments_arretes", []))
    noms.update(message.get("deployments_en_probleme", []))
    observation = message.get("observation")
    if isinstance(observation, dict):           # agent network
        noms.update(observation.get("services_sans_adresse", []))
    return noms


def correler(messages):
    """Regroupe les services suspects et les agents qui les signalent."""
    suspects = {}
    for agent, message in messages.items():
        for name in cites(message):
            suspects.setdefault(name, []).append(agent)
    # le service signalé par le plus d'agents passe en premier
    return dict(sorted(suspects.items(), key=lambda s: len(s[1]), reverse=True))


def symptomes(message):
    """Services qui affichent des erreurs dans les logs (agent application)."""
    erreurs = re.search(r"erreurs=\{(.*?)\}", str(message.get("observation")))
    return set(re.findall(r"'([\w-]+)'", erreurs.group(1))) if erreurs else set()


def normaliser(scores):
    total = sum(scores.values())
    return {nom: score / total for nom, score in scores.items()}


def probabilites(messages, noms):
    """
    P(cause | preuves des agents). Chaque agent qui désigne un service ajoute
    une preuve de poids confiance x fiabilité : score = 1 - produit(1 - poids).
    """
    scores = {INCONNUE: 0.1}   # une autre cause reste toujours possible
    for nom in noms:
        doute = 1.0
        for agent, message in messages.items():
            if nom in cites(message) | symptomes(message):
                doute *= 1 - message["confiance"] * fiabilite(agent)
        scores[nom] = 1 - doute
    return normaliser(scores)


def afficher(titre, probas):
    print(f"\n{titre}")
    for nom, p in sorted(probas.items(), key=lambda h: h[1], reverse=True):
        print(f"  {nom} : {p * 100:.0f} %")


def lire(sorte, name):
    """Lit un objet Kubernetes, ou None si impossible."""
    resultat = subprocess.run(["kubectl", "get", sorte, name, "-n", "default", "-o", "json"],
                              capture_output=True, text=True)
    return json.loads(resultat.stdout) if resultat.returncode == 0 else None


def patch_selecteur(name, selecteur):
    return ["patch", "service", name, "--type=merge", "-p",
            json.dumps({"spec": {"selector": selecteur}})]


# raisons Kubernetes qui montrent un vrai échec, et pas un simple démarrage
ECHECS = {"CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull", "InvalidImageName",
          "CreateContainerError", "CreateContainerConfigError", "RunContainerError",
          "OOMKilled"}


def pods_en_echec(labels):
    """True si un pod du deployment est réellement en échec."""
    selecteur = ",".join(f"{cle}={valeur}" for cle, valeur in labels.items())
    for essai in range(3):   # un pod en boucle de crash change d'état
        resultat = subprocess.run(
            ["kubectl", "get", "pods", "-n", "default", "-l", selecteur, "-o", "json"],
            capture_output=True, text=True)
        if resultat.returncode == 0:
            for pod in json.loads(resultat.stdout)["items"]:
                for conteneur in pod["status"].get("containerStatuses", []):
                    for etat in conteneur.get("state", {}).values():
                        if etat.get("reason") in ECHECS:
                            return True
        if essai < 2:
            time.sleep(10)
    return False


def diagnostiquer(name):
    """
    Vérifie dans Kubernetes. Renvoie None (impossible), {} (service sain)
    ou la cause avec l'action, son annulation et son niveau de risque.
    """
    deployment = lire("deployment", name)
    if deployment is None:
        return None
    voulu = deployment["spec"]["replicas"]
    disponible = deployment["status"].get("availableReplicas", 0)
    scale = ["scale", "deployment", name]

    if voulu == 0:
        return {"cause": "le service est arrêté", "action": scale + ["--replicas=1"],
                "annulation": scale + ["--replicas=0"], "risque": "faible"}
    if disponible < voulu:
        if not pods_en_echec(deployment["spec"]["selector"]["matchLabels"]):
            return {"cause": "pods pas encore prêts, sans échec constaté", "action": None}
        retour = ["rollout", "undo", f"deployment/{name}"]
        return {"cause": "les nouveaux pods ne démarrent pas (version ou configuration)",
                "action": retour, "annulation": retour, "risque": "élevé"}

    service = lire("service", name)
    if service:
        actuel = service["spec"].get("selector", {}).get("app")
        attendu = deployment["spec"]["selector"]["matchLabels"].get("app")
        if attendu and actuel != attendu:
            return {"cause": "le Service vise les mauvais pods",
                    "action": patch_selecteur(name, {"app": attendu}),
                    "annulation": patch_selecteur(name, {"app": actuel}),
                    "risque": "faible"}
    return {}


def executer(commande):
    """Lance une action kubectl ; False si elle échoue."""
    return subprocess.run(["kubectl", *commande, "-n", "default"]).returncode == 0


def verifier(name, temoins):
    """Le service doit être sain et les témoins ne doivent plus le citer."""
    if TEST_ECHEC:
        return False
    for _ in range(12):
        time.sleep(10)
        avis = [envoyer(agent) for agent in temoins]
        if diagnostiquer(name) == {} and all(
                m["incident"] is not None and name not in cites(m) for m in avis):
            return True
    return False


def main():
    messages = collecter()
    for agent, message in messages.items():
        etat = {True: "INCIDENT", False: "ok", None: "INCONNU"}[message["incident"]]
        print(f"[{etat}] {agent} (confiance {message['confiance']}) : {message['observation']}")
        record(dict(message))

    suspects = correler(messages)
    noms = set(suspects).union(*(symptomes(m) for m in messages.values()))
    if not noms:
        if any(m["incident"] for m in messages.values()):
            print("\nIncident sans cause identifiée : aucune action automatique.")
        elif any(m["incident"] is None for m in messages.values()):
            print("\nImpossible de conclure : un agent n'a pas pu répondre.")
        else:
            print("\nAucun incident.")
        return

    # 1. hypothèses d'après les agents
    avant = probabilites(messages, noms)
    afficher("Hypothèses d'après les agents :", avant)

    # 2. nouvelle preuve : Kubernetes confirme (0.95) ou non (0.05)
    diagnostics = {nom: diagnostiquer(nom) for nom in noms}
    vraisemblance = {nom: 0.5 if d is None or (d and not d["action"]) else 0.95 if d else 0.05
                     for nom, d in diagnostics.items()}
    apres = normaliser({nom: p * vraisemblance.get(nom, 0.5) for nom, p in avant.items()})
    afficher("Hypothèses après vérification Kubernetes :", apres)
    record({"agent": "coordinator", "hypotheses_avant": avant, "hypotheses_apres": apres})

    for name in sorted(noms, key=lambda nom: apres[nom], reverse=True):
        temoins = suspects.get(name, [])
        # un service vu seulement dans les logs est un symptôme : on n'agit sur lui
        # que si aucun service désigné par un agent n'est en panne
        if not temoins and (not diagnostics[name] or any(diagnostics[n] for n in suspects)):
            continue
        diagnostic = diagnostiquer(name)   # état actuel, après les réparations précédentes

        print(f"\nSuspect : {name} (signalé par {', '.join(temoins) or 'les logs'}) "
              f"probabilité {apres[name] * 100:.0f} %")

        if diagnostic is None:
            print("Contrôle Kubernetes impossible : aucune action.")
            record({"agent": "coordinator", "decision": "contrôle impossible",
                    "deploiement": name})
            continue

        if diagnostic and not diagnostic["action"]:
            print(f"Instabilité : {diagnostic['cause']}. Aucune action.")
            record({"agent": "coordinator", "decision": "instabilité", "deploiement": name})
            continue   # ni réparation, ni note pour les agents

        # Poids d'un avis = confiance annoncée x fiabilité passée
        poids = {a: round(messages[a]["confiance"] * fiabilite(a), 2) for a in temoins}
        print(f"Poids des avis : {poids}")
        for agent in temoins:
            noter(agent, bool(diagnostic))

        if not diagnostic:
            print("Kubernetes ne confirme pas la panne : aucune action.")
            record({"agent": "coordinator", "decision": "fausse alerte",
                    "deploiement": name, "temoins": temoins})
            continue

        print(f"Cause : {diagnostic['cause']}")
        print(f"Action proposée : kubectl {' '.join(diagnostic['action'])}")
        trace = {"agent": "coordinator", "deploiement": name, "cause": diagnostic["cause"],
                 "temoins": temoins, "poids": poids}
        if diagnostic["risque"] == "faible":
            print("Risque faible : exécution automatique.")
            decision = "automatique"
        elif AUTO or input("Risque élevé. Exécuter cette action ? (o/n) ").strip().lower() == "o":
            decision = "acceptée"
        else:
            record({**trace, "decision": "refusée"})
            continue

        success = executer(diagnostic["action"]) and verifier(name, temoins)
        record({**trace, "decision": decision, "retabli": success})
        if success:
            print("Réparation réussie")
            continue
        print("La réparation n'a pas résolu l'incident")
        if not AUTO and input("Annuler mon action ? (o/n) ").strip().lower() == "o":
            annule = executer(diagnostic["annulation"])
            record({**trace, "decision": "annulation", "reussie": annule})


if __name__ == "__main__":
    main()
    print(f"Demandes A2A : {len(APPELS)}")