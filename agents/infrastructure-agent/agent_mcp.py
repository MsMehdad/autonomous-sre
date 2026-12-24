"""Infrastructure Agent : client MCP du serveur Prometheus."""
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT / "mcp-servers" / "prometheus" / "server.py")],
    env=dict(os.environ),
)
SEUIL = float(os.getenv("SEUIL", "0.8"))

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


async def query(session, promql):
    result = await session.call_tool("query_metrics", {"query": promql})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)["data"]["result"]


def names(series):
    return [s["metric"].get("deployment") or s["metric"].get("pod") for s in series]


async def diagnose(session):
    report = {"agent": "infrastructure"}
    try:
        if not await query(session, CONTROL):
            report["status"] = "inconnu"
            report["raison"] = "kube-state-metrics absent de Prometheus"
            return report

        problems = {k: names(await query(session, q)) for k, q in PROBLEMS.items()}
        warnings = {"redemarrages_10min": names(await query(session, RESTARTS))}
        unavailable = []
        for resource, promql in RESOURCES.items():
            series = await query(session, promql)
            if not series:
                unavailable.append(resource)
                continue
            warnings[f"{resource}_elevee"] = [
                {
                    "pod": s["metric"]["pod"],
                    "pourcentage_limite": round(float(s["value"][1]) * 100, 1),
                }
                for s in series
                if float(s["value"][1]) > SEUIL
            ]
    except RuntimeError as error:
        report["status"] = "inconnu"
        report["raison"] = str(error)
        return report

    report["status"] = "incident" if any(problems.values()) else "healthy"
    report["problemes"] = problems
    report["avertissements"] = warnings
    report["metriques_indisponibles"] = unavailable
    return report


async def details_deployments(session, noms):
    async def valeurs(promql):
        return {
            s["metric"]["deployment"]: int(float(s["value"][1]))
            for s in await query(session, promql)
        }

    demandees = await valeurs(DESIRED)
    disponibles = await valeurs(AVAILABLE)
    return {
        nom: {
            "repliques_demandees": demandees.get(nom),
            "repliques_disponibles": disponibles.get(nom),
        }
        for nom in noms
    }


def message(incident, observation, cause=None, action=None, confiance=0.9):
    return {"agent": "infrastructure", "incident": incident, "observation": observation,
            "cause_probable": cause, "action_proposee": action, "confiance": confiance}


# Transforme le rapport en messages communs
async def analyse(session):
    report = await diagnose(session)
    if report["status"] == "inconnu":
        return [message(True, report["raison"], "observation impossible", confiance=0.2)]

    messages = []
    noms = [n for n in report["problemes"]["deployments"] if n != "loadgenerator"]
    if noms:
        for nom, d in (await details_deployments(session, noms)).items():
            observation = f"{nom} : {d['repliques_disponibles']} disponible(s) sur {d['repliques_demandees']}"
            if d["repliques_demandees"] == 0:
                messages.append(message(True, observation, f"{nom} arrêté", f"relancer {nom}"))
            else:
                messages.append(message(True, observation, f"pods de {nom} non prêts", confiance=0.5))
    for pod in report["problemes"]["pods_non_prets"]:
        messages.append(message(True, f"{pod} n'est pas prêt", "pod non prêt", confiance=0.5))
    for type_alerte, elements in report["avertissements"].items():
        if elements:
            messages.append(message(False, f"{type_alerte} : {elements}", "avertissement", confiance=0.6))
    return messages or [message(False, "aucun problème détecté")]


def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for m in await analyse(session):
                record(m)
                print(json.dumps(m, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())