import os
import httpx
from mcp.server.fastmcp import FastMCP

PROMETHEUS = os.getenv("PROMETHEUS_URL", "http://localhost:9090")

mcp = FastMCP("Network MCP Server")


async def interroger(query: str) -> dict:
    """Envoie une requete PromQL a Prometheus et renvoie la reponse."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{PROMETHEUS}/api/v1/query", params={"query": query})
        response.raise_for_status()
        return response.json()


def ligne(nom: str, service: str, **labels) -> dict:
    return {"metric": {"__name__": nom, "endpoint": service, **labels}, "value": [0, "1"]}


@mcp.tool()
async def get_service_endpoints() -> dict:
    """Recupere les services Kubernetes et leurs adresses."""
    services = await interroger('kube_service_info{namespace="default"}')
    adresses = await interroger('kube_endpointslice_endpoints{namespace="default"}')

    noms = {s["metric"]["service"] for s in services["data"]["result"]}
    resultat = [ligne("kube_endpoint_info", nom) for nom in noms]

    for s in adresses["data"]["result"]:
        tranche = s["metric"]["endpointslice"]
        # une tranche s'appelle "<service>-<suffixe>" (ou "<service>")
        service = tranche if tranche in noms else tranche.rsplit("-", 1)[0]
        resultat.append(
            ligne("kube_endpoint_address", service, ready=s["metric"].get("ready", ""))
        )

    return {"data": {"result": resultat}}


@mcp.tool()
async def get_dns_responses() -> dict:
    """Recupere le debit des reponses DNS par code."""
    return await interroger("sum by (rcode) (rate(coredns_dns_responses_total[5m]))")


@mcp.tool()
async def get_dns_latency() -> dict:
    """Recupere la latence DNS (95e percentile) en secondes."""
    return await interroger(
        "histogram_quantile(0.95, "
        "sum by (le) (rate(coredns_dns_request_duration_seconds_bucket[5m])))"
    )


@mcp.tool()
async def get_packet_drops() -> dict:
    """Recupere les paquets reseau abandonnes par pod."""
    return await interroger(
        'sum by (pod) (rate(container_network_receive_packets_dropped_total{namespace="default"}[5m])'
        ' + rate(container_network_transmit_packets_dropped_total{namespace="default"}[5m]))'
    )


@mcp.tool()
async def get_network_errors() -> dict:
    """Recupere les erreurs reseau par pod."""
    return await interroger(
        'sum by (pod) (rate(container_network_receive_errors_total{namespace="default"}[5m])'
        ' + rate(container_network_transmit_errors_total{namespace="default"}[5m]))'
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")