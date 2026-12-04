-- Utilisateur en lecture seule pour l'API (mesure de sécurité).
-- À exécuter une fois par l'administrateur de la base, APRÈS la création des tables
-- (premier passage du DAG). Remplacer le mot de passe par celui du .env.
CREATE ROLE api_lecture LOGIN PASSWORD 'CHANGER_MOI';
GRANT CONNECT ON DATABASE ventes TO api_lecture;
GRANT USAGE ON SCHEMA public TO api_lecture;
GRANT SELECT ON executions, ca_magasin, ca_produit TO api_lecture;
