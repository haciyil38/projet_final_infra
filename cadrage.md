# Cadrage : plateforme de données des ventes d'un réseau de magasins

Module : Infrastructure Orchestration & Automation. Cas d'usage A. Équipe de 4.

## 1. Contexte et objectif

Chaque jour, 10 magasins fictifs déposent un fichier CSV de ventes (environ 5 000 lignes chacun, soit 50 000 lignes par jour). La plateforme les contrôle, les nettoie, calcule le chiffre d'affaires par magasin et par produit, le stocke dans PostgreSQL et l'expose par une API de consultation.

Les données sont produites par notre générateur, qui peut injecter des anomalies (doublons, valeurs manquantes, quantités ou prix hors plage). Elles ne contiennent aucune donnée personnelle : ni client, ni vendeur, ni moyen de paiement nominatif.

## 2. Architecture

```
Générateur ──> fichiers CSV ──> Airflow ──> PostgreSQL ──> API ──> consultation
                                                │           │
                                      postgres-exporter     │ /metrics
                                                └──> Prometheus ──> Grafana
```

| Service | Rôle | Géré par |
|---|---|---|
| Réseau et volume de la base des ventes | Communication et persistance | Terraform |
| postgres-ventes | Données traitées et journal des exécutions | Terraform |
| postgres-exporter | Métriques de la base | Terraform |
| airflow (webserver, scheduler) | Orchestration | Docker Compose |
| postgres-airflow | Métadonnées Airflow | Docker Compose |
| api | Consultation et métriques métier | Docker Compose |
| prometheus | Collecte et règles d'alerte | Docker Compose |
| grafana | Dashboard provisionné | Docker Compose |

**Répartition :** Terraform gère le socle de données (réseau, volume, base des ventes et son exporter), qui change rarement. Docker Compose gère les services applicatifs et rejoint le réseau Terraform déclaré comme externe. Aucune ressource n'est gérée par les deux outils. Un script unique enchaîne `terraform apply` puis `docker compose up`.

## 3. Flux de données (DAG)

1. `verifier_fichiers` : les fichiers du jour sont présents.
2. `ingerer_magasin` : une tâche par magasin, en parallèle.
3. `controle_qualite` : les lignes invalides sont isolées dans une table de rejets ; le DAG échoue si plus de 5 % des lignes sont rejetées ou si une colonne obligatoire manque.
4. `agreger_par_magasin` et `agreger_par_produit` : en parallèle.
5. `journaliser_execution` : lignes traitées, lignes rejetées, durée.

Planification quotidienne (plus fréquente pendant les démonstrations), 2 reprises, callback d'échec. Un rejeu ne crée pas de doublons en base.

## 4. Supervision

- **Cibles :** api, postgres-exporter, prometheus.
- **Métriques métier :** lignes traitées, lignes rejetées, durée du traitement, date du dernier succès, lues par l'API dans le journal des exécutions.
- **Alertes envisagées :** API indisponible, base indisponible, taux de rejet trop élevé, aucun succès depuis le délai prévu.

## 5. Sécurité et résilience

- Secrets dans `.env`, ports exposés limités, API avec un utilisateur de base en lecture seule, API exécutée sans `root`.
- Objectifs proposés : RPO de 24 h (un chargement par jour), RTO de 15 minutes. À vérifier par un test de restauration chronométré.

## 6. Extensions

- **E4 :** sauvegarde planifiée par un DAG, avec rotation et restauration testée.
- **E6 :** tests pytest des fonctions de transformation.

## 7. Risques anticipés

| Risque | Parade prévue |
|---|---|
| Mémoire insuffisante pour Airflow | Au moins 4 Go alloués à Docker, limites de ressources |
| Compose démarré avant les ressources Terraform | Script de démarrage unique avec attente du healthcheck |
| Incompatibilité entre postes | Versions d'images fixées |
| Doublons lors d'un rejeu | Chargement idempotent |
| Secret ou fichier d'état dans le zip | `.gitignore` et vérification du zip |
| Manque de temps | Pipeline minimal d'abord, extensions ensuite |

## 8. Répartition

| Membre | Responsabilités |
|---|---|
| Haci | Générateur, DAG, qualité, tests (E6) |
| Jeff | Docker Compose, Terraform, README |
| Rebecca | API et métriques, Prometheus, Grafana, alertes |
| Neil | Audit, sauvegarde (E4), résilience, optimisation |
