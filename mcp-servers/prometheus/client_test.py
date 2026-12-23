#Le MCP Client sert à faire communiquer un programme avec un serveur MCP.

import asyncio#Elle permet de gérer les opérations asynchrones avec async, await et asyncio.run()
import sys

from mcp import ClientSession,StdioServerParameters #clientsession:gérer la communication entre le client et le serveur.
from mcp.client.stdio import stdio_client
#Ces deux imports permettent à notre MCP Client de communiquer avec le MCP Server.
#information pour demarrer le serveur MCP

server_params=StdioServerParameters(
    command=sys.executable,
    args=["mcp-servers/prometheus/server.py"]
)

#fct principale du client
async def main():
    async with stdio_client(server_params) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            #demande d'informations sur l'utilisation CPU
            cpu_usage=await session.call_tool("get_cpu_usage")
            print("Utilisation CPU des conteneurs Kubernetes :")
            print(cpu_usage)

            #demande d'informations sur l'utilisation mémoire
            memory_usage=await session.call_tool("get_memory_usage")
            print("Utilisation mémoire des conteneurs Kubernetes :")
            print(memory_usage)

            #demande d'informations sur l'état des services surveillés par Prometheus
            service_health=await session.call_tool("check_service_health")
            print("État des services surveillés par Prometheus :")
            print(service_health)

            #demande d'informations sur le nombre d'erreurs HTTP 4xx et 5xx
            http_errors=await session.call_tool("get_http_errors")
            print("Nombre d'erreurs HTTP 4xx et 5xx :")
            print(http_errors)

if __name__ == "__main__":
    asyncio.run(main())