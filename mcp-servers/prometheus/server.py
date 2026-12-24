
import os 
import httpx #Elle permet d'envoyer des requêtes HTTP vers Prometheus pour récupérer les métriques.
from mcp.server.fastmcp import FastMCP

Prometheus=os.getenv("PROMETHEUS_URL", "http://localhost:9090")
#create server
mcp=FastMCP("Prometheus MCP Server")

#creation des outils
@mcp.tool()
async def query_metrics(query:str)-> dict:#demander des informations a prometheus 
    """_summary_

    Args:
        query (str): _description_

    Returns:
        dict: _description_
    """
    """ as Excute une requetes PromQl sur prometheus. exemple:up
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{Prometheus}/api/v1/query", params={"query": query})
        response.raise_for_status()
        return response.json()
    
@mcp.tool()
async def get_cpu_usage()-> dict:
    """
    Recupere l'utilisation cpu des conteneurs Kubernetes
    """
    query='sum by (pod,container)(rate(container_cpu_usage_seconds_total[5m]))'
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Prometheus}/api/v1/query", params={"query": query})
        response.raise_for_status()
        return response.json()
    
@mcp.tool()
async def get_memory_usage()-> dict:
    """
    Recupere l'utilisation memoire des conteneurs kubernetes.
    """
    query='sum by (pod, container) (container_memory_usage_bytes)'
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Prometheus}/api/v1/query", params={"query": query})
        response.raise_for_status()
        return response.json()
    
@mcp.tool()
async def check_service_health() -> dict:
    """verifie l'etat des services surveilles par prometheus
    """
    query='up'
    async with httpx.AsyncClient(timeout=10.0) as client:
            response=await client.get(f"{Prometheus}/api/v1/query", params={"query": query})
            response.raise_for_status()
            return response.json()
        
@mcp.tool()
async def get_http_errors() -> dict:
    """recupere le nombre d'erreurs HTTp 4xx et 5xx.
    """
    query = 'sum by (status) (rate(http_requests_total{status=~"4..|5.."}[5m]))'
    async with httpx.AsyncClient(timeout=10.0) as client:
                response=await client.get(f"{Prometheus}/api/v1/query", params={"query": query})
                response.raise_for_status()
                return response.json()
if __name__ == "__main__":
    mcp.run(transport="stdio")#afin d'echanger les serveurs mcp avec les agents.