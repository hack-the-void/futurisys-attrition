"""Insère les 1 470 employés du projet 4 dans PostgreSQL, avec le compte propriétaire.

Le découpage train/test vient de l'artefact du projet 4.

Usage :
    uv run python scripts/importer_dataset.py --source ../technova-attrition
"""

import argparse
import sys
from pathlib import Path

import joblib
from sqlalchemy.orm import Session

from attrition_api.config import Settings
from attrition_api.dataset import charger_donnees_brutes, importer_employes
from attrition_api.db import creer_moteur


def main() -> int:
    parser = argparse.ArgumentParser(description="Insère le dataset du projet 4 en base.")
    parser.add_argument("--source", type=Path, required=True, help="Dossier du projet 4")
    args = parser.parse_args()

    settings = Settings()
    url = settings.url_admin()
    if url is None:
        print("ADMIN_DATABASE_URL ou DATABASE_URL doit être définie.", file=sys.stderr)
        return 1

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
