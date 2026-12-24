import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).resolve().parent / "server.py"
server_params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])

OUTILS = [
    "get_service_endpoints",
    "get_dns_responses",
    "get_dns_latency",
    "get_packet_drops",
    "get_network_errors",
]


async def main():
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for outil in OUTILS:
                result = await session.call_tool(outil)
                print(f"\n=== {outil} ===")
                if result.isError:
                    print("Erreur :", result.content[0].text)
                    continue
                donnees = json.loads(result.content[0].text)["data"]["result"]
                print("Nombre de resultats :", len(donnees))
                print(json.dumps(donnees[:3], indent=2))


if __name__ == "__main__":
    asyncio.run(main())