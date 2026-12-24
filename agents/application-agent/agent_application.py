"""Application Agent : client MCP du serveur Loki."""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "mcp-servers" / "loki" / "server.py"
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


async def main():
    params = StdioServerParameters(
        command=sys.executable, args=[str(SERVER)], env=dict(os.environ)
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            report = await diagnose(session)

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())