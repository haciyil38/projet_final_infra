"""Connexion à la base des ventes avec l'utilisateur en lecture seule de l'API."""
import os
from contextlib import contextmanager

import psycopg2


@contextmanager
def connexion():
    cnx = psycopg2.connect(
        host=os.environ["VENTES_DB_HOST"],
        port=os.getenv("VENTES_DB_PORT", "5432"),
        dbname=os.environ["VENTES_DB_NAME"],
        user=os.environ["API_DB_USER"],
        password=os.environ["API_DB_PASSWORD"],
        connect_timeout=3,  # un scrape ne doit pas rester bloqué si la base ne répond pas
    )
    try:
        cnx.set_session(readonly=True, autocommit=True)
        with cnx.cursor() as cur:
            yield cur
    finally:
        cnx.close()
