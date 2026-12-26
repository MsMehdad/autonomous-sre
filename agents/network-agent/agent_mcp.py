"""
NETWORK AGENT - Autonomous SRE
Cycle : Observation -> Analyse -> Decision -> Remediation -> Verification.
"""
import asyncio
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT / "mcp-servers/network/server.py")],
)
SEUIL_SERVFAIL = 0.05   # 5 % des reponses DNS
SEUIL_LATENCE = 0.5     # secondes


async def ask(session, tool):
    """Appelle un outil MCP et renvoie la liste des resultats."""
    result = await session.call_tool(tool)
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)["data"]["result"]


def services_sans_adresse(series):
    """Services qui n'ont aucune adresse prete."""
    services, prets, adresses = set(), set(), False
    for s in series:
        m = s["metric"]
        if m["__name__"] == "kube_endpoint_info":
            services.add(m["endpoint"])
        else:
            adresses = True
            if m.get("ready") == "true" and float(s["value"][1]) == 1:
                prets.add(m["endpoint"])
    if not services or not adresses:
        return None  # donnees absentes
    return sorted(services - prets)


async def analyse(session):
    sans_adresse = services_sans_adresse(await ask(session, "get_service_endpoints"))
    dns = await ask(session, "get_dns_responses")
    latence = await ask(session, "get_dns_latency")
    pertes = await ask(session, "get_packet_drops")
    erreurs = await ask(session, "get_network_errors")

    debits = {s["metric"].get("rcode"): float(s["value"][1]) for s in dns}
    total = sum(debits.values())
    taux = debits.get("SERVFAIL", 0) / total if total > 0 else None
    p95 = float(latence[0]["value"][1]) if latence else None
    dns_en_panne = taux is not None and taux > SEUIL_SERVFAIL
    dns_lent = p95 is not None and p95 > SEUIL_LATENCE

    manquant = []
    if sans_adresse is None:
        manquant.append("endpoints")
    if taux is None:
        manquant.append("dns")

    incident = bool(sans_adresse) or dns_en_panne or dns_lent
    message = {
        "agent": "network-agent",
        "incident": incident,
        "statut": "incident" if incident else ("inconnu" if manquant else "healthy"),
        "observation": {
            "services_sans_adresse": sans_adresse,
            "taux_servfail": taux,
            "latence_dns_p95": p95 if p95 == p95 else None,  # NaN -> None
            "pods_avec_pertes": [s["metric"].get("pod") for s in pertes if float(s["value"][1]) > 0],
            "pods_avec_erreurs": [s["metric"].get("pod") for s in erreurs if float(s["value"][1]) > 0],
            "donnees_manquantes": manquant,
        },
        "cause_probable": None,
        "action_proposee": None,
        "confiance": 0.5 if manquant else 0.9,
    }

    if dns_en_panne or dns_lent:
        message["cause_probable"] = "DNS du cluster (CoreDNS) degrade"
        message["action_proposee"] = "redemarrer CoreDNS"
        message["confiance"] = 0.7
    elif sans_adresse:
        # le Network Agent ne voit pas les pods : la cause revient au Coordinator
        message["cause_probable"] = f"inconnue, verifier les pods de : {', '.join(sans_adresse)}"
        message["confiance"] = 0.4
        message["action_proposee"] = f"corriger le service {sans_adresse[0]}"
    return message


def record(event):
    """Enregistre un evenement dans journal.jsonl."""
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


def restart_coredns():
    cible = ["deployment/coredns", "-n", "kube-system"]
    subprocess.run(["kubectl", "rollout", "restart", *cible], check=True)
    subprocess.run(["kubectl", "rollout", "status", *cible, "--timeout=120s"], check=True)


async def verify(session):
    # les debits couvrent 5 minutes : on verifie pendant 6 minutes
    for _ in range(36):
        await asyncio.sleep(10)
        message = await analyse(session)
        if message["statut"] == "healthy":
            return True
    return False


async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            message = await analyse(session)
            record(message)
            print(json.dumps(message, indent=2, ensure_ascii=False))

            if message["action_proposee"] != "redemarrer CoreDNS":
                return

            # accord humain avant toute reparation
            reponse = input(f"Voulez-vous {message['action_proposee']} ? (o/n) ")
            if reponse.strip().lower() != "o":
                record({"agent": "network-agent", "decision": "refusee"})
                print("Aucune action effectuee.")
                return

            restart_coredns()
            success = await verify(session)
            record({"agent": "network-agent", "decision": "acceptee", "retabli": success})
            print("Reparation reussie" if success else "Incident non resolu : intervention humaine")


if __name__ == "__main__":
    asyncio.run(main())