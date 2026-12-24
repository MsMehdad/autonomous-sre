import subprocess

from mcp.server.fastmcp import FastMCP

mcp=FastMCP("Security MCP Server")

@mcp.tool()
def get_failed_logins(minutes: int = 5) -> dict:
    """Nombre de mots de passe refusés par PostgreSQL sur les dernières minutes."""
    minutes = max(1, min(minutes, 60))
    result = subprocess.run(["kubectl", "logs", "deployment/postgres", f"--since={minutes}m"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=60, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    failures = [line for line in result.stdout.splitlines() if "password authentication failed" in line]
    return {"minutes": minutes, "echecs": len(failures)}


if __name__ == "__main__":
    mcp.run(transport="stdio")