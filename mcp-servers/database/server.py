import subprocess

from mcp.server.fastmcp import FastMCP

mcp=FastMCP("Database MCP Server")

def kubectl(*args: str) -> str:
    result = subprocess.run(
        ["kubectl", *args],
        capture_output=True, text=True, timeout=60,
        stdin=subprocess.DEVNULL,  # ne pas lire les messages MCP
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.strip()

def sql(query:str)->str:
    """Excute une requete SQL sur la base de données. exemple:SELECT * FROM users;
    """
    output=kubectl("exec", "deployment/postgres", "--","psql", "-U", "postgres", "-d", "orders", "-t", "-A", "-c", query)
    return output

@mcp.tool()
def get_database_status()-> dict:
    """indique si PostgreSQL est arrete"""
    replicas=int(kubectl("get","deployment/postgres","-o","jsonpath={.spec.replicas}"))
    return {"deployment": "postgres", "replicas": replicas, "arrete": replicas == 0}

@mcp.tool()
def get_database_activity()-> dict:
    """Nombre de connexions et de requêtes lentes (plus de 5 secondes)."""
    connexions=sql("SELECT count(*) FROM pg_stat_activity WHERE datname='orders';")
    requetes_lentes=sql("SELECT count(*) FROM pg_stat_activity WHERE datname='orders' AND state='active' AND query_start < now() - interval '5 seconds';")
    return {"connexions": int(connexions), "requetes_lentes": int(requetes_lentes)}

if __name__ == "__main__":
    mcp.run(transport="stdio")