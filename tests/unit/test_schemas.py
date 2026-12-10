import pytest
from pydantic import ValidationError

from attrition_api.schemas import EXEMPLE_EMPLOYE, Employe


def test_exemple_de_la_documentation_valide():
    assert Employe(**EXEMPLE_EMPLOYE).model_dump() == EXEMPLE_EMPLOYE


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("age", 15),
        ("poste", "Stagiaire"),
        ("note_evaluation_actuelle", 0),
    ],
)
def test_valeur_hors_domaine_refusee(champ, valeur):
    with pytest.raises(ValidationError, match=champ):
        Employe(**EXEMPLE_EMPLOYE | {champ: valeur})


def test_champ_inconnu_refuse():
    # Un champ en trop signale souvent une faute de frappe côté client.
    with pytest.raises(ValidationError, match="departement"):
        Employe(**EXEMPLE_EMPLOYE | {"departement": "Commercial"})


def test_durees_incoherentes_refusees():
    # Six ans dans l'entreprise pour trois ans d'expérience.
    with pytest.raises(ValidationError, match="Durées incohérentes"):
        Employe(**EXEMPLE_EMPLOYE | {"annees_dans_l_entreprise": 6})
