"""Client A2A simplifié : envoie une demande d'analyse à un agent."""
import json
import urllib.request
import uuid

# Registre des agents et de leurs ports
AGENTS = {
    "infrastructure": 8001,
    "application": 8002,
    "kafka": 8003,
    "network": 8004,
    "security": 8005,
    "database": 8006,
}


def envoyer(nom, texte="analyse"):
    demande = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {"message": {
            "kind": "message",
            "role": "user",
            "messageId": str(uuid.uuid4()),
            "parts": [{"kind": "text", "text": texte}],
        }},
    }
    requete = urllib.request.Request(
        f"http://127.0.0.1:{AGENTS[nom]}",
        data=json.dumps(demande).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(requete, timeout=90) as reponse:
            return json.load(reponse)["result"]["parts"][0]["data"]
    except (OSError, KeyError, ValueError) as error:
        return {"agent": f"{nom}-agent", "incident": None,
                "observation": f"agent injoignable : {error}", "confiance": 0.0}