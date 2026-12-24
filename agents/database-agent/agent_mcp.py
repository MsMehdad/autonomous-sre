import asyncio 
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[2] #dossier autonomous-sre
SERVER=StdioServerParameters(
    command=sys.executable,
    args=[str(ROOT/"mcp-servers/database/server.py")]
)

async def ask(session,tool):
    result=await session.call_tool(tool)
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return json.loads(result.content[0].text)

#1 observer et 2 comprendre
async def analyse(session):
    message={
        "agent":"database-agent",
        "incident":False,
        "observation":"",
        "cause_probable":None,
        "action_proposee":None,
        "confiance":0.9
    }
    if (await ask(session,"get_database_status"))["arrete"]:
        message.update(incident=True,observation="PostgreSQL a 0 replica",
                       cause_probable="postgres arrête",
                       action_proposee="relancer postgres")
        return message
    #l'activite ne se lit que si la base tourne
    activity=await ask(session,"get_database_activity")
    message["observation"]=(f"{activity['connexions']} connexion(s), "
                            f"{activity['requetes_lentes']} requete(s) lente(s)")
    if int(activity["requetes_lentes"]) > 0:
        message.update(incident=True,cause_probable="requetes lentes a examiner",confiance=0.5)
    return message
   
def record(event):
    event["heure"]=datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")
    
    
async def main():
    async with stdio_client(SERVER) as (read,write):
        async with ClientSession(read,write) as session:
            await session.initialize()
            message=await analyse(session)
            record(message)
            print(json.dumps(message,ensure_ascii=False,indent=2))
            if not message["action_proposee"]:
                return
            #accord humain , reparer, verifier
            
            reponse = input(f"Voulez-vous {message['action_proposee']} ? (o/n) ")
            if reponse.strip().lower() != "o":
               record({"agent": "database", "decision": "refusée"})
               print("Aucune action effectuée.")
               return
            
            subprocess.run(["kubectl", "scale", "deployment", "postgres", "--replicas=1"], check=True)
            success = subprocess.run(
                ["kubectl", "rollout", "status", "deployment/postgres", "--timeout=90s"]).returncode == 0
            if success:
                await asyncio.sleep(10)  # laisser PostgreSQL démarrer
                success = not (await analyse(session))["incident"]
            record({"agent": "database", "decision": "acceptée", "retabli": success})
            print("Réparation réussie" if success else "La réparation n'a pas résolu l'incident")
            
            
if __name__ == "__main__":
    asyncio.run(main())