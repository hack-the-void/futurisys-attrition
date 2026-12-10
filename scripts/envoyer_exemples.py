"""Envoie les employés de db/exemples/predictions.csv à l'API et compare les probabilités.

L'API doit tourner (docker compose up -d). La clé est lue dans .env.

Usage :
    uv run python scripts/envoyer_exemples.py
"""

import sys
from pathlib import Path

import httpx
import pandas as pd

from attrition_api.config import Settings
from attrition_api.schemas import Employe

FICHIER = Path(__file__).resolve().parents[1] / "db" / "exemples" / "predictions.csv"
URL_API = "http://127.0.0.1:8000"


def main() -> int:
    cle = Settings().api_key
    if cle is None:
        print("API_KEY doit être définie.", file=sys.stderr)
        return 1

    ecarts = 0
    with httpx.Client(base_url=URL_API, headers={"X-API-Key": cle.get_secret_value()}) as client:
        for ligne in pd.read_csv(FICHIER).to_dict("records"):
            employe = {champ: ligne[champ] for champ in Employe.model_fields}
            reponse = client.post("/predictions", json=employe)
            reponse.raise_for_status()
            obtenue = reponse.json()["probabilite_depart"]
            identique = abs(obtenue - ligne["probabilite_depart"]) < 1e-3
            ecarts += not identique
            print(
                f"Employé {ligne['id_employee']} : {obtenue:.3f}, "
                f"attendu {ligne['probabilite_depart']:.3f} {'ok' if identique else 'ÉCART'}"
            )
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
