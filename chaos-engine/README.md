# Chaos Engine

Injecte des pannes reproductibles dans le cluster (namespace `default`) pour tester
la détection et la réparation. Les agents ne lisent pas ses fichiers : ils
diagnostiquent uniquement à partir de leurs observations.

## Types de panne

| Type | Effet | Réparation proposée par le Coordinator |
|---|---|---|
| `arret` | Le deployment passe à 0 réplique | `kubectl scale` à 1 |
| `memoire` | Limite mémoire réduite à 8 Mi | `kubectl rollout undo` |
| `version` | Image inexistante | `kubectl rollout undo` |
| `reseau` | Le Service ne trouve plus ses pods | Correction du sélecteur |

`reseau` nécessite un Service portant le même nom que le deployment.

## Commandes

À exécuter à la racine du projet, avec le `.venv` activé.

Lister les deployments :

    python chaos-engine/chaos.py liste

Test complet :

    python chaos-engine/chaos.py version currencyservice
    Start-Sleep -Seconds 90
    kubectl get deployment currencyservice -n default
    python demarrer.py
    python chaos-engine/chaos.py restaurer

1. Injecte la panne.
2. Attend que Prometheus la voie.
3. Confirme la panne (`READY` à `0/1` pour une panne `arret` ou `version`).
4. Lance les agents et le Coordinator ; répondre `o` ou `n`.
5. Restaure l'état sauvegardé avant le test suivant.

Autres exemples :

    python chaos-engine/chaos.py arret emailservice
    python chaos-engine/chaos.py memoire recommendationservice
    python chaos-engine/chaos.py reseau cartservice

## Fichiers générés

| Fichier | Contenu |
|---|---|
| `pannes.json` | État sauvegardé avant chaque panne, utilisé par `restaurer` |
| `journal.jsonl` | Pannes et restaurations avec leur heure |

## Règles

- Injecter une seule panne à la fois pendant l'évaluation.
- Toujours terminer par `restaurer`.
- Ne pas supprimer `pannes.json` avant la restauration.