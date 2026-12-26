"""
INFRASTRUCTURE AGENT - Autonomous SRE

Rôle :
    Agent spécialisé dans la surveillance des deployments, pods et ressources.

Fonctionnement :
    1. Se connecter au serveur MCP Prometheus.
    2. Observer les répliques, les pods, les redémarrages, la mémoire et le CPU.
    3. Détecter les anomalies.
    4. Analyser les observations et identifier une cause probable.
    5. Proposer une action de remédiation.
    6. Demander l'accord humain avant d'exécuter une action.
    7. Vérifier si le service est rétabli.
    8. Enregistrer les observations, décisions et résultats dans journal.jsonl.

Architecture :
    - MCP : communication avec le serveur Prometheus.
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
    args=[str(ROOT / "mcp-servers/prometheus/server.py")],
    env=dict(os.environ),
)
SEUIL = float(os.getenv("SEUIL", "0.8"))

# Requêtes PromQL
NS = '{namespace="default"}'
DESIRED = f"kube_deployment_spec_replicas{NS}"
AVAILABLE = f"kube_deployment_status_replicas_available{NS}"
CONTAINERS = '{namespace="default",container!="",container!="POD"}'


def limit(resource):
    return (
        "max by (pod, container) (kube_pod_container_resource_limits"
        f'{{namespace="default",resource="{resource}"}})'
    )


CONTROL = f"count({DESIRED})"
PROBLEMS = {
    "deployments": f"({AVAILABLE} < {DESIRED}) or ({DESIRED} == 0)",
    "pods_non_prets": 'kube_pod_status_ready{namespace="default",condition="false"} == 1',
}
ARRETES = f"{DESIRED} == 0"
RESTARTS = f"increase(kube_pod_container_status_restarts_total{NS}[10m]) > 0"
RESOURCES = {
    "memoire": (
        f"max by (pod, container) (container_memory_working_set_bytes{CONTAINERS})"
        f" / {limit('memory')}"
    ),
    "cpu": (
        f"max by (pod, container) (rate(container_cpu_usage_seconds_total{CONTAINERS}[5m]))"
        f" / {limit('cpu')}"
    ),
}


async def ask(session, promql):
    """Envoie une requête PromQL au serveur MCP et retourne les séries."""
    result = await session.call_tool("query_metrics", arguments={"query": promql})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)["data"]["result"]


def names(series):
    return [s["metric"].get("deployment") or s["metric"].get("pod") for s in series]


async def analyse(session):
    """Analyse l'infrastructure et retourne un message structuré."""
    message = {
        "agent": "infrastructure-agent",
        "incident": None,  # None = impossible de conclure
        "observation": None,
        "cause_probable": None,
        "action_proposee": None,
        "confiance": 0.0,
        "deployments_en_probleme": [],
        "deployments_arretes": [],
    }
    try:
        if not await ask(session, CONTROL):
            message["observation"] = "kube-state-metrics absent de Prometheus"
            return message

        deployments = names(await ask(session, PROBLEMS["deployments"]))
        pods = names(await ask(session, PROBLEMS["pods_non_prets"]))
        arretes = names(await ask(session, ARRETES))
        redemarrages = names(await ask(session, RESTARTS))

        alertes = []
        for resource, promql in RESOURCES.items():
            series = await ask(session, promql)
            if not series:
                alertes.append(f"métrique {resource} indisponible")
            for s in series:
                valeur = float(s["value"][1])
                if valeur > SEUIL:
                    alertes.append(
                        f"{resource} à {valeur * 100:.1f}% sur {s['metric']['pod']}"
                    )
    except RuntimeError as error:
        message["observation"] = str(error)
        return message

    message["incident"] = bool(deployments or pods) or any(" à " in a for a in alertes)
    message["observation"] = (
        f"deployments={deployments}, pods_non_prets={pods}, "
        f"redemarrages_10min={redemarrages}, alertes={alertes}"
    )
    message["deployments_en_probleme"] = deployments
    message["deployments_arretes"] = arretes
    message["confiance"] = 0.9

    if arretes:
        message["cause_probable"] = f"deployments arrêtés : {', '.join(arretes)}"
        message["action_proposee"] = f"relancer {', '.join(arretes)}"
    elif message["incident"]:
        message["cause_probable"] = "inconnue, vérifier les logs et les événements des pods"
        message["confiance"] = 0.4
    return message


def record(event):
    """Enregistre un événement dans le fichier journal.jsonl."""
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


async def verify(session, name):
    """Vérifie si le deployment réparé est réellement rétabli."""
    for _ in range(24):  # au maximum 24 vérifications (environ 2 minutes)
        await asyncio.sleep(5)
        message = await analyse(session)
        if message["incident"] is not None and name not in message["deployments_en_probleme"]:
            return True
    return False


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
                print("infrastructure : tout va bien")
                print(message["observation"])
                return

            print(f"Incident détecté : {message['observation']}")
            print(f"Cause probable : {message['cause_probable']}")

            # Une demande d'accord par deployment arrêté
            for name in message["deployments_arretes"]:
                reponse = input(f"Voulez-vous relancer {name} ? (o/n) ")
                if reponse.strip().lower() != "o":
                    record({"agent": "infrastructure-agent", "decision": "refusée", "deploiement": name})
                    print("Aucune action effectuée.")
                    continue

                subprocess.run(
                    ["kubectl", "scale", "deployment", name, "--replicas=1", "-n", "default"],
                    check=True,
                )
                success = await verify(session, name)
                record({"agent": "infrastructure-agent", "decision": "acceptée", "deploiement": name, "retabli": success})
                print("Réparation réussie" if success else "La réparation n'a pas résolu l'incident")


if __name__ == "__main__":
    asyncio.run(main())