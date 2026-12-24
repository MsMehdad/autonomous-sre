"""Application Agent : client MCP du serveur Loki."""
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
    args=[str(ROOT / "mcp-servers" / "loki" / "server.py")],
    env=dict(os.environ),
)
SEUIL = int(os.getenv("SEUIL_ERREURS", "5"))
LIMITE = 5000

LOGS = '{pod=~".+",pod!~"(loadgenerator|kafka|postgres|redis-cart).*"}'
ERREURS = LOGS + ' != "169.254.169.254" != "resolving symlinks" |~ "(?i)(error|exception|failed|failure|panic|timeout|deadlineexceeded)"'


async def query(session, logql, limit):
    result = await session.call_tool("query_logs", {"query": logql, "limit": limit})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)


def grouper(logs):
    services = {}
    for log in logs:
        service = (log["pod"] or "inconnu").rsplit("-", 2)[0]
        infos = services.setdefault(service, {"nombre": 0, "exemples": []})
        infos["nombre"] += 1
        if len(infos["exemples"]) < 3:
            infos["exemples"].append(log["message"][:200])
    return services


async def diagnose(session):
    report = {"agent": "application"}
    try:
        if not (await query(session, LOGS, 1))["nombre"]:
            report["status"] = "inconnu"
            report["raison"] = "aucun log recu de Loki"
            return report
        erreurs = await query(session, ERREURS, LIMITE)
    except RuntimeError as error:
        report["status"] = "inconnu"
        report["raison"] = str(error)
        return report

    services = grouper(erreurs["logs"])
    problemes = {s: i for s, i in services.items() if i["nombre"] >= SEUIL}
    report["status"] = "incident" if problemes else "healthy"
    report["problemes"] = problemes
    report["avertissements"] = {s: i for s, i in services.items() if i["nombre"] < SEUIL}
    report["resultats_tronques"] = erreurs["nombre"] >= LIMITE
    return report


def message(incident, observation, cause=None, confiance=0.6):
    return {"agent": "application",
            "incident": incident,
            "observation": observation,
            "cause_probable": cause,
            "action_proposee": None, 
            "confiance": confiance}


# Transforme le rapport en messages communs
async def analyse(session):
    report = await diagnose(session)
    if report["status"] == "inconnu":
        return [message(True, report["raison"], "observation impossible", 0.2)]
    messages = [
        message(True, f"{service} : {infos['nombre']} erreur(s), ex : {infos['exemples'][0].strip()}",
                f"erreurs applicatives dans {service}")
        for service, infos in report["problemes"].items()
    ]
    return messages or [message(False, "pas d'erreurs au-dessus du seuil")]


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