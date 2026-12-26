"""
AGENT CENTRALISE - un seul programme qui voit toute la télémétrie.

Aucun message A2A, aucun score de confiance. Le diagnostic et la réparation
sont ceux du Coordinator, pour une comparaison équitable.

Usage (à la racine) : python agents/centralise/agent_centralise.py
(les accès Prometheus et Loki doivent être ouverts)
"""
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "communication/a2a"))
sys.path.append(str(ROOT / "agents/coordinator"))

import agent_coordinator as coordinateur
import server
from client import AGENTS

# les fonctions d'observation des six domaines, chargées dans ce seul programme
DOMAINES = {nom: server.charger_agent(nom) for nom in AGENTS}


def observer(nom):
    """Lit directement les données d'un domaine, sans A2A."""
    try:
        return asyncio.run(server.executer(nom, DOMAINES[nom]))
    except Exception as error:
        return {"agent": nom, "incident": None,
                "observation": str(error), "confiance": 0.0}


def journaliser(event):
    event["heure"] = datetime.now().isoformat(timespec="seconds")
    with open(Path(__file__).with_name("journal.jsonl"), "a", encoding="utf-8") as journal:
        journal.write(json.dumps(event, ensure_ascii=False) + "\n")


# On remplace ce qui est propre au multi-agents
coordinateur.appeler = observer              # lecture directe au lieu d'A2A
coordinateur.record = journaliser            # journal séparé
coordinateur.fiabilite = lambda agent: 1.0   # pas de score de confiance
coordinateur.noter = lambda agent, correct: None


if __name__ == "__main__":
    coordinateur.main()
    print("Demandes A2A : 0")