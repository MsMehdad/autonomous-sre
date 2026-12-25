import json
import os
import time
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import FastMCP

Loki_URL = os.getenv("LOKI_URL", "http://localhost:3100")
# Création du serveur
mcp = FastMCP("Loki MCP Server")


async def loki_get(path: str, params: dict | None = None) -> dict:
    """Envoie une requête GET à Loki (fonction interne, pas un outil)."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{Loki_URL}{path}", params=params)
        response.raise_for_status()
        return response.json()


# Outil 1 : vérifier si Loki fonctionne
@mcp.tool()
async def check_loki_health() -> dict:
    """Vérifie l'état de Loki."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{Loki_URL}/ready")  # réponse en texte, pas en JSON
        response.raise_for_status()
        return {"status": "Loki est prêt"}


# Outil 2 : récupérer les logs avec LogQL
@mcp.tool()
async def query_logs(query: str, limit: int = 20, minutes: int = 60) -> dict:
    """Exécute une requête LogQL sur les dernières minutes (60 par défaut)."""
    limit = max(1, min(limit, 5000))
    minutes = max(1, min(minutes, 1440))
    end = time.time_ns()
    start = end - minutes * 60 * 1_000_000_000
    body = await loki_get("/loki/api/v1/query_range", {
        "query": query, "start": start, "end": end,
        "direction": "backward", "limit": limit,
    })
    logs = [{"pod": s["stream"].get("pod"), "message": line}
            for s in body["data"]["result"] for _, line in s["values"]]
    return {"nombre": len(logs), "logs": logs}


@mcp.tool()
async def get_loki_labels() -> dict:
    """Récupère les labels disponibles dans Loki."""
    return await loki_get("/loki/api/v1/labels")


@mcp.tool()
async def get_labels_values(label: str) -> dict:
    """Récupère les valeurs d'un label."""
    if not label:
        raise ValueError("Le nom du label est obligatoire")
    return await loki_get(f"/loki/api/v1/label/{quote(label, safe='')}/values")


@mcp.tool()
async def get_recent_errors(limit: int = 20) -> dict:
    """Récupère les derniers logs contenant des messages d'erreur."""
    query = '{namespace="default"} |~ "(?i)(error|exception|failed|failure)"'
    return await query_logs(query, limit)


@mcp.tool()
async def search_logs(service: str, keyword: str = "error", limit: int = 20) -> dict:
    """Cherche un mot dans les logs d'un service (ex : service=cartservice)."""
    selector = "{pod=~" + json.dumps(service + "-.*") + "}"
    query = selector + " |~ " + json.dumps("(?i)" + keyword)
    return await query_logs(query, limit)


if __name__ == "__main__":
    mcp.run(transport="stdio")  # pour échanger avec les agents