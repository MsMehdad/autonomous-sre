# Autonomous-SRE

## 1. Présentation du projet

**Autonomous-SRE** est un projet visant à concevoir une plateforme intelligente de supervision et de gestion autonome des systèmes distribués.

L'objectif est de développer un système capable de surveiller une application, détecter automatiquement les incidents, analyser leurs causes et proposer ou exécuter des actions correctives avec un minimum d'intervention humaine.

Le projet utilise **Google Online Boutique** comme application distribuée de démonstration. Cette application constitue l'environnement sur lequel seront développés et testés les mécanismes de supervision, de détection d'anomalies et de remédiation automatique.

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
├── monitoring/                   # Supervision et observabilité
│   ├── prometheus/
│   ├── grafana/
│   ├── loki/
│   └── alloy/
│
├── agents/                       # Agents intelligents
│   ├── application-agent/
│   ├── database-agent/
│   ├── network-agent/
│   ├── infrastructure-agent/
│   ├── kafka-agent/
│   └── security-agent/
│   └── coordinator/
│
├── communication/                # Communication entre agents
│   ├── a2a/
│   └── messages/
│
├── mcp-servers/                  # Serveurs MCP
│   ├── prometheus/
│   ├── loki/
│   ├── kubernetes/
│   └── kafka/
│
├── chaos-engine/                 # Simulation de pannes
├── remediation/                  # Actions correctives
├── trust/                        # Sécurité et confiance
├── evaluation/                   # Évaluation des résultats
│
├── README.md
├── CONTRIBUTING.md
├── .gitignore
├── .editorconfig
└── .env.example
```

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

## 4. Services complémentaires prévus

Le projet prévoit également plusieurs services supplémentaires pour enrichir l'environnement de démonstration :

| Service | Rôle |
|---|---|
| Order DB Service | Gestion et stockage des commandes |
| Notification Consumer | Consommation des événements et notifications |
| Inventory Consumer | Gestion des événements liés au stock |
| PostgreSQL | Base de données relationnelle |
| Kafka | Communication événementielle |
| Redis | Cache et stockage temporaire |

Ces composants sont prévus dans l'architecture du projet et seront intégrés progressivement.

---

## 5. Agents intelligents

Le système repose sur plusieurs agents spécialisés. Chaque agent est responsable d'un domaine précis.

| Agent | Responsabilité |
|---|---|
| Application Agent | Surveiller les microservices et détecter les erreurs applicatives |
| Database Agent | Analyser les performances et les problèmes des bases de données |
| Network Agent | Détecter les problèmes de communication réseau |
| Infrastructure Agent | Surveiller Kubernetes, les pods et les ressources système |
| Kafka Agent | Surveiller les brokers, les topics et les consommateurs Kafka |
| Security Agent | Détecter les problèmes et événements liés à la sécurité |
| Coordinator Agent | Coordonner les agents, centraliser leurs analyses et organiser la réponse aux incidents |

### Fonctionnement général

1. Les outils de monitoring collectent les métriques et les logs.
2. Les agents analysent les informations de leur domaine.
3. Le Coordinator Agent centralise les résultats.
4. Une anomalie ou un incident est identifié.
5. Le système propose une action corrective.
6. Le module de remédiation exécute les actions autorisées.
7. Le système vérifie si le problème est résolu.

---

## 6. Technologies utilisées

| Technologie | Utilisation |
|---|---|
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

Vérifier les installations :

```powershell
docker --version
kubectl version --client
skaffold version
git --version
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

---

# 8. Vérification et dépannage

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

---

# 9. État actuel du projet

La première étape consiste à mettre en place l'application de démonstration et son environnement Kubernetes.

État de l'environnement lors de la rédaction :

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

### Prochaines étapes

1. Mettre en place Prometheus pour collecter les métriques.
2. Configurer Grafana pour visualiser les métriques.
3. Intégrer Loki et Alloy pour la collecte des logs.
4. Développer les serveurs MCP.
5. Développer les agents intelligents spécialisés.
6. Mettre en place la communication entre agents avec A2A.
7. Développer le Coordinator Agent.
8. Implémenter le moteur de détection d'incidents.
9. Développer le moteur de remédiation automatique.
10. Tester le système avec des scénarios de chaos engineering.
11. Évaluer la fiabilité et les performances du système.

---

# 10. Contribution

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

## 11. Licence et références

- Application de démonstration : [GoogleCloudPlatform/microservices-demo](https://github.com/GoogleCloudPlatform/microservices-demo)
- Docker : https://docs.docker.com/
- Kubernetes : https://kubernetes.io/docs/
- Skaffold : https://skaffold.dev/docs/
- Prometheus : https://prometheus.io/docs/
- Grafana : https://grafana.com/docs/
- Apache Kafka : https://kafka.apache.org/documentation/

---

**Autonomous-SRE — Toward Intelligent and Autonomous Site Reliability Engineering.**