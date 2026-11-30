# Orchestration : ce dont le reste de l'équipe a besoin

## Intégration (Docker Compose / Terraform)
- Image testée : `apache/airflow:2.10.5-python3.12`, base testée : `postgres:16.4`.
- Volumes : `airflow/dags` vers `/opt/airflow/dags`, `airflow/sql` vers `/opt/airflow/sql`,
  `data/entrees` vers `/opt/airflow/data/entrees`.
- Variables : `VENTES_DB_HOST`, `VENTES_DB_PORT` (5432 par défaut), `VENTES_DB_NAME`,
  `VENTES_DB_USER`, `VENTES_DB_PASSWORD`, `PLANIFICATION` (`@daily` par défaut).
- Il faut LocalExecutor (avec postgres-airflow) pour que les tâches s'exécutent en parallèle.
- Le DAG crée les tables (`sql/schema.sql`) : l'utilisateur d'Airflow doit en avoir le droit.

## Métriques et API
Table `executions` : `run_id`, `jour`, `statut` (`succes`, `echec`, `en_cours`),
`lignes_traitees`, `lignes_rejetees`, `duree_secondes`, `termine_le`.
Résultats : tables `ca_magasin` et `ca_produit`.

## Utilisation
    python data/generate.py --jours 7            # fichiers d'aujourd'hui et des 6 jours suivants
    airflow dags unpause pipeline_ventes
    airflow dags trigger pipeline_ventes

## Provoquer un échec qualité
    python data/generate.py --anomalies 0.2      # remplace les fichiers du jour
    airflow dags trigger pipeline_ventes

## Tests (E6)
    python3 -m venv .venv && . .venv/bin/activate
    pip install -r tests/requirements.txt
    pytest -v tests
