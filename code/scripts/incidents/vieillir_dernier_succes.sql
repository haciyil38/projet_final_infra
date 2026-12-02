-- Incident simulé "DonneesPasFraiches" : on recule de 27 h la date des exécutions
-- réussies, comme si le DAG n'avait pas réussi depuis plus d'un jour.
-- À exécuter avec l'administrateur de la base (l'API n'a que la lecture).
UPDATE executions SET termine_le = termine_le - interval '27 hours'
WHERE statut = 'succes';
