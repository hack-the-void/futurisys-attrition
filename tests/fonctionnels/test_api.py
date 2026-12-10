import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from attrition_api.dataset import importer_employes
from attrition_api.db import Entree, PredictionEnregistree
from attrition_api.main import app
from attrition_api.schemas import EXEMPLE_EMPLOYE

CLE_TEST = "cle-de-test-pour-les-appels-a-l-api"
EN_TETES = {"X-API-Key": CLE_TEST}


@pytest.fixture
def client(monkeypatch, url_base):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("API_KEY", CLE_TEST)
    monkeypatch.setenv("DATABASE_URL", url_base)
    with TestClient(app) as client:
        yield client


@pytest.fixture
def employes(session, brut):
    importer_employes(session, brut, ids_test={478})


def test_health_sans_authentification(client):
    reponse = client.get("/health")
    assert reponse.status_code == 200
    assert reponse.json() == {"statut": "ok", "version_api": app.version, "version_modele": "1.0.0"}


@pytest.mark.parametrize("en_tetes", [{}, {"X-API-Key": "mauvaise-cle"}])
def test_cle_absente_ou_fausse(client, en_tetes):
    reponse = client.post("/predictions", headers=en_tetes, json=EXEMPLE_EMPLOYE)
    assert reponse.status_code == 401


def test_prediction_enregistree(client, session):
    reponse = client.post("/predictions", headers=EN_TETES, json=EXEMPLE_EMPLOYE)
    assert reponse.status_code == 201
    prediction = reponse.json()
    ligne = session.get(PredictionEnregistree, prediction["id_prediction"])
    assert ligne.probabilite == pytest.approx(prediction["probabilite_depart"])
    assert ligne.entree.poste == EXEMPLE_EMPLOYE["poste"]


def test_entree_invalide_non_enregistree(client, session):
    employe = EXEMPLE_EMPLOYE | {"poste": "Stagiaire"}
    reponse = client.post("/predictions", headers=EN_TETES, json=employe)
    assert reponse.status_code == 422
    assert session.scalars(select(Entree)).all() == []


def test_lister_les_employes(client, employes):
    reponse = client.get("/employes", headers=EN_TETES, params={"limite": 2})
    assert [e["id"] for e in reponse.json()] == [478, 734]


@pytest.mark.parametrize(
    ("profil", "risque"), [("depart", True), ("stable", False), ("premier_emploi", True)]
)
def test_prediction_d_un_employe_choisi(client, employes, exemples, profil, risque):
    exemple = exemples[profil]
    reponse = client.post(f"/employes/{exemple['id_employee']}/predictions", headers=EN_TETES)
    assert reponse.status_code == 201
    prediction = reponse.json()
    assert prediction["probabilite_depart"] == pytest.approx(exemple["probabilite_attendue"])
    assert prediction["risque_depart"] is risque


def test_employe_introuvable(client, employes):
    reponse = client.post("/employes/1/predictions", headers=EN_TETES)
    assert reponse.status_code == 404


def test_demarrage_refuse_sans_tables(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'vide.db'}")
    with pytest.raises(RuntimeError, match="create_db"), TestClient(app):
        pass
