import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "tableau_de_bord.py"
spec = importlib.util.spec_from_file_location("tableau_de_bord", SCRIPT)
tableau = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tableau)


def test_formulaire_decrit_les_25_champs():
    champs = {c["nom"]: c for c in tableau.decrire_champs()}
    assert len(champs) == 25
    assert champs["poste"]["genre"] == "choix"
    assert "Consultant" in champs["poste"]["options"]
    assert champs["heure_supplementaires"]["genre"] == "booleen"
    assert (champs["age"]["genre"], champs["age"]["min"], champs["age"]["max"]) == (
        "entier",
        16,
        75,
    )
    assert champs["revenu_mensuel"]["genre"] == "decimal"


@pytest.mark.parametrize(
    ("motif", "chemin", "relaye"),
    [
        ("RELAIS_GET", "/api/employes/478", True),
        ("RELAIS_GET", "/api/modele", True),
        ("RELAIS_GET", "/api/predictions", False),
        ("RELAIS_GET", "/api/employes/478/../../docs", False),
        ("RELAIS_POST", "/api/employes/478/predictions", True),
        ("RELAIS_POST", "/api/predictions", True),
        ("RELAIS_POST", "/api/modele", False),
    ],
)
def test_seules_les_routes_utiles_sont_relayees(motif, chemin, relaye):
    assert bool(getattr(tableau, motif).match(chemin)) is relaye
