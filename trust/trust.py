"""Confiance des agents : un score par agent, gardé dans scores.json."""
import json
from pathlib import Path

FICHIER = Path(__file__).with_name("scores.json")


def lire():
    if not FICHIER.exists():
        return {}
    return json.loads(FICHIER.read_text(encoding="utf-8"))


def fiabilite(agent):
    """(diagnostics corrects + 1) / (total + 2) : un nouvel agent vaut 0.5."""
    score = lire().get(agent, {"corrects": 0, "total": 0})
    return (score["corrects"] + 1) / (score["total"] + 2)


def noter(agent, correct):
    """Ajoute le résultat d'un diagnostic au score de l'agent."""
    scores = lire()
    score = scores.setdefault(agent, {"corrects": 0, "total": 0})
    score["total"] += 1
    score["corrects"] += int(correct)
    FICHIER.write_text(json.dumps(scores, indent=2), encoding="utf-8")