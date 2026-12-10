import os

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from attrition_api.acces import configurer_acces
from attrition_api.dataset import importer_employes
from attrition_api.db import (
    creer_moteur,
    enregistrer_modele,
    enregistrer_prediction,
    lire_employe,
    lister_employes,
)
from attrition_api.schemas import EXEMPLE_EMPLOYE

# Un rôle propre aux tests, pour ne pas changer le mot de passe du vrai rôle de l'API.
ROLE_TEST = "api_attrition_test"
MOT_DE_PASSE = "mot-de-passe-de-test"
sous_postgresql = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL", "").startswith("postgresql"),
    reason="Les rôles n'existent que sous PostgreSQL (TEST_DATABASE_URL)",
)


@pytest.fixture
def moteur_api(url_base, brut, modele):
    """Base avec trois employés et une prédiction, et un moteur connecté avec le rôle de l'API."""
    admin = creer_moteur(url_base)
    with Session(admin) as session:
        importer_employes(session, brut, ids_test={478})
        enregistrer_modele(session, modele)
        enregistrer_prediction(session, EXEMPLE_EMPLOYE, 0.5, modele, source="api")
    # Deux passages : le second met à jour un rôle qui existe déjà.
    configurer_acces(admin, "ancien-mot-de-passe", role_api=ROLE_TEST)
    configurer_acces(admin, MOT_DE_PASSE, role_api=ROLE_TEST)
    admin.dispose()

    url = make_url(url_base).set(username=ROLE_TEST, password=MOT_DE_PASSE)
    moteur = creer_moteur(url.render_as_string(hide_password=False))
    yield moteur
    moteur.dispose()


@sous_postgresql
def test_le_role_de_l_api_peut_lire_et_ajouter(moteur_api, modele):
    with Session(moteur_api) as session:
        ligne = enregistrer_prediction(session, EXEMPLE_EMPLOYE, 0.9, modele, source="api")
        assert ligne.id is not None
        assert session.scalar(text("SELECT COUNT(*) FROM predictions")) == 2


@sous_postgresql
def test_le_role_de_l_api_lit_les_employes_sans_leur_depart(moteur_api):
    with Session(moteur_api) as session:
        assert [e["id"] for e in lister_employes(session, limite=10)] == [478, 734, 1839]
        fiche = lire_employe(session, 478)
    assert fiche["poste"] == EXEMPLE_EMPLOYE["poste"]
    assert "a_quitte_l_entreprise" not in fiche


@sous_postgresql
@pytest.mark.parametrize(
    "requete",
    [
        "DELETE FROM predictions",
        "UPDATE predictions SET probabilite = 0",
        "SELECT a_quitte_l_entreprise FROM employes",
        "DROP TABLE predictions",
    ],
)
def test_le_role_de_l_api_ne_peut_rien_d_autre(moteur_api, requete):
    with (
        moteur_api.connect() as connexion,
        pytest.raises(ProgrammingError, match="permission|owner"),
    ):
        connexion.execute(text(requete))
