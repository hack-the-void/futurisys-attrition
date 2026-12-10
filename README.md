# Futurisys – Prédiction de l'attrition

[![CI](https://github.com/hack-the-void/futurisys-attrition/actions/workflows/ci.yml/badge.svg)](https://github.com/hack-the-void/futurisys-attrition/actions/workflows/ci.yml)

API FastAPI qui estime le risque de démission d'un employé, avec le modèle de mon projet 4
(OpenClassrooms, parcours Data Scientist). Chaque prédiction est enregistrée dans PostgreSQL.
Le tout se lance en local avec Docker Compose.

```mermaid
flowchart LR
    U["Utilisateur RH"] -->|"X-API-Key"| API["API FastAPI"]
    API --> M["Modèle"]
    API -->|"lecture et ajout"| DB[("PostgreSQL 17")]
    INIT["create_db"] -->|"tables et droits"| DB
    IMP["importer_dataset"] -->|"employés"| DB
```

## Démarrer

Il faut [Docker](https://docs.docker.com/get-docker/) et
[uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/hack-the-void/futurisys-attrition.git
cd futurisys-attrition
cp .env.example .env                # puis remplacer les valeurs a-remplacer
docker compose up -d --build        # base, tables, rôle de l'API, API
uv sync --locked
uv run python scripts/importer_dataset.py --exemples
uv run python scripts/envoyer_exemples.py
```

Swagger est sur http://127.0.0.1:8000/docs. Le dataset complet n'est pas dans le dépôt, qui est
public : `--exemples` importe les trois employés versionnés. Avec le dossier du projet 4,
`--source CHEMIN_DU_PROJET_4` importe les 1 470.

`docker compose down` arrête tout et garde les données, `-v` les efface. Pour développer, on
peut lancer la base seule et l'API avec rechargement automatique :

```bash
docker compose up -d db
uv run python -m attrition_api.create_db --roles
uv run uvicorn attrition_api.main:app --reload
```

Sans uv : `pip install -r requirements.txt`, puis `pip install -e . --no-deps`, avec Python 3.12.

### Variables de `.env`

| Variable | Rôle |
| --- | --- |
| `APP_ENV` | `dev`, `test` ou `prod`. Obligatoire. |
| `API_KEY` | Clé attendue dans `X-API-Key`. Au moins 32 caractères en `prod`. |
| `POSTGRES_PASSWORD` | Mot de passe du compte propriétaire de la base. |
| `API_DB_PASSWORD` | Mot de passe du rôle `api_attrition`. |
| `DATABASE_URL` | Connexion de l'API, avec le rôle `api_attrition`. |
| `ADMIN_DATABASE_URL` | Connexion du propriétaire, pour créer les tables et importer. |

`uv run python -m attrition_api.config` vérifie le fichier. Garder `127.0.0.1` dans les URL :
sous Windows, `localhost` passe par IPv6 et la connexion à Docker se bloque.

## Utiliser l'API

| Route | Clé | Rôle |
| --- | --- | --- |
| `GET /health` | non | État du service et version du modèle |
| `GET /employes` | oui | Employés de la base (`?limite=20&decalage=0`) |
| `POST /employes/{id}/predictions` | oui | Prédiction d'un employé de la base |
| `POST /predictions` | oui | Prédiction d'un employé saisi à la main (25 champs) |

```bash
curl -X POST http://127.0.0.1:8000/employes/478/predictions -H "X-API-Key: $API_KEY"
```

```json
{"id_prediction": 1, "id_employe": 478, "probabilite_depart": 0.963, "risque_depart": true,
 "seuil": 0.445, "version_modele": "1.0.0", "calculee_le": "2026-11-23T18:28:01Z"}
```

Une entrée invalide renvoie 422 avec les champs en cause, un employé inconnu 404, une mauvaise
clé 401. Dans ces trois cas, rien n'est enregistré.

## Le modèle

Un `HistGradientBoostingClassifier` sur 44 variables calculées à partir de 25 champs RH. Au seuil
de 0,445, il repère 33 des 47 départs du jeu de test, avec 64 fausses alertes. Une alerte sert à
proposer un entretien, pas à décider à la place des RH.

Données, choix du seuil, limites et protocole de mise à jour : [docs/MODELE.md](docs/MODELE.md).

## Les données

Le dataset est importé une fois. Ensuite, chaque appel ajoute une ligne dans `entrees` (les 25
champs) et une dans `predictions`, avec la version du modèle. L'API ne modifie et ne supprime
rien. Schéma et droits : [docs/BASE_DE_DONNEES.md](docs/BASE_DE_DONNEES.md).

[db/exemples/predictions.csv](db/exemples/predictions.csv) montre trois entrées et leur
prédiction. Côté analyse, les RH veulent savoir quels postes concentrent les alertes, et l'équipe
data si le modèle reste fiable. Les quatre requêtes de [db/requetes.sql](db/requetes.sql) y
répondent et peuvent alimenter un tableau de bord :

```bash
docker compose exec -T db psql -U attrition -d attrition < db/requetes.sql
```

## Sécurité

- La clé d'API est comparée en temps constant. Sans clé configurée, l'API répond 503.
- L'API utilise un rôle PostgreSQL limité à `SELECT` et `INSERT`, qui ne voit pas le départ réel.
- PostgreSQL garde les mots de passe hachés en SCRAM-SHA-256.
- `.env` n'est ni versionné ni copié dans l'image. Les secrets de production sont dans GitHub,
  et Gitleaks vérifie chaque push.
- joblib exécute du code au chargement : l'API vérifie d'abord l'empreinte SHA-256 du modèle.
- Les ports ne sont ouverts que sur `127.0.0.1`, et le conteneur ne tourne pas en root.

## Tests et CI/CD

```bash
uv run pytest                           # sur SQLite, sans les tests de droits
uv run pytest --cov-report=html         # rapport dans htmlcov/index.html
```

Avec `TEST_DATABASE_URL`, les tests tournent sur PostgreSQL, comme en CI. Ils vident les tables :
utiliser une base dédiée. Détail et couverture : [docs/TESTS.md](docs/TESTS.md).

[ci.yml](.github/workflows/ci.yml) lance à chaque push Ruff, les tests sur PostgreSQL (90 % de
couverture minimum), la construction de l'image et Gitleaks. Les quatre jobs doivent passer pour
fusionner.

| Environnement | Configuration |
| --- | --- |
| dev | `.env` en local |
| test | Environnement GitHub `test`, utilisé par la CI |
| prod | Environnement GitHub `production`, réservé aux tags `v*`, avec ses secrets |

### Publier une version

Un tag `vX.Y.Z` sur `main` déclenche [cd.yml](.github/workflows/cd.yml) : tests, contrôle des
secrets, puis GitHub Release avec le paquet et le rapport de couverture.

```bash
git switch -c chore/version-X.Y.Z
uv version X.Y.Z
git commit -am "chore: passe en version X.Y.Z"
git push -u origin chore/version-X.Y.Z && gh pr create --fill
# après la fusion
git switch main && git pull --ff-only
git tag -a vX.Y.Z -m "Version X.Y.Z" && git push origin vX.Y.Z
```

## Contribuer

Une branche par sujet (`feature/`, `docs/`, `test/`, `ci/`, `chore/`), une pull request vers
`main`, des messages `type: description`. Après un changement de dépendances :
`uv export --locked --no-dev --no-hashes --no-emit-project -o requirements.txt`.

## Choix techniques

| Choix | Raison |
| --- | --- |
| FastAPI et Pydantic | Les mêmes schémas servent à valider les entrées et à générer Swagger |
| SQLAlchemy | Tables décrites une fois en Python, requêtes paramétrées |
| Docker Compose | Une commande pour la base, les droits et l'API |
| uv | Versions figées : un modèle joblib se recharge avec la version qui l'a créé |
| Déploiement local | Accepté par la mission depuis que Hugging Face Spaces est payant |

Benjamin Thery, projet 5 du parcours Data Scientist d'OpenClassrooms.
