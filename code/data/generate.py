"""Générateur de ventes fictives : un fichier CSV par magasin et par jour.

Exemple : python data/generate.py --jours 7
Aucune donnée personnelle n'est produite.
"""
import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

COLONNES = ["id_vente", "date_vente", "magasin", "produit", "quantite", "prix_unitaire"]
PRODUITS = {f"P{i:03d}": round(1.5 + i * 1.7, 2) for i in range(1, 51)}
ANOMALIES = ["doublon", "manquant", "quantite", "prix"]


def generer_lignes(jour, magasin, nb_lignes, taux_anomalies, alea):
    lignes = []
    for n in range(nb_lignes):
        produit = alea.choice(list(PRODUITS))
        ligne = {
            "id_vente": f"{jour:%Y%m%d}-{magasin}-{n:06d}",
            "date_vente": jour.isoformat(),
            "magasin": magasin,
            "produit": produit,
            "quantite": alea.randint(1, 10),
            "prix_unitaire": f"{PRODUITS[produit]:.2f}",
        }
        if alea.random() < taux_anomalies:
            anomalie = alea.choice(ANOMALIES)
            if anomalie == "doublon" and lignes:
                ligne = dict(alea.choice(lignes))
            elif anomalie == "manquant":
                ligne[alea.choice(["produit", "quantite", "prix_unitaire"])] = ""
            elif anomalie == "quantite":
                ligne["quantite"] = alea.choice([-3, 0, 5000])
            else:
                ligne["prix_unitaire"] = "-1.00"
        lignes.append(ligne)
    return lignes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--jours", type=int, default=1, help="nombre de jours à partir de --date")
    parser.add_argument("--magasins", type=int, default=10)
    parser.add_argument("--lignes", type=int, default=5000, help="lignes par magasin")
    parser.add_argument("--anomalies", type=float, default=0.02, help="0.20 provoque un échec qualité")
    parser.add_argument("--graine", type=int, default=42)
    parser.add_argument("--sortie", type=Path, default=Path(__file__).parent / "entrees")
    args = parser.parse_args()

    for decalage in range(args.jours):
        jour = args.date + timedelta(days=decalage)
        dossier = args.sortie / jour.isoformat()
        dossier.mkdir(parents=True, exist_ok=True)
        for i in range(1, args.magasins + 1):
            magasin = f"M{i:02d}"
            alea = random.Random(f"{args.graine}-{jour}-{magasin}")
            with open(dossier / f"{magasin}.csv", "w", newline="", encoding="utf-8") as f:
                ecrivain = csv.DictWriter(f, fieldnames=COLONNES)
                ecrivain.writeheader()
                ecrivain.writerows(generer_lignes(jour, magasin, args.lignes, args.anomalies, alea))
        print(f"{args.magasins} fichiers écrits dans {dossier}")


if __name__ == "__main__":
    main()
