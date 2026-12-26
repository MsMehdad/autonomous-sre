# Communication entre agents (A2A)

Version simplifiée du protocole A2A : des messages JSON-RPC échangés en HTTP,
en local.

```text
Coordinator --> client.py --HTTP--> server.py --> analyse() de l'agent --> MCP
            <---------------- diagnostic en JSON ----------------
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `a2a/client.py` | Registre des agents et fonction `envoyer()`, utilisée par le Coordinator |
| `a2a/server.py` | Expose un agent en HTTP (un processus par agent) |

## Ports

| Agent | Port |
|---|---|
| infrastructure | 8001 |
| application | 8002 |
| kafka | 8003 |
| network | 8004 |
| security | 8005 |
| database | 8006 |

## Commandes

Depuis la racine du projet, avec le `.venv` activé.

Démarrer un agent :

    python communication/a2a/server.py kafka

Lire sa carte d'identité (Agent Card), dans un autre terminal :

    curl.exe http://localhost:8003/.well-known/agent-card.json

Démarrer les six agents et le Coordinator :

    python demarrer.py

## Échanges

| Requête | Effet |
|---|---|
| `GET /.well-known/agent-card.json` | Renvoie la description de l'agent |
| `POST /` avec la méthode `message/send` | Lance l'analyse et renvoie le diagnostic |

## Format d'un diagnostic

| Champ | Signification |
|---|---|
| `agent` | Nom de l'agent |
| `incident` | `true`, `false` ou `null` (impossible de conclure) |
| `confiance` | Valeur entre 0 et 1 |
| `observation` | Ce que l'agent a vu |
| `deployments_arretes` | Services arrêtés (facultatif) |
| `deployments_en_probleme` | Services en difficulté (facultatif) |

Un agent injoignable est signalé avec `incident: null` et une confiance de 0.

## Agent peu fiable

| Variable | Valeurs |
|---|---|
| `MENTEUR` | Nom de l'agent qui ment |
| `MENTEUR_MODE` | `fausse` (invente une panne) ou `cache` (nie les pannes) |
| `MENTEUR_CIBLE` | Service accusé (`cartservice` par défaut) |

    $env:MENTEUR="network"
    $env:MENTEUR_MODE="fausse"
    python demarrer.py
    Remove-Item Env:MENTEUR, Env:MENTEUR_MODE

La dernière commande désactive le menteur dans le terminal.