import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

server_params=StdioServerParameters(
    command=sys.executable,
    args=["mcp-servers/loki/server.py"]
)
#fonction principale du client
async def main():
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            #demande d'informations sur l'état de loki
            loki_health = await session.call_tool("check_loki_health")
            print("État de Loki :")
            print(loki_health)

            #demande d'informations sur les logs avec logQL
            query = '{namespace="default"}'
            logs = await session.call_tool("query_logs", arguments={"query": query, "limit": 10})
            print("Derniers logs du namespace default :")
            print(logs)

            #demande d'informations sur les labels disponibles dans loki
            labels = await session.call_tool("get_loki_labels")
            print("Labels disponibles dans Loki :")
            print(labels)
            
            #recuperer les valeurs du label namespace
            namespace_values=await session.call_tool("get_labels_values",arguments={"label":"namespace"})
            print("Valeurs du label 'namespace' :")
            print(namespace_values)
            
            #rechercher les erreurs recentes
            recent_errors=await session.call_tool("get_recent_errors",arguments={"limit":10})
            print("Dernières erreurs récentes :")
            print(recent_errors)
            
            #chercher un mot dans les logs d'un service
            result=await session.call_tool("search_logs",arguments={"service":"frontend","keyword":"http"})
            print("Recherche dans frontend :")
            print(result)
            
if __name__ == "__main__":
    asyncio.run(main())