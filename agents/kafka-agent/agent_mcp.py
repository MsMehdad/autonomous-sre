"""
KAFKA AGENT - Autonomous SRE

Rôle :
    Agent spécialisé dans la surveillance et la gestion des incidents Kafka.

Fonctionnement :
    1. Se connecter au serveur MCP Kafka.
    2. Observer l'état des consumer groups (inventory et notification).
    3. Récupérer le consumer lag et détecter les anomalies.
    4. Analyser les observations et identifier une cause probable.
    5. Proposer une action de remédiation.
    6. Demander l'accord humain avant d'exécuter une action.
    7. Vérifier si le service est rétabli.
    8. Enregistrer les observations, décisions et résultats dans journal.jsonl.

Architecture :
    - MCP : communication avec le serveur Kafka.
    - Kubernetes : exécution des actions de remédiation.
    - JSON : stockage de l'historique des incidents.

Cycle de gestion :
    Observation -> Analyse -> Décision -> Remédiation -> Vérification.
"""



import asyncio
import sys
import subprocess
import json
from datetime import datetime
from pathlib import Path

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[2] #dossier autonomous-sre
SERVER=StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT/"mcp-servers/kafka/server.py")]
)
#session pour communiquer avec le serveur MCP Kafka
#group consumer : inventory ou notification

async def ask(session,tool,group):
    result=await session.call_tool(tool,arguments={"group":group})
    # etat="ERREUR" if result.isError else "OK"
    #return json.dumps({"group":group,"tool":tool,"etat":etat,"content":result.content[0].text})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)


#analyse:sert a analyser l'etat d'un group consumer et le lag associé. Elle retourne un message structuré avec les informations pertinentes.
async def analyse(session,group):
    status=await ask(session,"get_consumer_status",group)
    lag=(await ask(session,"get_consumer_lag",group))["lag"]
    name=status["deployment"] #cad le nom du déploiement associé au groupe consumer:inventory-consumer ou notification-consumer
    message={
        "agent":"kafka-agent",
        "incident":status["arrete"] or lag is None or lag>0,
        "observation":f"LAG={lag} sur le groupe {group},arrete={status['arrete']}",
        "cause_probable": None,
        "action_proposee": None,
        "confiance": 0.9,
    }
    if status["arrete"]:#true
        message["cause_probable"]=f"{name}arrete"
        message["action_proposee"]=f"relancer {name}"
    elif message["incident"]:
        message["cause_probable"]=f"inconnue,verifier les logs de {name}"
        message["confiance"]=0.4
    return message,name


def record(event):
    """Enregistre un événement dans le fichier kafka-agent.log"""
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")
        
        
#fct verify :sert à vérifier si la réparation effectuée par Kafka Agent a réellement résolu l'incident.    
async def verify(session,group):
    for _ in range(12):#effectuer au maximum 12 vérifications.
        await asyncio.sleep(5)#attendre 5 secondes entre les vérifications.
        message,_name=await analyse(session,group)
        if not message["incident"]:
            return True
    return False

async def main():
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            for group in ("inventory", "notification"):
                message, name = await analyse(session, group)
                record(message)

                if not message["incident"]:
                    print(f"{group} : tout va bien")
                    continue

                print(f"Incident détecté sur {group} : {message['observation']}")
                print(f"Cause probable : {message['cause_probable']}")
                if not message["action_proposee"]:
                    continue

                # Accord humain avant toute réparation
                reponse = input(f"Voulez-vous {message['action_proposee']} ? (o/n) ")
                if reponse.strip().lower() != "o":
                    record({"agent": "kafka", "decision": "refusée", "deploiement": name})
                    print("Aucune action effectuée.")
                    continue

                subprocess.run(["kubectl", "scale", "deployment", name, "--replicas=1"], check=True)#par exemple kubectl scale deployment inventory-consumer --replicas=1
                success = await verify(session, group)
                record({"agent": "kafka", "decision": "acceptée", "deploiement": name, "retabli": success})
                print("Réparation réussie" if success else "La réparation n'a pas résolu l'incident")


if __name__ == "__main__":
    asyncio.run(main())