import pytest

from attrition_api.modele import (
    FICHIER_METADONNEES,
    FICHIER_MODELE,
    ArtefactInvalide,
    charger_modele,
)


def test_probabilites_de_reference(modele, exemples):
    entrees = [e["entree"] for e in exemples.values()]
    attendues = [e["probabilite_attendue"] for e in exemples.values()]
    assert modele.predire(entrees) == pytest.approx(attendues, abs=1e-9)


def test_artefact_modifie_refuse(tmp_path):
    copie = tmp_path / FICHIER_MODELE.name
    copie.write_bytes(FICHIER_MODELE.read_bytes() + b"\x00")
    with pytest.raises(ArtefactInvalide, match="Empreinte"):
        charger_modele(copie, FICHIER_METADONNEES)
