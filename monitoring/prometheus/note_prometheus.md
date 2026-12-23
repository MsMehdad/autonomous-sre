# Prometheus – Monitoring Architecture

## 1. Prometheus Server Installation

We'll be installing Prometheus Server using the Helm package.

Once you have the Helm package, you will be able to deploy Prometheus Server in the Kubernetes cluster.

After deploying Prometheus Server, we need to configure **Service Discovery** to allow Prometheus to automatically identify which services and Pods are available in the Kubernetes cluster and where their metrics endpoints are located.

### Service Discovery – Main Purpose

Service Discovery allows Prometheus to:
- Automatically identify available services and Pods.
- Discover their metrics endpoints.
- Monitor targets dynamically, even when services or Pods change.

---

## 2. Alertmanager – Alert Management

Prometheus Server calls Alertmanager to manage and send notifications about detected alerts.

### Example: emailservice is unavailable

1. **Prometheus Server:** Detects that emailservice is unavailable.
2. **Alertmanager:** Receives the alert from Prometheus and sends a notification (Email, Slack, Webhook...).
3. **Autonomous-SRE Agents:** Are responsible for analyzing the incident and deciding how to fix the problem.

**Important:** Alertmanager is included in the `kube-prometheus-stack` Helm package. We don't need to install it separately.

### Alert Management Flow

Prometheus Server → Alertmanager → Notification → Autonomous-SRE Agents

---

## 3. Node Exporter – Infrastructure Metrics Collection

Node Exporter is a component that collects hardware and operating system metrics from Kubernetes nodes and makes them available to Prometheus.

### What metrics does Node Exporter collect?

| Metric | Why collect it? |
|---|---|
| CPU usage | Detect if the processor is overloaded. |
| RAM usage | Detect if memory is almost full. |
| Disk usage | Detect if storage is running out. |
| Network traffic | Detect unusual network activity. |

### Why do we collect these metrics?

These metrics help Prometheus detect infrastructure problems and allow Autonomous-SRE agents to investigate their causes.

### Metrics Collection Flow

Node Exporter → Prometheus Server → Alertmanager → Autonomous-SRE Agents

---

## 4. Time Series Database (TSDB)

Prometheus Server stores time-series data in its internal database called **Time Series Database (TSDB)**.

### What is time-series data?

Prometheus collects measurements and stores them with their timestamps.

### Example: CPU Usage Over Time

| Timestamp | CPU Usage |
|---|---:|
| 10:00 | 25% |
| 10:01 | 40% |
| 10:02 | 65% |
| 10:03 | 95% |

### Why is this useful for Autonomous-SRE?

This history helps your agents investigate when the problem started and how it evolved.

For example, agents can analyze the CPU usage history to understand how resource consumption increased over time and identify potential causes of an incident.

---

## 5. Overall Prometheus Architecture

### Main Components and Their Responsibilities

| Component | Responsibility |
|---|---|
| Prometheus Server | Collects metrics, evaluates alerting rules and stores time-series data. |
| Service Discovery | Automatically identifies monitoring targets in Kubernetes. |
| Alertmanager | Manages and sends notifications about detected alerts. |
| Node Exporter | Collects hardware and operating system metrics from Kubernetes nodes. |
| TSDB | Stores metrics with their timestamps. |

### Complete Monitoring Flow

**Kubernetes Cluster**
- Online Boutique services and Pods
- Kubernetes nodes

↓

**Node Exporter**
- Collects CPU, RAM, disk and network metrics.

↓

**Prometheus Server**
- Discovers monitoring targets.
- Collects metrics.
- Stores time-series data in TSDB.
- Evaluates alerting rules.

↓

**Alertmanager**
- Receives triggered alerts.
- Manages and sends notifications.

↓

**Autonomous-SRE**
- Agents analyze incidents.
- Identify root causes.
- Decide on appropriate corrective actions.
- Remediation component executes authorized actions.

## 5. PromQL – Prometheus Query Language

### 1. What is PromQL?

PromQL (Prometheus Query Language) is the query language used to retrieve, filter, calculate and analyze metrics stored in Prometheus.

Prometheus collects and stores metrics, while PromQL allows us to query and analyze these metrics.

### 2. Why do we need PromQL?

PromQL allows us to:
- Retrieve specific metrics.
- Filter metrics using labels.
- Calculate CPU and memory usage.
- Analyze network traffic.
- Identify abnormal resource consumption.
- Create queries for alerting rules.

### 3. Examples of PromQL Queries

| Query | Purpose |
|---|---|
| `up` | Check whether Prometheus monitoring targets are reachable. |
| `node_memory_MemAvailable_bytes` | Check available memory. |
| `node_filesystem_avail_bytes` | Check available disk space. |
| `rate(node_network_receive_bytes_total[5m])` | Calculate incoming network traffic rate over the last 5 minutes. |

**Example:**

```promql
up
```

- `1` = Prometheus successfully scraped the target.
- `0` = Prometheus failed to scrape the target.

### 4. How does PromQL work?

1. Node Exporter and applications expose metrics.
2. Prometheus Server collects these metrics.
3. Prometheus stores them in TSDB.
4. PromQL queries and analyzes the stored metrics.
5. Grafana displays the query results, and alerting rules can use PromQL expressions to detect abnormal conditions.

### 5. Why is PromQL important for Autonomous-SRE?

PromQL allows Autonomous-SRE to retrieve and analyze monitoring metrics during incident investigation.

For example, if `emailservice` experiences high resource consumption, PromQL can be used to query CPU and memory metrics to help agents investigate the incident.

**Important:**

- Prometheus = Collects and stores metrics.
- PromQL = Queries and analyzes metrics.
- Alertmanager = Manages and sends alert notifications.
- Autonomous-SRE = Investigates incidents and helps fix problems.

---



Un Prometheus Helm Chart est un package qui permet d’installer Prometheus dans Kubernetes facilement, sans créer manuellement tous les fichiers YAML nécessaires

C'est quoi un Namespace ?
Un Namespace est un espace logique qui permet d'organiser et de séparer les ressources dans un même cluster Kubernetes.

Imagine ton cluster Kubernetes comme un immeuble avec plusieurs appartements.
- L'immeuble = Cluster Kubernetes.
- Les appartements = Namespaces.
- Les équipements dans chaque appartement = Pods, Services, Deployments, etc.
Chaque namespace permet de regrouper des ressources selon leur rôle.
2. Les namespaces de ton cluster
Voici ce que tu as actuellement :
Namespace	Rôle
default	Ressources créées sans namespace spécifié.
kube-system	Composants internes de Kubernetes.
kube-public	Ressources accessibles publiquement dans le cluster.
kube-node-lease	Informations de disponibilité des nodes (heartbeats).
local-path-storage	Gestion du stockage local.
monitoring	Notre espace dédié à Prometheus, Grafana et Alertmanager.





ClusterIP it means this service is accessible only inside your kubernetes cluster.but i want to accees now the prometheus instance from outside . for that i need to create anew service