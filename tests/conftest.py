import json
import os
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from attrition_api.create_db import creer_tables
from attrition_api.dataset import charger_donnees_brutes
from attrition_api.db import creer_moteur
from attrition_api.modele import charger_modele

DOSSIER_DONNEES = Path(__file__).resolve().parent / "donnees"
# En CI, TEST_DATABASE_URL pointe vers un service PostgreSQL. Sinon, SQLite suffit en local.
URL_BASE_TEST = os.environ.get("TEST_DATABASE_URL")
VARIABLES = (
    "APP_ENV",
    "API_KEY",
    "DATABASE_URL",
    "ADMIN_DATABASE_URL",
    "API_DB_PASSWORD",
)


@pytest.fixture(autouse=True)
def environnement_isole(monkeypatch, tmp_path):
    # Les tests partent d'un dossier vide et définissent leurs propres variables.
    for variable in VARIABLES:
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.fixture(scope="session")
def exemples():
    """Employés 478, 734 et 1839 et probabilités calculées par scripts/exporter_modele.py."""
    return json.loads((DOSSIER_DONNEES / "exemples_reference.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def modele():
    return charger_modele()


@pytest.fixture(scope="session")
def brut():
    """Les mêmes trois employés, lus dans des mini-extraits CSV."""
    return charger_donnees_brutes(DOSSIER_DONNEES / "sources")


@pytest.fixture
def url_base(tmp_path):
    """URL d'une base dont les tables viennent d'être recréées, vides."""
    url = URL_BASE_TEST or f"sqlite:///{tmp_path / 'test.db'}"
    moteur = creer_moteur(url)
    creer_tables(moteur, reinitialiser=True)
    moteur.dispose()
    return url


@pytest.fixture
def session(url_base):
    moteur = creer_moteur(url_base)
    with Session(moteur) as session:
        yield session
    moteur.dispose()
