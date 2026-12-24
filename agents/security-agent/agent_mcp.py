import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]  # dossier autonomous-sre
SERVER = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp-servers" / "security" / "server.py")])
SEUIL = 3  # à partir de 3 échecs en 5 minutes


# 1. Observer et 2. Comprendre
async def analyse(session):
    result = await session.call_tool("get_failed_logins", arguments={"minutes": 5})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    echecs = json.loads(result.content[0].text)["echecs"]
    incident = echecs >= SEUIL
    return {
        "agent": "security",
        "incident": incident,
        "observation": f"{echecs} mot(s) de passe refusé(s) en 5 minutes",
        "cause_probable": "essais répétés ou mauvaise configuration" if incident else None,
        "action_proposee": None,  # un humain examine
        "confiance": 0.7,
    }


# 3. Garder l'historique
def record(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            message = await analyse(session)
            record(message)
            print(json.dumps(message, ensure_ascii=False, indent=2))
            if message["incident"]:
                print("Alerte de sécurité : vérifiez qui essaie de se connecter.")


if __name__ == "__main__":
    asyncio.run(main())