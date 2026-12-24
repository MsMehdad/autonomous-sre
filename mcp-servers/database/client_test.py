import asyncio
import sys

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

server_params=StdioServerParameters(
    command=sys.executable,
    args=["mcp-servers/database/server.py"])

async def main():
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for tool in ("get_database_status", "get_database_activity"):
                result = await session.call_tool(tool)
                print(tool, "ERREUR" if result.isError else "OK", result.content[0].text)
                
                
if __name__=="__main__":
    asyncio.run(main())