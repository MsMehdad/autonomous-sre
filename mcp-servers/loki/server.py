import os
import json
import httpx
import time
from urllib.parse import quote
from mcp.server.fastmcp import FastMCP

Loki_URL=os.getenv("LOKI_URL","http://localhost:3100")
#create server
mcp=FastMCP("Loki MCP Server")

async def loki_get(path: str, params: dict | None = None) -> dict:
    """Envoie une requête GET à Loki (fonction interne, pas un outil)."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{Loki_URL}{path}", params=params)
        response.raise_for_status()
        return response.json()
    
#1outil concerne a verifier si loki fonctionne bien 
@mcp.tool()

async def check_loki_health() -> dict:
    """verifie l'etat de loki
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Loki_URL}/ready")
        response.raise_for_status()
        return {"status": "Loki est prêt"}
    
# outil2 concerne a recupere les logs avec logQL
@mcp.tool()
async def query_logs(query:str,limit:int=20,minutes:int=60) ->dict:
    """excute une requete logQL sur loki pour recuperer les logs
    """
    end=time.time_ns()
    start=end-minutes*60*1_000_000_000 #les dernieres minutes demandees (60 par defaut)
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Loki_URL}/loki/api/v1/query_range",params={"query":query,"start":start,"end":end,"direction":"backward","limit":limit})
        response.raise_for_status()
        data = response.json()["data"]["result"]
        logs = [{"pod": s["stream"].get("pod"), "message": line}
                for s in data for _, line in s["values"]]
        return {"nombre": len(logs), "logs": logs}
    
@mcp.tool()
async def get_loki_labels() -> dict:
    """recupere les labels disponibles dans loki
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Loki_URL}/loki/api/v1/labels")
        response.raise_for_status()
        return response.json()
    
@mcp.tool()
async def get_labels_values(label:str) -> dict:
    """recupere les valeurs d'un label specifique dans loki
    """
    if not label:
        raise ValueError("Le nom du label est obligatoire")
    async with httpx.AsyncClient(timeout=10.0) as client:
        response=await client.get(f"{Loki_URL}/loki/api/v1/label/{quote(label, safe='')}/values")
        response.raise_for_status()
        return response.json()
    
@mcp.tool()
async def get_recent_errors(limit:int=20) -> dict:
    """Récupère les derniers logs contenant des messages d'erreur."""
    
    query = '{pod=~".+",pod!~"(loadgenerator|kafka|postgres|redis-cart).*"} |~ "(?i)(error|exception|failed|failure|panic|timeout|deadlineexceeded)"'
    return await query_logs(query,limit)

@mcp.tool()
async def search_logs(service: str, keyword: str = "error", limit: int = 20) -> dict:
    """Cherche un mot dans les logs d'un service (ex : service=cartservice)."""
    selector = "{pod=~" + json.dumps(service + "-.*") + "}"
    query = selector + " |~ " + json.dumps("(?i)" + keyword)
    return await query_logs(query, limit)
    
if __name__=="__main__":
   mcp.run(transport="stdio")#afin d'echanger les serveurs mcp avec les agents.