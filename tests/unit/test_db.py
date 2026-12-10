import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError

from attrition_api.create_db import main
from attrition_api.db import (
    CHAMPS_ENTREE,
    Entree,
    PredictionEnregistree,
    creer_moteur,
    enregistrer_modele,
    enregistrer_prediction,
)
from attrition_api.modele import ModeleAttrition
from attrition_api.schemas import EXEMPLE_EMPLOYE, Employe


@pytest.fixture
def session(session, modele):
    # Une prédiction référence toujours une version de modèle connue.
    enregistrer_modele(session, modele)
    return session


def compter(session, table):
    return session.scalar(select(func.count()).select_from(table))


def test_colonnes_de_la_table_entrees_identiques_au_schema_api():
    assert CHAMPS_ENTREE == list(Employe.model_fields)


def test_enregistrer_et_relire(session, modele):
    ligne = enregistrer_prediction(session, EXEMPLE_EMPLOYE, 0.9, modele, source="script")
    assert ligne.id is not None
    assert ligne.risque_depart is True
    assert ligne.entree.recue_le is not None
    assert session.scalars(select(PredictionEnregistree)).all() == [ligne]


def test_entree_liee_a_un_employe_inconnu_refusee(session, modele):
    with pytest.raises(IntegrityError):
        enregistrer_prediction(
            session, EXEMPLE_EMPLOYE, 0.5, modele, source="api", employe_id=999_999
        )
    session.rollback()
    assert compter(session, Entree) == 0


def test_probabilite_hors_bornes_refusee_par_la_base(session, modele):
    with pytest.raises(IntegrityError):
        enregistrer_prediction(session, EXEMPLE_EMPLOYE, 1.5, modele, source="script")


def test_meme_version_avec_un_autre_fichier_refusee(session, modele):
    autre = ModeleAttrition(modele.estimateur, modele.metadonnees | {"sha256_modele": "0" * 64})
    with pytest.raises(RuntimeError, match="déjà enregistrée"):
        enregistrer_modele(session, autre)


def test_create_db_cree_les_tables(monkeypatch, tmp_path):
    url = f"sqlite:///{tmp_path / 'neuve.db'}"
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv("DATABASE_URL", url)
    assert main([]) == 0
    moteur = creer_moteur(url)
    assert set(inspect(moteur).get_table_names()) == {
        "employes",
        "modeles",
        "entrees",
        "predictions",
    }
    moteur.dispose()
