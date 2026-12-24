"""
APPLICATION AGENT - Autonomous SRE

Rôle :
    Agent spécialisé dans la surveillance des erreurs applicatives (logs).

Fonctionnement :
    1. Se connecter au serveur MCP Loki.
    2. Observer les logs d'erreurs des dernières minutes (5 par défaut).
    3. Détecter les services qui dépassent le seuil d'erreurs.
    4. Analyser les observations et identifier une cause probable.
    5. Proposer une action de remédiation.
    6. Demander l'accord humain avant d'exécuter une action.
    7. Vérifier si le service est rétabli.
    8. Enregistrer les observations, décisions et résultats dans journal.jsonl.

Architecture :
    - MCP : communication avec le serveur Loki.
    - Kubernetes : exécution des actions de remédiation.
    - JSON : stockage de l'historique des incidents.

Cycle de gestion :
    Observation -> Analyse -> Décision -> Remédiation -> Vérification.
"""

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]  # dossier autonomous-sre
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT / "mcp-servers/loki/server.py")],
    env=dict(os.environ),
)
SEUIL = int(os.getenv("SEUIL_ERREURS", "5"))
LIMITE = 5000
FENETRE = int(os.getenv("FENETRE_MINUTES", "5"))  # durée des logs analysés

# Requêtes LogQL
LOGS = '{pod=~".+",pod!~"(loadgenerator|kafka|postgres|redis-cart).*"}'
FILTRE = (
    ' != "169.254.169.254" != "resolving symlinks"'
    ' |~ "(?i)(error|exception|failed|failure|panic|timeout|deadlineexceeded)"'
)
ERREURS = LOGS + FILTRE


async def ask(session, logql, limit=LIMITE):
    """Envoie une requête LogQL au serveur MCP et retourne le résultat."""
    result = await session.call_tool("query_logs", arguments={"query": logql, "limit": limit, "minutes": FENETRE})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)


def nom_service(pod):
    return (pod or "inconnu").rsplit("-", 2)[0]


def grouper(logs):
    services = {}
    for log in logs:
        infos = services.setdefault(nom_service(log["pod"]), {"nombre": 0, "exemples": []})
        infos["nombre"] += 1
        if len(infos["exemples"]) < 3:
            infos["exemples"].append(log["message"][:200])
    return services


async def analyse(session):
    """Analyse les logs et retourne un message structuré."""
    message = {
        "agent": "application-agent",
        "incident": None,  # None = impossible de conclure
        "observation": None,
        "cause_probable": None,
        "action_proposee": None,
        "confiance": 0.0,
        "services_en_erreur": {},
    }
    try:
        if not (await ask(session, LOGS, 1))["nombre"]:
            message["observation"] = "aucun log reçu de Loki"
            return message
        erreurs = await ask(session, ERREURS)
    except RuntimeError as error:
        message["observation"] = str(error)
        return message

    services = grouper(erreurs["logs"])
    problemes = {s: i for s, i in services.items() if i["nombre"] >= SEUIL}
    avertissements = {s: i["nombre"] for s, i in services.items() if i["nombre"] < SEUIL}

    message["incident"] = bool(problemes)
    message["services_en_erreur"] = problemes
    message["observation"] = (
        f"erreurs={ {s: i['nombre'] for s, i in problemes.items()} }, "
        f"avertissements={avertissements}, "
        f"resultats_tronques={erreurs['nombre'] >= LIMITE}"
    )
    message["confiance"] = 0.9

    if problemes:
        message["cause_probable"] = f"erreurs dans les logs de : {', '.join(problemes)}"
        message["action_proposee"] = f"redémarrer {', '.join(problemes)}"
        message["confiance"] = 0.4  # les logs ne suffisent pas à prouver la cause
    return message


def record(event):
    """Enregistre un événement dans le fichier journal.jsonl."""
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def est_un_deployment(name):
    """Vérifie que le service est un deployment du namespace default."""
    result = subprocess.run(
        ["kubectl", "get", "deployment", name, "-n", "default"], capture_output=True
    )
    return result.returncode == 0


def selecteur(name):
    return f'{{pod=~"{name}-[a-z0-9]+-[a-z0-9]+"}}'


async def anciens_pods(session, name):
    """Noms des pods présents dans les logs avant la réparation."""
    logs = (await ask(session, selecteur(name)))["logs"]
    return {log["pod"] for log in logs}


async def verify(session, name, avant):
    """Juge uniquement les logs des nouveaux pods.

    Les erreurs des anciens pods restent dans la fenêtre pendant quelques minutes.
    Retourne True, False ou None (impossible de conclure).
    """
    await asyncio.sleep(60)  # laisser les nouveaux logs arriver dans Loki
    try:
        logs = (await ask(session, selecteur(name)))["logs"]
        erreurs = (await ask(session, selecteur(name) + FILTRE))["logs"]
    except RuntimeError:
        return None
    if not any(log["pod"] not in avant for log in logs):
        return None
    return sum(log["pod"] not in avant for log in erreurs) < SEUIL


async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            message = await analyse(session)
            record(message)

            if message["incident"] is None:
                print(f"État inconnu : {message['observation']}")
                return
            if not message["incident"]:
                print("application : tout va bien")
                print(message["observation"])
                return

            print(f"Incident détecté : {message['observation']}")
            print(f"Cause probable : {message['cause_probable']}")

            for name, infos in message["services_en_erreur"].items():
                print(f"\n{name} : {infos['nombre']} erreurs")
                for exemple in infos["exemples"]:
                    print(f"  - {exemple}")

                if not est_un_deployment(name):
                    print("Pas un deployment de default : aucune action proposée.")
                    continue

                reponse = input(f"Voulez-vous redémarrer {name} ? (o/n) ")
                if reponse.strip().lower() != "o":
                    record({"agent": "application-agent", "decision": "refusée", "deploiement": name})
                    print("Aucune action effectuée.")
                    continue

                avant = await anciens_pods(session, name)
                subprocess.run(
                    ["kubectl", "rollout", "restart", "deployment", name, "-n", "default"],
                    check=True,
                )
                rollout = subprocess.run(
                    ["kubectl", "rollout", "status", "deployment", name, "-n", "default", "--timeout=180s"]
                )
                success = await verify(session, name, avant) if rollout.returncode == 0 else False
                record({"agent": "application-agent", "decision": "acceptée", "deploiement": name, "retabli": success})

                if success is None:
                    print("Impossible de conclure : pas encore de logs des nouveaux pods.")
                elif success:
                    print("Réparation réussie")
                else:
                    print("La réparation n'a pas résolu l'incident")


if __name__ == "__main__":
    asyncio.run(main())