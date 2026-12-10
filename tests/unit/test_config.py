from pathlib import Path

import pytest
from pydantic import ValidationError

from attrition_api.config import LONGUEUR_MIN_CLE_API, Settings, main

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"
CLE_VALIDE = "cle-de-test-" + "x" * LONGUEUR_MIN_CLE_API
URL_VALIDE = "postgresql+psycopg://attrition:mdp-de-test@localhost:5432/attrition"


def definir_prod(monkeypatch, api_key=CLE_VALIDE, database_url=URL_VALIDE):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("API_KEY", api_key)
    monkeypatch.setenv("DATABASE_URL", database_url)


def test_secrets_facultatifs_en_dev(monkeypatch):
    monkeypatch.setenv("APP_ENV", "dev")
    assert Settings().api_key is None


@pytest.mark.parametrize(
    ("api_key", "database_url", "champ_en_cause"),
    [
        ("", URL_VALIDE, "API_KEY"),
        ("trop-courte", URL_VALIDE, "API_KEY"),
        (CLE_VALIDE, "sqlite:///attrition.db", "DATABASE_URL"),
    ],
)
def test_production_refuse_les_secrets_invalides(
    monkeypatch, api_key, database_url, champ_en_cause
):
    definir_prod(monkeypatch, api_key=api_key, database_url=database_url)
    with pytest.raises(ValidationError, match=champ_en_cause):
        Settings()


def test_env_example_est_refuse_en_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    with pytest.raises(ValidationError):
        Settings(_env_file=ENV_EXAMPLE)


def test_secrets_absents_des_messages_d_erreur(monkeypatch):
    # APP_ENV manque. Pydantic peut tronquer une valeur : on cherche donc aussi input_value.
    monkeypatch.setenv("API_KEY", CLE_VALIDE)
    monkeypatch.setenv("DATABASE_URL", URL_VALIDE)
    with pytest.raises(ValidationError) as erreur:
        Settings()
    assert "input_value" not in str(erreur.value)
    assert "mdp-de-test" not in str(erreur.value)


def test_commande_de_controle(monkeypatch, capsys):
    definir_prod(monkeypatch)
    assert main() == 0
    definir_prod(monkeypatch, api_key="trop-courte-mais-secrete")
    assert main() == 1
    sortie = capsys.readouterr()
    assert "API_KEY" in sortie.err
    assert "trop-courte-mais-secrete" not in sortie.out + sortie.err
    assert "mdp-de-test" not in sortie.out + sortie.err
