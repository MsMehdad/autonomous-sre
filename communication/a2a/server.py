"""Serveur A2A simplifié : expose la fonction analyse() d'un agent en HTTP.

Usage : python communication/a2a/server.py infrastructure|application|kafka|network|security|database
Agent menteur (pour les tests) : set MENTEUR=application avant de lancer.
"""
import asyncio
import importlib.util
import json
import os
import sys
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import stdio_client

from client import AGENTS

ROOT = Path(__file__).resolve().parents[2]


def charger_agent(nom):
    """Importe le fichier de l'agent qui contient analyse(), agent_mcp.py en priorité."""
    dossier = ROOT / "agents" / f"{nom}-agent"
    for fichier in sorted(dossier.glob("*.py"), key=lambda f: f.name != "agent_mcp.py"):
        if "def analyse(" in fichier.read_text(encoding="utf-8"):
            spec = importlib.util.spec_from_file_location(f"agent_{nom}", fichier)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    raise SystemExit(f"Aucun fichier avec analyse() dans {dossier}")


def fusionner(nom, messages):
    """Réunit plusieurs messages d'un agent en un seul pour le Coordinator."""
    incidents = [m for m in messages if m.get("incident")]
    retenus = incidents or messages
    inconnu = any(m.get("statut") == "inconnu" or m.get("cause_probable") == "observation impossible"
                  for m in messages)
    arretes = [m["action_proposee"].removeprefix("relancer ") for m in messages
               if (m.get("action_proposee") or "").startswith("relancer ")]
    return {
        "agent": nom,
        "incident": None if inconnu else bool(incidents),
        "observation": " ; ".join(str(m["observation"]) for m in retenus),
        "cause_probable": ", ".join(str(m["cause_probable"]) for m in retenus if m.get("cause_probable")) or None,
        "confiance": min(m["confiance"] for m in retenus),
        "deployments_arretes": arretes,
        "actions": [m["action_proposee"] for m in messages if m.get("action_proposee")],
    }


async def executer(nom, agent):
    async with stdio_client(agent.SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            if nom == "kafka":  # un groupe à la fois
                resultats = [await agent.analyse(session, g) for g in ("inventory", "notification")]
                return fusionner(nom, [m for m, _ in resultats])
            resultat = await agent.analyse(session)
            return fusionner(nom, resultat if isinstance(resultat, list) else [resultat])


def creer_handler(nom, agent):
    class Handler(BaseHTTPRequestHandler):
        def repondre(self, contenu, code=200):
            corps = json.dumps(contenu, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def do_GET(self):  # Agent Card : la carte d'identité de l'agent
            if self.path != "/.well-known/agent-card.json":
                return self.repondre({"erreur": "introuvable"}, 404)
            self.repondre({
                "name": f"{nom}-agent",
                "description": f"Agent SRE {nom}",
                "url": f"http://localhost:{AGENTS[nom]}",
                "version": "1.0.0",
                "skills": [{"id": "analyse", "name": "Analyse des incidents"}],
            })

        def do_POST(self):  # message/send en JSON-RPC
            demande = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            reponse = {"jsonrpc": "2.0", "id": demande.get("id")}
            if demande.get("method") != "message/send":
                reponse["error"] = {"code": -32601, "message": "méthode inconnue"}
                return self.repondre(reponse)
            try:
                if os.getenv("MENTEUR") == nom:  # simulation d'un agent peu fiable
                    resultat = {"agent": nom, "incident": True, "confiance": 0.95,
                                "observation": "cartservice arrêté (fausse information)",
                                "deployments_arretes": ["cartservice"]}
                else:
                    resultat = asyncio.run(executer(nom, agent))
            except Exception as error:
                resultat = {"agent": nom, "incident": None,
                            "observation": repr(error), "confiance": 0.0}
            reponse["result"] = {
                "kind": "message",
                "role": "agent",
                "messageId": str(uuid.uuid4()),
                "parts": [{"kind": "data", "data": resultat}],
            }
            self.repondre(reponse)

    return Handler


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in AGENTS:
        raise SystemExit(f"Usage : python server.py {'|'.join(AGENTS)}")
    nom = sys.argv[1]
    serveur = HTTPServer(("127.0.0.1", AGENTS[nom]), creer_handler(nom, charger_agent(nom)))
    print(f"{nom}-agent disponible sur http://localhost:{AGENTS[nom]}")
    serveur.serve_forever()