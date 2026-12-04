"""Métriques Prometheus de l'API.

- Techniques : requêtes HTTP (nombre, durée), mesurées par un middleware dans main.py.
- Métier : lues dans la table `executions` (alimentée par le DAG) à chaque scrape
  de Prometheus. Rien n'est stocké dans l'API : la base reste la seule source de vérité.
"""
import logging

from prometheus_client import Counter, Histogram
from prometheus_client.core import GaugeMetricFamily

from .db import connexion

log = logging.getLogger(__name__)

# --- Métriques techniques -------------------------------------------------
REQUETES = Counter(
    "api_requetes_total", "Requêtes HTTP reçues par l'API",
    ["methode", "route", "code"],
)
DUREE = Histogram(
    "api_requete_duree_secondes", "Durée de traitement d'une requête HTTP",
    ["methode", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)


# --- Métriques métier -----------------------------------------------------
class CollecteurVentes:
    """Interroge la table `executions` au moment où Prometheus scrape /metrics."""

    def collect(self):
        base_ok = GaugeMetricFamily(
            "ventes_base_accessible", "1 si l'API arrive à lire la base des ventes")
        try:
            with connexion() as cur:
                cur.execute("""
                    SELECT statut, lignes_traitees, lignes_rejetees, duree_secondes,
                           extract(epoch FROM termine_le)
                    FROM executions ORDER BY termine_le DESC LIMIT 1""")
                derniere = cur.fetchone()
                cur.execute("""SELECT extract(epoch FROM max(termine_le))
                               FROM executions WHERE statut = 'succes'""")
                dernier_succes = cur.fetchone()[0]
                cur.execute("SELECT statut, count(*) FROM executions GROUP BY statut")
                par_statut = cur.fetchall()
        except Exception as erreur:  # base arrêtée, droits manquants, table absente...
            log.warning("Lecture des métriques métier impossible : %s", erreur)
            base_ok.add_metric([], 0)
            yield base_ok
            return

        base_ok.add_metric([], 1)
        yield base_ok

        executions = GaugeMetricFamily(
            "ventes_executions", "Nombre d'exécutions du DAG par statut", labels=["statut"])
        for statut, nombre in par_statut:
            executions.add_metric([statut], nombre)
        yield executions

        if dernier_succes is not None:
            yield GaugeMetricFamily(
                "ventes_dernier_succes_timestamp_secondes",
                "Date (epoch) de la dernière exécution réussie du DAG",
                value=float(dernier_succes))

        if derniere is None:  # aucune exécution encore journalisée
            return
        statut, traitees, rejetees, duree, termine = derniere
        total = traitees + rejetees
        valeurs = {
            "ventes_derniere_execution_lignes_traitees": ("Lignes valides chargées", traitees),
            "ventes_derniere_execution_lignes_rejetees": ("Lignes rejetées", rejetees),
            "ventes_derniere_execution_taux_rejet": (
                "Part des lignes rejetées (0 à 1)", rejetees / total if total else 0),
            "ventes_derniere_execution_duree_secondes": ("Durée du DAG", float(duree or 0)),
            "ventes_derniere_execution_echec": ("1 si la dernière exécution a échoué",
                                                1 if statut == "echec" else 0),
            "ventes_derniere_execution_timestamp_secondes": ("Fin de la dernière exécution",
                                                             float(termine)),
        }
        for nom, (aide, valeur) in valeurs.items():
            yield GaugeMetricFamily(nom, aide, value=valeur)
