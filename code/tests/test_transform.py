import random
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "airflow" / "dags"), str(RACINE / "data")]

from generate import generer_lignes  # noqa: E402
from ventes import transform  # noqa: E402

JOUR = date(2026, 11, 30)


def vente(**modifs):
    base = {"id_vente": "1", "date_vente": "2026-11-30", "magasin": "M01",
            "produit": "P001", "quantite": "2", "prix_unitaire": "3.50"}
    return {**base, **modifs}


def test_ligne_valide():
    assert transform.motif_rejet(vente(), JOUR) is None


@pytest.mark.parametrize("modifs, motif", [
    ({"produit": ""}, "valeur_manquante"),
    ({"quantite": "abc"}, "format_invalide"),
    ({"date_vente": "2026-11-29"}, "date_incorrecte"),
    ({"quantite": "0"}, "quantite_hors_plage"),
    ({"quantite": "5000"}, "quantite_hors_plage"),
    ({"prix_unitaire": "-1.00"}, "prix_hors_plage"),
    ({"prix_unitaire": "NaN"}, "prix_hors_plage"),
])
def test_motifs_de_rejet(modifs, motif):
    assert transform.motif_rejet(vente(**modifs), JOUR) == motif


def test_doublon_rejete_une_seule_fois():
    valides, rejets = transform.nettoyer([vente(), vente()], JOUR)
    assert len(valides) == 1
    assert [m for _, m in rejets] == ["doublon"]


def test_taux_rejet():
    assert transform.taux_rejet(95, 5) == 0.05
    assert transform.taux_rejet(0, 0) == 1.0  # aucune donnée = non conforme


def test_agregation():
    valides, _ = transform.nettoyer(
        [vente(), vente(id_vente="2", quantite="1"), vente(id_vente="3", magasin="M02")], JOUR)
    assert transform.agreger(valides, "magasin") == [
        ("M01", 3, Decimal("10.50")), ("M02", 2, Decimal("7.00"))]


def test_colonne_manquante(tmp_path):
    fichier = tmp_path / "M01.csv"
    fichier.write_text("id_vente,magasin\n1,M01\n", encoding="utf-8")
    with pytest.raises(ValueError, match="colonnes manquantes"):
        transform.lire_csv(fichier)


@pytest.mark.parametrize("taux_anomalies, conforme", [(0.02, True), (0.20, False)])
def test_generateur_et_seuil(taux_anomalies, conforme):
    lignes = generer_lignes(JOUR, "M01", 5000, taux_anomalies, random.Random(1))
    lignes = [{k: str(v) for k, v in l.items()} for l in lignes]
    valides, rejets = transform.nettoyer(lignes, JOUR)
    assert (transform.taux_rejet(len(valides), len(rejets)) <= transform.SEUIL_REJET) is conforme
