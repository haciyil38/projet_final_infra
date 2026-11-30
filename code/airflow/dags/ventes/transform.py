"""Fonctions de transformation pures (sans Airflow ni base), testées avec pytest."""
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation

COLONNES = ["id_vente", "date_vente", "magasin", "produit", "quantite", "prix_unitaire"]
QUANTITE_MAX = 100
PRIX_MAX = Decimal("1000")
SEUIL_REJET = 0.05


def lire_csv(chemin):
    """Lit un fichier de ventes ; échoue si une colonne obligatoire manque."""
    with open(chemin, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        manquantes = set(COLONNES) - set(lecteur.fieldnames or [])
        if manquantes:
            raise ValueError(f"{chemin} : colonnes manquantes {sorted(manquantes)}")
        return [{c: (ligne[c] or "").strip() for c in COLONNES} for ligne in lecteur]


def motif_rejet(ligne, jour):
    """Renvoie la raison du rejet, ou None si la ligne est valide."""
    if any(not ligne.get(c) for c in COLONNES):
        return "valeur_manquante"
    try:
        date_vente = date.fromisoformat(ligne["date_vente"])
        quantite = int(ligne["quantite"])
        prix = Decimal(ligne["prix_unitaire"])
    except (ValueError, InvalidOperation):
        return "format_invalide"
    if date_vente != jour:
        return "date_incorrecte"
    if not 1 <= quantite <= QUANTITE_MAX:
        return "quantite_hors_plage"
    if not prix.is_finite() or not 0 < prix <= PRIX_MAX:
        return "prix_hors_plage"
    return None


def nettoyer(lignes, jour):
    """Sépare les ventes valides (typées) des rejets (ligne, motif)."""
    valides, rejets, vus = [], [], set()
    for ligne in lignes:
        motif = motif_rejet(ligne, jour)
        if motif is None and ligne["id_vente"] in vus:
            motif = "doublon"
        if motif:
            rejets.append((ligne, motif))
            continue
        vus.add(ligne["id_vente"])
        valides.append({**ligne,
                        "quantite": int(ligne["quantite"]),
                        "prix_unitaire": Decimal(ligne["prix_unitaire"])})
    return valides, rejets


def taux_rejet(nb_valides, nb_rejets):
    total = nb_valides + nb_rejets
    return nb_rejets / total if total else 1.0


def agreger(ventes, cle):
    """Chiffre d'affaires et quantités par valeur de `cle` (magasin ou produit)."""
    totaux = defaultdict(lambda: [0, Decimal("0")])
    for v in ventes:
        totaux[v[cle]][0] += v["quantite"]
        totaux[v[cle]][1] += v["quantite"] * v["prix_unitaire"]
    return [(valeur, q, ca) for valeur, (q, ca) in sorted(totaux.items())]
