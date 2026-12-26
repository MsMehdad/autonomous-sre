# Évaluation

`evaluation.py` rejoue les mêmes pannes et mesure le comportement du système.

## Lancer

Depuis la racine du projet, avec le `.venv` activé et `demarrer.py` arrêté :

    python evaluation/evaluation.py

Options :

| Option | Défaut | Rôle |
|---|---|---|
| `--essais` | 1 | Nombre de répétitions de chaque test |
| `--attente` | 90 | Secondes d'attente avant et après chaque test |

Exemple avec trois répétitions (environ trois fois plus long) :

    python evaluation/evaluation.py --essais 3

Ne pas toucher au cluster pendant l'exécution. Après une interruption, lancer :

    python chaos-engine/chaos.py restaurer

## Déroulement d'un test

Injection de la panne, attente, Coordinator, mesure, restauration, attente.

## Cas testés

Sans panne, `arret` (emailservice), `memoire` (recommendationservice),
`version` (currencyservice), `reseau` (cartservice).

## Configurations

| Nom | Agent network |
|---|---|
| `multi_agents` | Honnête |
| `menteur_fausse` | Accuse `adservice` à tort |
| `menteur_cache` | Affirme que tout va bien |

## Colonnes du CSV

| Colonne | Signification |
|---|---|
| `detecte` | Le service visé est désigné comme suspect |
| `cause_identifiee` | La panne est confirmée sur le service visé |
| `temps_identification_s` | Secondes depuis le lancement du Coordinator (attente exclue) |
| `retabli` | La réparation a réussi |
| `actions_inutiles` | Actions proposées sur un autre service |
| `fausses_alertes` | Accusations rejetées par la vérification Kubernetes |
| `demandes_a2a` | Nombre de demandes envoyées aux agents |
| `duree_s` | Durée totale d'exécution du Coordinator |

## Fichiers générés

| Fichier | Contenu |
|---|---|
| `resultats_AAAAMMJJ_HHMM.csv` | Résultats |
| `scores_avant.json` | Copie des scores de confiance avant l'évaluation |
| `../logs/evaluation.log` | Sortie des agents et des accès |

## Limites

- L'approbation humaine est simulée et accepte toutes les actions.
- Les scores de confiance sont remis à zéro à chaque configuration.
- L'agent centralisé n'est pas encore évalué.
- Aucun LLM n'est utilisé : la consommation de tokens est nulle.