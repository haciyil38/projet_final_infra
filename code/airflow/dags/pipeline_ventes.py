"""DAG quotidien : fichiers de ventes -> contrôle qualité -> PostgreSQL -> agrégats."""
import logging
import os
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pendulum
import psycopg2
from psycopg2.extras import execute_values
from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException

from ventes import transform

DOSSIER_ENTREES = Path(os.getenv("DOSSIER_ENTREES", "/opt/airflow/data/entrees"))
SCHEMA_SQL = Path(os.getenv("SCHEMA_SQL", "/opt/airflow/sql/schema.sql"))
log = logging.getLogger(__name__)


@contextmanager
def base():
    """Connexion à la base des ventes : une transaction par bloc."""
    connexion = psycopg2.connect(
        host=os.environ["VENTES_DB_HOST"],
        port=os.getenv("VENTES_DB_PORT", "5432"),
        dbname=os.environ["VENTES_DB_NAME"],
        user=os.environ["VENTES_DB_USER"],
        password=os.environ["VENTES_DB_PASSWORD"],
    )
    try:
        with connexion, connexion.cursor() as curseur:
            yield curseur
    finally:
        connexion.close()


def jour_traite(contexte):
    """Date traitée : paramètre `jour` du déclenchement, sinon date de l'exécution."""
    conf = contexte["dag_run"].conf or {}
    return conf.get("jour") or contexte["data_interval_end"].date().isoformat()


def journaliser(contexte, statut, traitees=0, rejetees=0):
    run = contexte["dag_run"]
    duree = (pendulum.now("UTC") - run.start_date).total_seconds() if run.start_date else None
    with base() as cur:
        cur.execute(
            """INSERT INTO executions
                 (run_id, jour, statut, lignes_traitees, lignes_rejetees, duree_secondes)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (run_id) DO UPDATE SET
                 statut = EXCLUDED.statut,
                 lignes_traitees = GREATEST(executions.lignes_traitees, EXCLUDED.lignes_traitees),
                 lignes_rejetees = GREATEST(executions.lignes_rejetees, EXCLUDED.lignes_rejetees),
                 duree_secondes = EXCLUDED.duree_secondes,
                 termine_le = now()""",
            (run.run_id, jour_traite(contexte), statut, traitees, rejetees, duree),
        )


def signaler_echec(contexte):
    """Callback d'échec définitif d'une tâche : journal Airflow et table executions."""
    log.error("INCIDENT tache=%s run=%s erreur=%s", contexte["task_instance"].task_id,
              contexte["dag_run"].run_id, contexte.get("exception"))
    try:
        journaliser(contexte, "echec")
    except Exception:
        log.exception("Impossible d'enregistrer l'échec en base")


@dag(
    dag_id="pipeline_ventes",
    schedule=os.getenv("PLANIFICATION", "@daily"),
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(seconds=30),
        "on_failure_callback": signaler_echec,
    },
    tags=["ventes"],
)
def pipeline_ventes():
    @task
    def verifier_fichiers(**contexte):
        dossier = DOSSIER_ENTREES / jour_traite(contexte)
        fichiers = sorted(str(f) for f in dossier.glob("*.csv"))
        if not fichiers:
            raise FileNotFoundError(f"Aucun fichier de ventes dans {dossier}")
        with base() as cur:
            cur.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
            cur.execute("DELETE FROM ventes_brutes WHERE jour = %s", (jour_traite(contexte),))
        return fichiers

    @task
    def ingerer_magasin(fichier, **contexte):
        jour, nom = jour_traite(contexte), Path(fichier).name
        try:
            lignes = transform.lire_csv(fichier)
        except ValueError as erreur:
            raise AirflowFailException(str(erreur))  # inutile de réessayer
        with base() as cur:
            cur.execute("DELETE FROM ventes_brutes WHERE jour = %s AND fichier = %s", (jour, nom))
            execute_values(cur, "INSERT INTO ventes_brutes VALUES %s",
                           [(jour, nom, *(l[c] for c in transform.COLONNES)) for l in lignes],
                           page_size=1000)
        return len(lignes)

    @task
    def controle_qualite(**contexte):
        jour = jour_traite(contexte)
        with base() as cur:
            cur.execute(f"SELECT {', '.join(transform.COLONNES)} FROM ventes_brutes "
                        "WHERE jour = %s ORDER BY fichier, id_vente", (jour,))
            lignes = [dict(zip(transform.COLONNES, r)) for r in cur.fetchall()]
        valides, rejets = transform.nettoyer(lignes, pendulum.parse(jour).date())
        taux = transform.taux_rejet(len(valides), len(rejets))
        conforme = taux <= transform.SEUIL_REJET

        with base() as cur:
            cur.execute("DELETE FROM rejets WHERE jour = %s", (jour,))
            execute_values(cur, "INSERT INTO rejets VALUES %s",
                           [(jour, l["id_vente"], l["magasin"], l["produit"],
                             l["quantite"], l["prix_unitaire"], motif) for l, motif in rejets])
            if conforme:  # des données non conformes ne remplacent jamais les ventes
                cur.execute("DELETE FROM ventes WHERE date_vente = %s", (jour,))
                execute_values(cur, "INSERT INTO ventes VALUES %s",
                               [tuple(v[c] for c in transform.COLONNES) for v in valides],
                               page_size=1000)

        journaliser(contexte, "en_cours" if conforme else "echec", len(valides), len(rejets))
        log.info("Qualité : %d valides, %d rejets (%.2f %%)", len(valides), len(rejets), taux * 100)
        if not conforme:
            raise AirflowFailException(
                f"Taux de rejet {taux:.1%} supérieur au seuil {transform.SEUIL_REJET:.0%}")
        return {"traitees": len(valides), "rejetees": len(rejets)}

    def charger_agregat(cle, contexte):
        jour = jour_traite(contexte)
        with base() as cur:
            cur.execute(f"SELECT {cle}, quantite, prix_unitaire FROM ventes WHERE date_vente = %s",
                        (jour,))
            ventes = [{cle: k, "quantite": q, "prix_unitaire": p} for k, q, p in cur.fetchall()]
            cur.execute(f"DELETE FROM ca_{cle} WHERE jour = %s", (jour,))
            execute_values(cur, f"INSERT INTO ca_{cle} VALUES %s",
                           [(jour, *ligne) for ligne in transform.agreger(ventes, cle)])

    @task
    def agreger_par_magasin(**contexte):
        charger_agregat("magasin", contexte)

    @task
    def agreger_par_produit(**contexte):
        charger_agregat("produit", contexte)

    @task
    def journaliser_execution(bilan, **contexte):
        journaliser(contexte, "succes", bilan["traitees"], bilan["rejetees"])

    ingestions = ingerer_magasin.expand(fichier=verifier_fichiers())
    bilan = controle_qualite()
    ingestions >> bilan
    bilan >> [agreger_par_magasin(), agreger_par_produit()] >> journaliser_execution(bilan)


pipeline_ventes()
