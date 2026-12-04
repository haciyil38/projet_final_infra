"""API de consultation des ventes + endpoint /metrics pour Prometheus."""
import time
from datetime import date

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest

from .db import connexion
from .metriques import DUREE, REQUETES, CollecteurVentes

app = FastAPI(title="API ventes", version="1.0.0")
REGISTRY.register(CollecteurVentes())


@app.middleware("http")
async def mesurer(request: Request, call_next):
    debut = time.perf_counter()
    code = 500
    try:
        reponse = await call_next(request)
        code = reponse.status_code
        return reponse
    finally:
        # Gabarit de route (/ventes/magasins) et non l'URL réelle, pour limiter
        # le nombre de séries Prometheus.
        route = request.scope.get("route")
        gabarit = route.path if route else "inconnue"
        if gabarit != "/metrics":
            REQUETES.labels(request.method, gabarit, str(code)).inc()
            DUREE.labels(request.method, gabarit).observe(time.perf_counter() - debut)


def lire(sql, params=()):
    try:
        with connexion() as cur:
            cur.execute(sql, params)
            colonnes = [c.name for c in cur.description]
            return [dict(zip(colonnes, ligne)) for ligne in cur.fetchall()]
    except Exception:
        raise HTTPException(503, "Base des ventes indisponible")


@app.get("/health")
def health():
    """Vivacité du processus (healthcheck Docker) : ne dépend pas de la base."""
    return {"statut": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)


@app.get("/ventes/magasins")
def ca_par_magasin(jour: date | None = None):
    """CA par magasin pour un jour (par défaut : le dernier jour chargé)."""
    return lire("""SELECT jour, magasin, quantite, chiffre_affaires FROM ca_magasin
                   WHERE jour = coalesce(%s, (SELECT max(jour) FROM ca_magasin))
                   ORDER BY chiffre_affaires DESC""", (jour,))


@app.get("/ventes/produits")
def ca_par_produit(jour: date | None = None, limite: int = Query(10, ge=1, le=100)):
    """Produits les plus vendus (en CA) pour un jour."""
    return lire("""SELECT jour, produit, quantite, chiffre_affaires FROM ca_produit
                   WHERE jour = coalesce(%s, (SELECT max(jour) FROM ca_produit))
                   ORDER BY chiffre_affaires DESC LIMIT %s""", (jour, limite))


@app.get("/executions")
def executions(limite: int = Query(10, ge=1, le=100)):
    """Dernières exécutions du DAG (journal écrit par Airflow)."""
    return lire("""SELECT run_id, jour, statut, lignes_traitees, lignes_rejetees,
                          duree_secondes, termine_le
                   FROM executions ORDER BY termine_le DESC LIMIT %s""", (limite,))
