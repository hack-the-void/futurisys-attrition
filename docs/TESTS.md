# Rapport de tests

Ce rapport décrit la stratégie de test, ce que couvre chaque fichier, la couverture mesurée
et les points faibles que les tests ont permis de trouver et de corriger.

## Stratégie

- **Tests unitaires** (`tests/unit/`) : chaque module est testé seul. Configuration,
  calcul des variables, chargement du modèle, schémas Pydantic, tables, droits, import du
  dataset, requêtes SQL, tableau de bord.
- **Tests fonctionnels** (`tests/fonctionnels/`) : l'API entière est appelée comme par un
  client, avec le vrai modèle et une vraie base. Chaque route est testée dans les cas
  normaux et dans les cas d'erreur.
- **Jeux de test réels** : trois employés du jeu de test du projet 4 servent de références.
  Le 478 est parti et signalé, le 734 est resté et non signalé, le 1839 est resté mais
  signalé, donc une fausse alerte. Leurs probabilités attendues sont dans
  `tests/donnees/exemples_reference.json`, et les mini-extraits CSV de `tests/donnees/sources/`
  testent l'import.
- **Deux bases** : SQLite par défaut en local, pour aller vite ; PostgreSQL 17 en CI et
  avec `TEST_DATABASE_URL`, pour tester aussi les rôles et les droits.
- **Reproductibilité** : chaque test part d'une base vide et d'un environnement sans
  variables. Le modèle est déterministe : les probabilités sont comparées à 10⁻⁹ près.

```bash
uv run --locked pytest                          # SQLite : les 10 tests de droits sont ignorés
uv run --locked pytest --cov-report=html        # puis ouvrir htmlcov/index.html
```

## Ce que couvre chaque fichier

| Fichier | Tests | Ce qui est vérifié |
| --- | ---: | --- |
| `fonctionnels/test_api.py` | 47 | Toutes les routes : réponses, codes 201, 401, 404, 422 et 503, enregistrement en base, rien d'écrit pour un appel refusé, choix d'un employé puis prédiction, filtres, démarrage refusé sans secrets, sans base ou sans tables |
| `unit/test_config.py` | 20 | Environnements `dev`, `test` et `prod`, secrets obligatoires et refus des valeurs d'exemple en production, secrets masqués dans les messages |
| `unit/test_db.py` | 18 | Enregistrement et relecture, seuil, unicité par version, contraintes de la base (probabilité, clés étrangères, suppression en cascade), script de création |
| `unit/test_schemas.py` | 16 | Valeurs hors domaine, champs manquants ou inconnus, durées incohérentes |
| `unit/test_requetes.py` | 12 | Chaque requête de `db/requetes.sql` s'exécute, et les résultats de `synthese` et `performances_test` sont justes |
| `unit/test_acces.py` | 11 | Le rôle de l'API lit et ajoute, mais ne peut ni modifier, ni supprimer, ni lire le départ réel, ni changer le schéma (PostgreSQL) |
| `unit/test_tableau_de_bord.py` | 8 | Formulaire des 25 champs et routes relayées par le tableau de bord |
| `unit/test_modele.py` | 7 | Artefact sans données RH, métadonnées, probabilités de référence, empreinte SHA-256 vérifiée |
| `unit/test_features.py` | 6 | Ordre des 44 variables, médianes figées, encodages, cas du premier emploi |
| `unit/test_dataset.py` | 4 | Rapprochement des trois extraits, import sans prédiction, nouvel import sans doublon |
| `unit/test_version.py` | 1 | Version du paquet identique à `pyproject.toml` |

## Couverture

Mesurée avec pytest-cov, branches comprises, sur PostgreSQL le 2 décembre 2026 :
150 tests et **99 %** de couverture. Le seuil minimal est 90 % : en dessous, pytest échoue.

| Module | Instructions | Non couvertes | Branches | Couverture |
| --- | ---: | ---: | ---: | ---: |
| `acces.py` | 20 | 0 | 4 | 100 % |
| `config.py` | 42 | 0 | 8 | 100 % |
| `create_db.py` | 51 | 2 | 16 | 96 % |
| `dataset.py` | 26 | 0 | 2 | 100 % |
| `db.py` | 138 | 0 | 12 | 99 % |
| `features.py` | 16 | 0 | 0 | 100 % |
| `main.py` | 77 | 0 | 8 | 100 % |
| `modele.py` | 29 | 0 | 4 | 100 % |
| `schemas.py` | 83 | 0 | 10 | 100 % |
| `securite.py` | 10 | 0 | 4 | 100 % |
| **Total** | **494** | **2** | **68** | **99 %** |

Les deux lignes non couvertes de `create_db.py` affichent la confirmation de `--roles`. La
création du rôle elle-même est testée dans `test_acces.py`, et `docker compose` l'exécute à
chaque démarrage.

Le rapport complet est produit à chaque exécution :
- dans le résumé du job **Tests** de GitHub Actions ;
- dans l'artefact `rapport-couverture` (HTML et XML) ;
- en pièce jointe de chaque GitHub Release (`rapport-couverture-vX.Y.Z.zip`).

## Points faibles trouvés et corrigés

| Point faible | Comment il a été trouvé | Correction |
| --- | --- | --- |
| Le ratio salaire / médiane du poste valait toujours 1 pour un seul employé | Contrôle de l'export : les 44 variables recalculées par l'API, employé par employé, comparées à celles du projet 4 | Médianes figées dans les métadonnées du modèle |
| Le filtre des colonnes `poste_` captait aussi `annees_dans_le_poste_actuel` | Test de l'encodage des variables | Filtre par expression régulière `^poste_` |
| SQLite ignorait les clés étrangères : suppression en cascade et contrôles absents en local | Nouveaux tests de suppression et d'intégrité, verts sur PostgreSQL mais rouges sur SQLite | Clés étrangères activées dans `creer_moteur` pour SQLite |
| Un modèle ré-exporté sous la même version aurait rendu l'historique ambigu | Test d'un fichier modifié sous une version connue | Démarrage refusé si l'empreinte diffère |
| L'API utilisait le compte propriétaire de la base | Revue des droits | Rôle `api_attrition` limité, testé requête par requête |
| Une valeur d'exemple de `.env.example` pouvait partir en production | Test de configuration en `prod` | Validation qui refuse les valeurs d'exemple et les clés trop courtes |

## Limites

- Les performances du modèle sont vérifiées sur les trois employés de référence et sur les
  métadonnées exportées. Le recalcul sur les 294 employés du test se fait en base, avec
  `performances_test`, car le dataset complet n'est pas dans le dépôt.
- Les tests de charge ne sont pas faits : le POC tourne en local pour un petit nombre
  d'utilisateurs.
