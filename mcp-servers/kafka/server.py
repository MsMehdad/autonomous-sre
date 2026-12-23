import subprocess
from mcp.server.fastmcp import FastMCP
mcp=FastMCP("Kafka MCP Server")

# Seuls ces groupes sont autorisés
CONSUMERS = {"inventory": "inventory-consumer", "notification": "notification-consumer"}
def kubectl(*args: str) -> str:
    result = subprocess.run(
        ["kubectl", *args],
        capture_output=True, text=True, timeout=60,
        stdin=subprocess.DEVNULL,  # ne pas lire les messages MCP
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip())
    return result.stdout


def check_group(group: str) -> str:
    if group not in CONSUMERS:
        raise ValueError(f"Groupe inconnu. Choisir parmi : {list(CONSUMERS)}")
    return CONSUMERS[group]

@mcp.tool()
def get_consumer_lag(group: str) -> dict:
    """Nombre de messages en attente pour un groupe (inventory ou notification)."""
    check_group(group)
    output = kubectl("exec", "deployment/kafka", "--", "/opt/kafka/bin/kafka-consumer-groups.sh",
                     "--bootstrap-server", "kafka:9092", "--describe", "--group", group)
    lags = []
    for line in output.splitlines():
        parts = line.split()
        # colonnes : GROUP TOPIC PARTITION CURRENT-OFFSET LOG-END-OFFSET LAG
        if len(parts) >= 6 and parts[0] == group and parts[5].isdigit():
            lags.append(int(parts[5]))
    return {"group": group, "lag": sum(lags) if lags else None}

@mcp.tool()
def get_consumer_status(group:str)-> dict:
    """indique si le consommateur d'un groupe est arrête """
    deployment=check_group(group)
    replicas=int(kubectl("get","deployment",deployment,"-o","jsonpath={.spec.replicas}"))
    return {"deployment": deployment, "replicas": replicas, "arrete": replicas == 0}

if __name__ == "__main__":
    mcp.run(transport="stdio")