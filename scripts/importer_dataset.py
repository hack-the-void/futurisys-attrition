"""Insère les employés du projet 4 dans PostgreSQL, avec le compte propriétaire.

Usage :
    uv run python scripts/importer_dataset.py --source CHEMIN_DU_PROJET_4   # les 1 470
    uv run python scripts/importer_dataset.py --exemples                    # les 3 du dépôt
"""

import argparse
import sys
from pathlib import Path

import joblib
from sqlalchemy.orm import Session

from attrition_api.config import Settings
from attrition_api.dataset import charger_donnees_brutes, importer_employes
from attrition_api.db import creer_moteur

EXEMPLES = Path(__file__).resolve().parents[1] / "tests" / "donnees" / "sources"


def main() -> int:
    parser = argparse.ArgumentParser(description="Insère le dataset du projet 4 en base.")
    choix = parser.add_mutually_exclusive_group(required=True)
    choix.add_argument("--source", type=Path, help="Dossier du projet 4")
    choix.add_argument("--exemples", action="store_true", help="Les 3 employés versionnés")
    args = parser.parse_args()

    settings = Settings()
    url = settings.url_admin()
    if url is None:
        print("ADMIN_DATABASE_URL ou DATABASE_URL doit être définie.", file=sys.stderr)
        return 1

    if args.exemples:
        brut = charger_donnees_brutes(EXEMPLES)
        ids_test = brut.index  # tous les trois viennent du jeu de test
    else:
        brut = charger_donnees_brutes(args.source / "data")
        ids_test = joblib.load(args.source / "artefacts" / "modele_final.joblib")["X_test"].index

    moteur = creer_moteur(url.get_secret_value())
    with Session(moteur) as session:
        nombre = importer_employes(session, brut, ids_test)
        print(f"{nombre} employés dans la table employes ({len(ids_test)} en test).")
    moteur.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
