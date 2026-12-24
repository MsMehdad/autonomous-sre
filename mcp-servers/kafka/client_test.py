import asyncio 
import sys

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

server_params=StdioServerParameters(
    command=sys.executable,
    args=["mcp-servers/kafka/server.py"]
)
async def main():
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for group in ("inventory", "notification"):
                for tool in ("get_consumer_status", "get_consumer_lag"):
                    result = await session.call_tool(tool, arguments={"group": group})
                    etat = "ERREUR" if result.isError else "OK"
                    print(group, tool, etat, result.content[0].text)
                    
if __name__=="__main__":
    asyncio.run(main())