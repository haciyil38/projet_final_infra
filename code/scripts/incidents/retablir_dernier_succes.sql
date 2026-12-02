-- Annule vieillir_dernier_succes.sql : remet les dates des exécutions réussies.
UPDATE executions SET termine_le = termine_le + interval '27 hours'
WHERE statut = 'succes';
