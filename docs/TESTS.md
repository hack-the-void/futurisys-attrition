# Rapport de tests

## Stratégie

- Tests unitaires (`tests/unit/`) : chaque module est testé seul. Configuration,
  calcul des variables, chargement du modèle, schémas Pydantic, tables, droits, import du
  dataset, requêtes SQL.
- Tests fonctionnels (`tests/fonctionnels/`) : l'API entière est appelée comme par un
  client, avec le vrai modèle et une vraie base.
- Jeux de test réels : trois employés du jeu de test du projet 4 servent de références.
  Le 478 est parti et signalé, le 734 est resté et non signalé, le 1839 est resté mais
  signalé, donc une fausse alerte. Leurs probabilités attendues sont dans
  `tests/donnees/exemples_reference.json`, et les mini-extraits CSV de `tests/donnees/sources/`
  testent l'import.
- Deux bases : SQLite par défaut en local, pour aller vite ; PostgreSQL 17 en CI et
  avec `TEST_DATABASE_URL`, pour tester aussi les rôles et les droits.
- Reproductibilité : chaque test part d'une base vide et d'un environnement sans
  variables. Le modèle est déterministe : les probabilités sont comparées à 10⁻⁹ près.

```bash
uv run --locked pytest                          # SQLite : les 6 tests de droits sont ignorés
uv run --locked pytest --cov-report=html        # puis ouvrir htmlcov/index.html
```

## Ce que couvre chaque fichier

| Fichier | Tests | Ce qui est vérifié |
| --- | ---: | --- |
| `fonctionnels/test_api.py` | 11 | Chaque route, les codes 201, 401, 404 et 422, l'enregistrement en base, le démarrage refusé sans tables |
| `unit/test_config.py` | 7 | Secrets obligatoires en production, valeurs d'exemple refusées, secrets absents des messages |
| `unit/test_db.py` | 6 | Enregistrement et relecture, contraintes de la base, création des tables |
| `unit/test_schemas.py` | 6 | Valeurs hors domaine, champ inconnu, durées incohérentes |
| `unit/test_acces.py` | 6 | Le rôle de l'API lit et ajoute, mais ne peut ni modifier, ni supprimer, ni lire le départ réel (PostgreSQL) |
| `unit/test_requetes.py` | 5 | Chaque requête de `db/requetes.sql` s'exécute, et `performances_test` donne le bon résultat |
| `unit/test_features.py` | 4 | Ordre des 44 variables, médianes figées, encodages, cas du premier emploi |
| `unit/test_dataset.py` | 3 | Rapprochement des trois extraits, import, nouvel import sans doublon |
| `unit/test_modele.py` | 2 | Probabilités de référence, empreinte SHA-256 vérifiée |

## Couverture

Mesurée avec pytest-cov, branches comprises, sur PostgreSQL le 10 décembre 2026 :
50 tests et 95 % de couverture. Le seuil minimal est 90 % : en dessous, pytest échoue.

| Module | Instructions | Non couvertes | Branches | Couverture |
| --- | ---: | ---: | ---: | ---: |
| `acces.py` | 20 | 1 | 4 | 92 % |
| `config.py` | 42 | 0 | 8 | 100 % |
| `create_db.py` | 31 | 6 | 8 | 77 % |
| `dataset.py` | 26 | 0 | 2 | 100 % |
| `db.py` | 106 | 1 | 6 | 98 % |
| `features.py` | 16 | 0 | 0 | 100 % |
| `main.py` | 56 | 1 | 6 | 97 % |
| `modele.py` | 29 | 2 | 4 | 91 % |
| `schemas.py` | 70 | 2 | 10 | 95 % |
| `securite.py` | 10 | 1 | 4 | 86 % |
| Total | 408 | 14 | 52 | 95 % |

Les lignes non couvertes sont surtout des messages d'erreur. `create_db.py` est le moins couvert :
`docker compose` l'exécute à chaque démarrage, avec la création du rôle.

Le rapport complet est produit à chaque exécution :
- dans le résumé du job Tests de GitHub Actions ;
- dans l'artefact `rapport-couverture` (HTML et XML) ;
- en pièce jointe de chaque GitHub Release (`rapport-couverture-vX.Y.Z.zip`).

## Points faibles trouvés et corrigés

| Point faible | Comment il a été trouvé | Correction |
| --- | --- | --- |
| Le ratio salaire / médiane du poste valait toujours 1 pour un seul employé | Contrôle de l'export : les 44 variables recalculées par l'API, employé par employé, comparées à celles du projet 4 | Médianes figées dans les métadonnées du modèle |
| Le filtre des colonnes `poste_` captait aussi `annees_dans_le_poste_actuel` | Test de l'encodage des variables | Filtre par expression régulière `^poste_` |
| SQLite ignorait les clés étrangères : suppression en cascade et contrôles absents en local | Tests d'intégrité, verts sur PostgreSQL mais rouges sur SQLite | Clés étrangères activées dans `creer_moteur` pour SQLite |
| Un modèle ré-exporté sous la même version aurait rendu l'historique ambigu | Test d'un fichier modifié sous une version connue | Démarrage refusé si l'empreinte diffère |
| L'API utilisait le compte propriétaire de la base | Revue des droits | Rôle `api_attrition` limité, testé requête par requête |
| Une valeur d'exemple de `.env.example` pouvait partir en production | Test de configuration en `prod` | Validation qui refuse les valeurs d'exemple et les clés trop courtes |

## Limites

- Les performances du modèle sont vérifiées sur les trois employés de référence et sur les
  métadonnées exportées. Le recalcul sur les 294 employés du test se fait en base, avec
  `performances_test`, car le dataset complet n'est pas dans le dépôt.
- Les tests de charge ne sont pas faits : le POC tourne en local pour un petit nombre
  d'utilisateurs.
