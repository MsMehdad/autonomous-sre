# Autonomous-SRE

## 1. Présentation du projet

**Autonomous-SRE** est un projet visant à concevoir une plateforme intelligente de supervision et de gestion autonome des systèmes distribués.

L'objectif est de développer un système capable de surveiller une application, détecter automatiquement les incidents, analyser leurs causes et proposer ou exécuter des actions correctives avec un minimum d'intervention humaine.

Le projet utilise **Google Online Boutique** comme application distribuée de démonstration. Cette application constitue l'environnement sur lequel sont développés et testés les mécanismes de supervision, de détection d'anomalies et de remédiation automatique.

Projet de module Systèmes Multi-Agents (IDSCC5, ENSAO).

### Objectifs principaux

- Superviser les microservices et l'infrastructure.
- Collecter et analyser les métriques, les logs et les événements.
- Détecter les pannes et les comportements anormaux.
- Identifier les causes possibles des incidents.
- Coordonner plusieurs agents intelligents spécialisés.
- Proposer et appliquer des actions correctives.
- Évaluer les résultats des actions de remédiation.
- Garantir la sécurité, la traçabilité et la fiabilité des opérations.

---

## 2. Architecture générale

```text
chaos-engine -> application sur Kubernetes -> Prometheus, Loki, Kafka, PostgreSQL
             -> serveurs MCP -> 6 agents -> A2A -> Coordinator
             -> accord humain (si risque élevé) -> remédiation
             -> vérification -> journal et score de confiance
```

Le projet est organisé autour de plusieurs composants :

```text
autonomous-sre/
│
├── online-boutique/             # Application de démonstration
│
├── additional-services/         # Services complémentaires
│   ├── order-db-service/
│   ├── notification-consumer/
│   └── inventory-consumer/
│
├── infrastructure/              # Composants d'infrastructure
│   ├── postgres/
│   ├── kafka/
│   └── redis/
│
├── monitoring/                  # Supervision et observabilité
│   ├── prometheus/
│   ├── grafana/
│   ├── loki/
│   └── alloy/
│
├── agents/                      # Agents intelligents
│   ├── application-agent/
│   ├── database-agent/
│   ├── network-agent/
│   ├── infrastructure-agent/
│   ├── kafka-agent/
│   ├── security-agent/
│   ├── coordinator/             # agent_coordinator.py
│   └── centralise/              # agent_centralise.py (comparaison)
│
├── communication/               # Communication entre agents
│   ├── a2a/                     # client.py, server.py
│   └── messages/
│
├── mcp-servers/                 # Serveurs MCP
│   ├── prometheus/
│   ├── loki/
│   ├── kafka/
│   ├── network/
│   ├── database/
│   └── security/
│
├── chaos-engine/                # Simulation de pannes (chaos.py)
├── remediation/                 # Actions correctives
├── trust/                       # Score de fiabilité des agents (trust.py)
├── evaluation/                  # Évaluation des résultats (evaluation.py)
├── demarrer.py                  # Lance les accès, les agents et le Coordinator
│
├── README.md
├── CONTRIBUTING.md
├── .gitignore
├── .editorconfig
└── .env.example
```

La remédiation est actuellement réalisée par le Coordinator.

---

## 3. Application de démonstration : Online Boutique

Le projet utilise l'application open source **Google Online Boutique**.

Il s'agit d'une application e-commerce composée de plusieurs microservices indépendants qui communiquent entre eux.

Elle permet de simuler un environnement distribué réaliste et de tester les mécanismes de supervision et de gestion des incidents.

Dépôt officiel :  
https://github.com/GoogleCloudPlatform/microservices-demo

### Principaux microservices

- **Frontend** : interface web de la boutique.
- **CartService** : gestion du panier.
- **CheckoutService** : traitement des commandes.
- **PaymentService** : traitement des paiements.
- **ProductCatalogService** : catalogue des produits.
- **RecommendationService** : recommandations de produits.
- **CurrencyService** : conversion des devises.
- **ShippingService** : gestion de la livraison.
- **EmailService** : envoi des emails.
- **AdService** : gestion des publicités.
- **Redis Cart** : stockage des données du panier.
- **LoadGenerator** : génération de trafic pour tester l'application.

---

## 4. Services complémentaires

Plusieurs services supplémentaires enrichissent l'environnement de démonstration :

| Service | Rôle |
|---|---|
| Order DB Service | Gestion et stockage des commandes |
| Notification Consumer | Consommation des événements et notifications |
| Inventory Consumer | Gestion des événements liés au stock |
| PostgreSQL | Base de données relationnelle (volume persistant `postgres-data`) |
| Kafka | Communication événementielle |
| Redis | Cache et stockage temporaire |

---

## 5. Agents intelligents

Le système repose sur plusieurs agents spécialisés. Chaque agent est responsable d'un domaine précis et ne voit qu'une partie du système (observabilité partielle).

| Agent | Responsabilité | Port |
|---|---|---|
| Infrastructure Agent | Deployments, pods, redémarrages, mémoire et CPU | 8001 |
| Application Agent | Erreurs applicatives dans les logs | 8002 |
| Kafka Agent | État des consommateurs Kafka et retard (lag) | 8003 |
| Network Agent | Services sans adresse, DNS, pertes et erreurs réseau | 8004 |
| Security Agent | Événements de sécurité (mots de passe refusés) | 8005 |
| Database Agent | État de PostgreSQL, connexions et requêtes lentes | 8006 |
| Coordinator Agent | Corréler les analyses et organiser la réponse aux incidents | |

Les agents utilisent des règles déterministes, sans LLM.

### Communication

- **MCP** relie un agent à ses outils et à ses données.
- **A2A** (version simplifiée, JSON-RPC sur HTTP) relie le Coordinator aux agents. Chaque agent publie une Agent Card.

### Fonctionnement général

1. Les outils de monitoring collectent les métriques et les logs.
2. Les agents analysent les informations de leur domaine.
3. Le Coordinator Agent centralise les résultats.
4. Il attribue une probabilité à chaque hypothèse de cause.
5. Il vérifie les hypothèses dans Kubernetes et met les probabilités à jour.
6. Le système propose une action corrective.
7. Une action à faible risque est exécutée automatiquement, une action à risque élevé demande un accord humain.
8. Le système vérifie si le problème est résolu et propose d'annuler l'action en cas d'échec.

### Actions correctives

| Constat | Action | Risque |
|---|---|---|
| Service à 0 réplique | `kubectl scale` à 1 | Faible |
| Service qui vise les mauvais pods | Correction du sélecteur | Faible |
| Pods en échec (version ou configuration) | `kubectl rollout undo` | Élevé |
| Pods pas encore prêts, sans échec | Aucune action | |

### Confiance

Chaque accusation d'un agent est contrôlée dans Kubernetes.

- Fiabilité = (accusations justes + 1) / (accusations + 2).
- Poids d'un avis = confiance annoncée x fiabilité.

---

## 6. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Agents, Coordinator, chaos engine et évaluation |
| Docker | Conteneurisation |
| Kubernetes | Orchestration des conteneurs |
| Docker Desktop | Environnement local de développement |
| kind | Cluster Kubernetes local |
| kubectl | Gestion du cluster Kubernetes |
| Skaffold | Déploiement et développement Kubernetes |
| Prometheus | Collecte des métriques |
| Grafana | Visualisation et tableaux de bord |
| Loki | Centralisation des logs |
| Alloy | Collecte et transmission de données d'observabilité |
| PostgreSQL | Base de données |
| Kafka | Communication événementielle |
| Redis | Cache |
| MCP | Accès standardisé aux outils et aux données |
| A2A | Communication entre agents |

---

# 7. Installation et configuration

Cette section décrit la configuration de l'environnement local réalisée sous Windows avec PowerShell.

## 7.1. Prérequis

Installer les outils suivants :

- Windows 10 ou Windows 11.
- Docker Desktop.
- Kubernetes activé dans Docker Desktop.
- kubectl.
- Skaffold.
- Git.
- Un compte GitHub.
- Python 3.

Vérifier les installations :

```powershell
docker --version
kubectl version --client
skaffold version
git --version
python --version
```

## 7.2. Récupération du projet

Cloner le dépôt GitHub :

```powershell
git clone <URL_DU_DEPOT_GITHUB>
```

Entrer dans le projet :

```powershell
cd autonomous-sre
```

Créer et utiliser la branche de développement :

```powershell
git checkout develop
```

## 7.3. Configuration de Docker Desktop

1. Installer et démarrer Docker Desktop.
2. Ouvrir les paramètres Docker Desktop.
3. Activer Kubernetes dans les paramètres Kubernetes.
4. Attendre que le cluster soit opérationnel.

Vérifier la connexion :

```powershell
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

Le nœud Kubernetes doit être à l'état `Ready`.

## 7.4. Installation de Skaffold

Skaffold permet de faciliter le déploiement des applications Kubernetes.

Installation avec Windows Package Manager :

```powershell
winget install --id Google.ContainerTools.Skaffold -e
```

Vérifier :

```powershell
skaffold version
```

## 7.5. Récupération de Google Online Boutique

Le dépôt officiel a été cloné dans un dossier temporaire :

```powershell
git clone https://github.com/GoogleCloudPlatform/microservices-demo.git microservices-demo-temp
```

Les fichiers de l'application ont ensuite été copiés dans le dossier `online-boutique` du projet.

Depuis la racine de `autonomous-sre` :

```powershell
robocopy ..\microservices-demo-temp .\online-boutique /E /XD .git
```

Cette commande copie les fichiers de l'application sans copier son dossier Git interne.

## 7.6. Déploiement de l'application

Le déploiement de l'application Online Boutique a été effectué sur le cluster Kubernetes local.

Vérifier les ressources :

```powershell
kubectl get nodes
kubectl get pods
kubectl get services
```

Les pods doivent être à l'état `Running` et prêts.

Pour afficher les détails des pods :

```powershell
kubectl get pods -o wide
```

## 7.7. Accès à la boutique

Pour accéder à l'interface web depuis la machine locale, exécuter :

```powershell
kubectl port-forward service/frontend 8080:80
```

Garder cette fenêtre PowerShell ouverte.

Ouvrir ensuite le navigateur à l'adresse :

http://localhost:8080

La boutique Online Boutique doit alors être accessible.

Pour arrêter le transfert de port, utiliser :

```text
Ctrl + C
```

Cela arrête uniquement le port-forward, pas les services Kubernetes.

## 7.8. Environnement Python

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

# 8. Utilisation

Toutes les commandes se lancent depuis la racine du projet, avec le `.venv` activé.

## 8.1. Lancer le système

```powershell
python demarrer.py
```

Le script ouvre les accès à Prometheus (port 9090) et Loki (port 3100), démarre les six agents, lance le Coordinator puis arrête ce qu'il a démarré. Les sorties des agents sont dans `logs/`.

## 8.2. Injecter une panne

```powershell
python chaos-engine/chaos.py liste
python chaos-engine/chaos.py arret emailservice
python chaos-engine/chaos.py memoire recommendationservice
python chaos-engine/chaos.py version currencyservice
python chaos-engine/chaos.py reseau cartservice
python chaos-engine/chaos.py restaurer
```

| Type | Effet |
|---|---|
| `arret` | Le deployment passe à 0 réplique |
| `memoire` | Limite mémoire réduite à 8 Mi |
| `version` | Image inexistante |
| `reseau` | Le Service ne trouve plus ses pods |

Toujours terminer par `restaurer`.

## 8.3. Scénario complet

```powershell
python chaos-engine/chaos.py version currencyservice
Start-Sleep -Seconds 90
python demarrer.py
python chaos-engine/chaos.py restaurer
```

L'attente laisse à Prometheus le temps de voir la panne.

## 8.4. Simuler un agent peu fiable

```powershell
$env:MENTEUR="network"
$env:MENTEUR_MODE="fausse"
python demarrer.py
Remove-Item Env:MENTEUR, Env:MENTEUR_MODE
```

`fausse` invente une panne, `cache` affirme que tout va bien.

## 8.5. Évaluation

```powershell
python evaluation/evaluation.py --essais 2
python evaluation/evaluation.py --essais 2 --centralise
```

Sept cas (sans panne, `arret`, `memoire`, `version`, `reseau`, arrêt de `inventory-consumer`, arrêt de `postgres`) et quatre configurations (centralisé, multi-agents, menteur qui invente, menteur qui cache). Les résultats sont des fichiers CSV dans `evaluation/`. Pendant l'évaluation, l'accord humain est simulé et toujours positif.

---

# 9. Vérification et dépannage

### Vérifier les pods

```powershell
kubectl get pods
```

### Vérifier les services

```powershell
kubectl get services
```

### Consulter les événements Kubernetes

```powershell
kubectl get events --sort-by=.metadata.creationTimestamp
```

### Consulter les logs d'un pod

Remplacer le nom du pod par celui obtenu avec `kubectl get pods` :

```powershell
kubectl logs <NOM_DU_POD>
```

Pour suivre les logs en temps réel :

```powershell
kubectl logs -f <NOM_DU_POD>
```

### Redémarrer un déploiement

```powershell
kubectl rollout restart deployment/<NOM_DU_DEPLOIEMENT>
```

### Vérifier l'état d'un déploiement

```powershell
kubectl get deployments
kubectl rollout status deployment/<NOM_DU_DEPLOIEMENT>
```

### Après un redémarrage du cluster

Attendre que tous les pods soient prêts, sans nouveaux redémarrages, avant de lancer un test.

---

# 10. État actuel du projet

- [x] Création du dépôt GitHub privé.
- [x] Création des branches `main` et `develop`.
- [x] Mise en place de la structure du projet.
- [x] Récupération du code source Google Online Boutique.
- [x] Installation de Docker Desktop.
- [x] Installation et configuration de Kubernetes local.
- [x] Installation de kubectl.
- [x] Installation de Skaffold.
- [x] Déploiement des microservices Online Boutique.
- [x] Vérification des pods Kubernetes.
- [x] Accès à la boutique via `http://localhost:8080`.
- [x] Collecte des métriques avec Prometheus et des logs avec Loki.
- [x] Grafana, avec les sources de données Prometheus et Loki.
- [x] Serveurs MCP et six agents spécialisés.
- [x] Communication A2A.
- [x] Coordinator : hypothèses, diagnostic, remédiation, vérification, annulation.
- [x] Score de confiance et agent peu fiable.
- [x] Chaos engine.
- [x] Agent centralisé.
- [x] Tests sur le cluster.
- [ ] Évaluation finale.

### Prochaines étapes

1. Lancer l'évaluation finale avec deux essais par scénario.
2. Analyser les résultats (tableaux et graphiques).
3. Rédiger le rapport et préparer la présentation.

### Limites connues

- La vérification porte sur les services mis en cause par les agents : une panne que seul un agent menteur peut voir n'est pas détectée.
- La panne Kafka testée est l'arrêt d'un consommateur, pas du broker.
- Les probabilités reposent sur des valeurs choisies (cause inconnue 0,1, vérification 0,95 ou 0,05).
- L'agent centralisé réutilise les règles d'analyse des agents.

---

# 11. Contribution

Le projet est organisé autour de la branche principale `main` et de la branche de développement `develop`.

Pour contribuer :

```powershell
git checkout develop
git pull origin develop
```

Créer une branche pour une nouvelle fonctionnalité :

```powershell
git checkout -b feature/nom-de-la-fonctionnalite
```

Après les modifications :

```powershell
git add .
git commit -m "feat: description de la fonctionnalite"
git push origin feature/nom-de-la-fonctionnalite
```

Les modifications peuvent ensuite être proposées dans une Pull Request vers `develop`.

---

## Tableau de bord Grafana

1. Ouvrir l'accès : `kubectl port-forward -n monitoring svc/grafana 3000:80`
2. Aller sur http://localhost:3000
3. Dashboards, puis New, puis Import
4. Charger `monitoring/grafana/dashboard-sre.json`


## 12. Licence et références

- Application de démonstration : [GoogleCloudPlatform/microservices-demo](https://github.com/GoogleCloudPlatform/microservices-demo)
- Docker : https://docs.docker.com/
- Kubernetes : https://kubernetes.io/docs/
- Skaffold : https://skaffold.dev/docs/
- Prometheus : https://prometheus.io/docs/
- Grafana : https://grafana.com/docs/
- Apache Kafka : https://kafka.apache.org/documentation/

---

**Autonomous-SRE — Toward Intelligent and Autonomous Site Reliability Engineering.**