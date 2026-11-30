CREATE TABLE IF NOT EXISTS ventes_brutes (
    jour date NOT NULL,
    fichier text NOT NULL,
    id_vente text, date_vente text, magasin text,
    produit text, quantite text, prix_unitaire text
);
CREATE TABLE IF NOT EXISTS ventes (
    id_vente text PRIMARY KEY,
    date_vente date NOT NULL,
    magasin text NOT NULL,
    produit text NOT NULL,
    quantite integer NOT NULL,
    prix_unitaire numeric(10,2) NOT NULL
);
CREATE TABLE IF NOT EXISTS rejets (
    jour date NOT NULL,
    id_vente text, magasin text, produit text,
    quantite text, prix_unitaire text,
    motif text NOT NULL
);
CREATE TABLE IF NOT EXISTS ca_magasin (
    jour date, magasin text, quantite bigint, chiffre_affaires numeric(14,2),
    PRIMARY KEY (jour, magasin)
);
CREATE TABLE IF NOT EXISTS ca_produit (
    jour date, produit text, quantite bigint, chiffre_affaires numeric(14,2),
    PRIMARY KEY (jour, produit)
);
-- Journal lu par l'API pour les métriques métier
CREATE TABLE IF NOT EXISTS executions (
    run_id text PRIMARY KEY,
    jour date NOT NULL,
    statut text NOT NULL,           -- 'succes' ou 'echec'
    lignes_traitees integer NOT NULL DEFAULT 0,
    lignes_rejetees integer NOT NULL DEFAULT 0,
    duree_secondes numeric(10,2),
    termine_le timestamptz NOT NULL DEFAULT now()
);
