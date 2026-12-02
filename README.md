# Futurisys – Prédiction de l'attrition

[![CI](https://github.com/hack-the-void/futurisys-attrition/actions/workflows/ci.yml/badge.svg)](https://github.com/hack-the-void/futurisys-attrition/actions/workflows/ci.yml)

Ce dépôt reprend le modèle du projet 4 du parcours Data Scientist d'OpenClassrooms.
Une API FastAPI le sert pour estimer le risque de démission d'un employé, et chaque
prédiction est enregistrée dans PostgreSQL, avec le dataset complet du projet 4. Le projet
est un POC déployé en local avec Docker Compose, comme la mission l'autorise.

## Architecture

```mermaid
flowchart LR
    U["Utilisateur RH<br>Swagger ou client HTTP"] -->|"X-API-Key"| API

    subgraph compose["Docker Compose, en local"]
        API["API FastAPI<br>validation Pydantic"] --> M["Modèle<br>HistGradientBoosting 1.0.0"]
        API -->|"rôle api_attrition :<br>lecture et ajout"| DB[("PostgreSQL 17")]
        INIT["init-db<br>tables, rôle, droits"] -->|"compte propriétaire"| DB
    end

    IMP["importer_dataset.py<br>1 470 employés"] -->|"compte propriétaire"| DB
    GH["GitHub Actions<br>CI, CD, release"] -.->|"tests sur un PostgreSQL jetable"| API
```

1. L'utilisateur choisit un employé (`GET /employes`) ou saisit ses 25 champs RH.
2. L'API lit la fiche dans `employes`, la valide avec Pydantic et la passe au modèle.
3. L'entrée et la prédiction sont écrites dans PostgreSQL, dans une même transaction,
   avec la version du modèle. L'API renvoie ensuite le résultat.

| Choix | Raison |
| --- | --- |
| FastAPI et Pydantic | Validation des entrées et documentation Swagger générées depuis les mêmes schémas |
| PostgreSQL et SQLAlchemy | Base relationnelle demandée par la mission ; tables décrites une seule fois en Python et créées par un script |
| Docker Compose | Une commande installe la base, crée les tables et les droits, puis lance l'API |
| uv | Versions figées dans `uv.lock`, indispensables pour recharger le modèle joblib |
| GitHub Actions | Tests à chaque push, contrôles obligatoires avant fusion, release sur tag |

## Le modèle

L'entraînement utilise trois sources RH de TechNova Partners (SIRH, évaluations, sondage),
soit 1 470 employés au total. Le `HistGradientBoostingClassifier` reçoit 44 variables
construites à partir de 25 champs bruts.

Au seuil de 0,445, choisi pour maximiser le F2 sur les données d'entraînement, le modèle
détecte 33 des 47 départs du jeu de test (70 % de rappel). Sur les 97 alertes, 33
correspondent à un départ (34 % de précision). La PR-AUC vaut 0,50 pour un taux de départ
de 16 % sur les 294 employés du test. Une alerte sert à orienter un entretien.

Les données RH et l'artefact d'origine, qui contient les jeux d'entraînement et de test,
restent hors de Git. [scripts/exporter_modele.py](scripts/exporter_modele.py) en extrait le
modèle seul dans [src/attrition_api/artefacts/](src/attrition_api/artefacts/). Il vérifie
d'abord que l'API reconstruit à l'identique les 44 variables des 1 470 employés. Le fichier
`modele_attrition.json` décrit le seuil, les médianes de salaire figées, les résultats du
test, les versions des bibliothèques et l'empreinte des données.

La documentation technique du modèle est dans [docs/MODELE.md](docs/MODELE.md) : données,
variables, choix du seuil, performances, limites, maintenance et protocole de mise à jour.

## Installer et tester

```bash
git clone https://github.com/hack-the-void/futurisys-attrition.git
cd futurisys-attrition
uv sync --locked
uv run --locked pytest
```

Le projet utilise Python 3.12, la version avec laquelle le modèle a été sérialisé.
[uv](https://docs.astral.sh/uv/getting-started/installation/) installe Python si nécessaire.
Sans autre réglage, les tests utilisent une base SQLite temporaire. Pour les lancer sur
PostgreSQL, comme en CI, définir `TEST_DATABASE_URL` vers une base dédiée : les tests en
vident les tables.

La stratégie de test, la couverture par module et les points faibles corrigés sont dans
[docs/TESTS.md](docs/TESTS.md). pytest mesure la couverture avec pytest-cov, branches
comprises, et échoue sous 90 %. Le terminal liste les lignes non couvertes. Pour un rapport HTML, lancer
`uv run --locked pytest --cov-report=html`, puis ouvrir `htmlcov/index.html`. Sous SQLite,
les tests des droits PostgreSQL sont ignorés : la couverture complète s'obtient avec
`TEST_DATABASE_URL`, comme en CI.

Le rapport de chaque exécution de la CI est dans le résumé du job **Tests** et dans
l'artefact `rapport-couverture`. Chaque GitHub Release contient aussi le rapport HTML du
commit livré (`rapport-couverture-vX.Y.Z.zip`).

Sans uv, les dépendances de l'API sont aussi dans `requirements.txt`, exporté depuis
`uv.lock` : `pip install -r requirements.txt`, puis `pip install -e . --no-deps`.

## Configuration locale

Copier `.env.example` vers `.env` et remplacer les valeurs `a-remplacer`. Lancer ensuite
`uv run --locked python -m attrition_api.config` pour vérifier le fichier. Les variables
définies dans le terminal priment sur celles du fichier. `.env` est ignoré par Git.

| Variable | Valeur attendue |
| --- | --- |
| `APP_ENV` | Obligatoire. Utiliser `dev` en local, `test` en CI et `prod` pour la livraison. |
| `API_KEY` | Clé attendue dans l'en-tête `X-API-Key`. En `prod`, au moins 32 caractères. |
| `POSTGRES_PASSWORD` | Mot de passe du compte propriétaire, créé par `docker-compose.yml`. |
| `API_DB_PASSWORD` | Mot de passe du rôle `api_attrition`, limité à la lecture et à l'ajout. |
| `DATABASE_URL` | URL PostgreSQL de l'API, avec le rôle `api_attrition`. Obligatoire pour démarrer l'API. |
| `ADMIN_DATABASE_URL` | URL du compte propriétaire, pour créer les tables et importer le dataset. |

Le contrôle de production refuse les valeurs d'exemple. La commande affiche l'environnement
ou l'erreur de validation en masquant les valeurs saisies. Pour générer une clé, lancer
`python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## Déployer en local

Avec [Docker](https://docs.docker.com/get-docker/), une seule commande lance PostgreSQL 17
et l'API. Le service `init-db` crée les tables et le rôle de l'API avant qu'elle démarre.

```bash
docker compose up -d --build
```

Pour développer, on peut aussi lancer la base seule et l'API avec uv.

```bash
docker compose up -d db
uv run --locked python -m attrition_api.create_db --roles
uv run --locked uvicorn attrition_api.main:app --reload
```

Dans les deux cas, l'API écoute sur http://127.0.0.1:8000. Les ports ne sont ouverts que
sur cette machine. Utiliser `127.0.0.1` plutôt que `localhost` dans `DATABASE_URL` : sous
Windows, `localhost` passe d'abord par IPv6, et la connexion à Docker reste bloquée.
`docker compose down` arrête les conteneurs et garde les données. Ajouter `-v` pour les
effacer.

## Utiliser l'API

La documentation interactive est sur `/docs` (Swagger) et `/redoc`. Le schéma OpenAPI est
sur `/openapi.json`. Au démarrage, l'API vérifie la configuration, l'empreinte du modèle et
la présence des tables. Elle refuse de démarrer si l'une de ces vérifications échoue.

| Route | Authentification | Rôle |
| --- | --- | --- |
| `GET /health` | Non | État du service et version du modèle |
| `GET /employes` | Oui | Employés de la base, pour en choisir un (`?limite=20&decalage=0`) |
| `POST /employes/{id}/predictions` | Oui | Fait passer l'employé choisi par le modèle, enregistre et renvoie la prédiction |
| `POST /predictions` | Oui | Même calcul pour un employé saisi à la main (25 champs en JSON) |

L'utilisateur choisit un employé, puis demande sa prédiction. Le modèle la calcule à ce
moment-là : rien n'est calculé à l'avance.

```bash
curl -X POST http://127.0.0.1:8000/employes/478/predictions -H "X-API-Key: $API_KEY"
```

```json
{"id_prediction": 1, "id_employe": 478, "probabilite_depart": 0.963, "risque_depart": true,
 "seuil": 0.445, "version_modele": "1.0.0", "calculee_le": "2026-11-23T18:28:01Z"}
```

`POST /predictions` reçoit à la place les 25 champs RH en JSON, pour un employé absent de
la base. L'exemple complet est prérempli dans Swagger.

Un employé inconnu renvoie 404. Une entrée invalide renvoie une erreur 422 qui détaille les champs en cause : champ
manquant ou inconnu, valeur hors domaine, modalité absente de l'entraînement, ou durées
incohérentes (par exemple plus d'ancienneté que d'expérience). Elle n'est pas enregistrée.

## Base de données

Quatre tables : `employes` (le dataset complet), `modeles`, `entrees` (les 25 champs envoyés
au modèle) et `predictions`. Le schéma, les droits d'accès, l'import et les requêtes sont
décrits dans
[docs/BASE_DE_DONNEES.md](docs/BASE_DE_DONNEES.md).

```bash
uv run python scripts/importer_dataset.py --source ../technova-attrition  # 1 470 employés
```

**Stockage.** Le dataset est importé une fois, sans prédiction. Ensuite, chaque appel au
modèle ajoute une entrée (les 25 champs validés) et sa prédiction, dans une même
transaction, avec la version du modèle. Rien n'est modifié ni supprimé par l'API : la
table `predictions` est l'historique complet des échanges entre l'API et la base.

**Besoins analytiques.** Les RH veulent savoir combien d'alertes le modèle lève, sur quels
postes et départements, et si ces alertes correspondent à de vrais départs. L'équipe data
veut suivre le modèle dans le temps pour savoir quand le réentraîner. Les quatre requêtes
de [db/requetes.sql](db/requetes.sql) répondent à ces questions et peuvent alimenter un
tableau de bord (Metabase, Power BI) branché en lecture sur la base.

```bash
docker compose exec -T db psql -U attrition -d attrition < db/requetes.sql
```

## Authentification et sécurité

- **Clé d'API :** les routes du modèle exigent l'en-tête `X-API-Key`, comparé à `API_KEY`
  en temps constant. Une clé absente ou fausse renvoie 401. Si aucune clé n'est configurée,
  l'API renvoie 503 au lieu de laisser passer les appels. Dans Swagger, la clé se saisit
  avec le bouton **Authorize**.
- **Mots de passe :** aucun mot de passe d'utilisateur n'est stocké par l'API. Les deux
  comptes PostgreSQL ont chacun leur mot de passe, que PostgreSQL 17 conserve haché en
  SCRAM-SHA-256 : la base ne garde jamais le mot de passe en clair. La clé d'API reste
  dans l'environnement, jamais en base ni dans les logs.
- **Secrets :** ils sont lus depuis l'environnement ou depuis `.env`, qui n'est pas
  versionné ni copié dans l'image Docker (`.dockerignore`). En production, ils viennent des
  secrets GitHub et sont contrôlés avant la livraison. Gitleaks les recherche à chaque push.
- **Modèle :** joblib exécute du code au chargement. L'API ne charge le fichier que si son
  empreinte SHA-256 correspond à celle des métadonnées. Cela protège contre un fichier
  corrompu ou remplacé seul, mais pas contre une modification du dépôt lui-même.
- **Base :** l'API se connecte avec un rôle qui ne peut que lire et ajouter des
  prédictions, sans modification ni suppression. Dans le dataset, il ne lit que les champs
  du modèle, pas le départ réel. Les requêtes passent
  par SQLAlchemy, avec des paramètres liés, ce qui écarte les injections SQL. Le conteneur
  de l'API tourne sans privilèges root.
- **Données :** l'artefact versionné ne contient aucune donnée RH, et le dataset reste hors
  de Git. Seuls trois employés du jeu de test (478, 734 et 1839) sont versionnés : ils
  servent d'exemple dans Swagger et de références dans les tests.

## Travailler sur le dépôt

| Dossier | Contenu |
| --- | --- |
| [src/attrition_api/](src/attrition_api/) | `config.py` (configuration), `features.py` (calcul des variables), `modele.py` (chargement et prédiction), `schemas.py` (validation), `securite.py` (clé d'API), `db.py` (tables), `create_db.py` (création de la base), `acces.py` (rôle de l'API), `dataset.py` (import du dataset), `main.py` (routes) |
| [tests/](tests/) | Tests unitaires dans `unit/`, tests de l'API dans `fonctionnels/` |
| [scripts/](scripts/) | Export du modèle et import du dataset |
| [db/](db/) | Requêtes d'analyse |
| [docs/](docs/) | Modèle, base de données et rapport de tests |

Chaque changement passe par une branche courte (`feature/`, `fix/`, `docs/`, `test/`,
`ci/`, `chore/`) et une pull request vers `main`, avec des messages `type: description`.
Avant d'ouvrir la PR, lancer `uv run --locked ruff check .`,
`uv run --locked ruff format --check .` et `uv run --locked pytest`. Après un changement de
dépendances, exporter de nouveau `requirements.txt` :
`uv export --locked --no-dev --no-hashes --no-emit-project -o requirements.txt`.

### Intégration continue

[ci.yml](.github/workflows/ci.yml) tourne à chaque push et sur les pull requests vers
`main`. Ses quatre jobs sont obligatoires pour fusionner, et durent moins d'une minute :

- **Lint** : Ruff, et `requirements.txt` identique à `uv.lock` ;
- **Tests** : pytest sur un PostgreSQL 17 jetable, avec au moins 90 % de couverture ;
- **Image Docker** : construction de l'image de l'API ;
- **Secrets** : Gitleaks sur les commits envoyés.

| Environnement | Configuration |
| --- | --- |
| Développement | `APP_ENV=dev` dans `.env`, à partir de `.env.example`. |
| Test | Environnement GitHub `test` : variable `APP_ENV=test`. |
| Production | Environnement GitHub `production`, réservé aux tags `v*` : variable `APP_ENV=prod`, secrets `API_KEY` et `DATABASE_URL`. |

### Publier une version

[cd.yml](.github/workflows/cd.yml) se déclenche sur un tag `vX.Y.Z`. Il vérifie que le tag
pointe sur `main` et correspond à la version de `pyproject.toml`, relance les tests sur
PostgreSQL et construit le paquet. Le job de livraison, dans l'environnement `production`,
contrôle les secrets puis publie une GitHub Release avec le paquet et le rapport de
couverture HTML. L'API se déploie ensuite en local avec Docker Compose.

```bash
git switch -c chore/version-X.Y.Z
uv version X.Y.Z                      # pyproject.toml et uv.lock
git commit -am "chore: passe en version X.Y.Z"
git push -u origin chore/version-X.Y.Z && gh pr create --fill
# après la fusion
git switch main && git pull --ff-only
git tag -a vX.Y.Z -m "Version X.Y.Z" && git push origin vX.Y.Z
```

Projet réalisé par Benjamin Thery dans le cadre du parcours Data Scientist d'OpenClassrooms.
