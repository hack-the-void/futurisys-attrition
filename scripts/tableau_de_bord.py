"""Tableau de bord local pour tester l'API avec les vrais employés du dataset.

On choisit un employé dans la liste : la page lit sa fiche (`GET /employes/{id}`) et
demande sa prédiction à l'API (`POST /employes/{id}/predictions`), calculée au moment de
l'appel. On peut ensuite modifier ses champs et envoyer ce scénario (`POST /predictions`).
Chaque prédiction est enregistrée en base par l'API.

Le serveur relaie les appels vers l'API en ajoutant la clé : elle n'apparaît jamais dans le
navigateur. Pour la liste, il lit aussi le départ réel et le jeu train/test avec
ADMIN_DATABASE_URL : l'API ne les expose pas, mais ils permettent de juger la prédiction.
Il n'écoute que sur 127.0.0.1.

Prérequis : l'API tourne (docker compose up -d) et le dataset est importé
(scripts/importer_dataset.py).

Usage :
    uv run python scripts/tableau_de_bord.py
    uv run python scripts/tableau_de_bord.py --port 8050 --api http://127.0.0.1:8000
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from sqlalchemy import text

from attrition_api.config import Settings
from attrition_api.db import creer_moteur
from attrition_api.schemas import Employe

PAGE = Path(__file__).with_name("tableau_de_bord.html")
JSON = "application/json"
# Routes de l'API que la page peut appeler, préfixées par /api.
RELAIS_GET = re.compile(r"^/api/(health|modele|employes/\d+)$")
RELAIS_POST = re.compile(r"^/api/(predictions|employes/\d+/predictions)$")

REQUETE_EMPLOYES = """
SELECT id, age, genre, departement, poste, jeu, a_quitte_l_entreprise
FROM employes
ORDER BY id
"""


def decrire_champs() -> list[dict]:
    """Type, bornes et valeurs possibles de chaque champ, pour construire le formulaire."""
    proprietes = Employe.model_json_schema()["properties"]
    champs = []
    for nom, p in proprietes.items():
        if "enum" in p:
            genre = "choix"
        elif p["type"] == "boolean":
            genre = "booleen"
        else:
            genre = "entier" if p["type"] == "integer" else "decimal"
        champs.append(
            {
                "nom": nom,
                "genre": genre,
                "options": p.get("enum"),
                "min": p.get("minimum", p.get("exclusiveMinimum")),
                "max": p.get("maximum"),
            }
        )
    return champs


def charger_employes(url_base: str) -> list[dict]:
    moteur = creer_moteur(url_base)
    with moteur.connect() as connexion:
        lignes = connexion.execute(text(REQUETE_EMPLOYES)).mappings().all()
    moteur.dispose()
    return [dict(ligne) for ligne in lignes]


def creer_gestionnaire(donnees: bytes, url_api: str, cle: str) -> type[BaseHTTPRequestHandler]:
    class Gestionnaire(BaseHTTPRequestHandler):
        def _repondre(self, code: int, corps: bytes, type_contenu: str = JSON) -> None:
            self.send_response(code)
            self.send_header("Content-Type", type_contenu)
            self.send_header("Content-Length", str(len(corps)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corps)

        def _relayer(self, methode: str, corps: bytes | None = None) -> None:
            requete = urllib.request.Request(
                url_api + self.path.removeprefix("/api"),
                data=corps,
                method=methode,
                headers={"X-API-Key": cle, "Content-Type": JSON},
            )
            try:
                with urllib.request.urlopen(requete, timeout=15) as reponse:
                    self._repondre(reponse.status, reponse.read())
            except urllib.error.HTTPError as erreur:
                self._repondre(erreur.code, erreur.read())
            except urllib.error.URLError as erreur:
                message = {"detail": f"API injoignable sur {url_api} : {erreur.reason}"}
                self._repondre(HTTPStatus.BAD_GATEWAY, json.dumps(message).encode())

        def do_GET(self) -> None:  # noqa: N802 (nom imposé par http.server)
            if self.path == "/":
                self._repondre(HTTPStatus.OK, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/donnees":
                self._repondre(HTTPStatus.OK, donnees)
            elif RELAIS_GET.match(self.path):
                self._relayer("GET")
            else:
                self._repondre(HTTPStatus.NOT_FOUND, b"{}")

        def do_POST(self) -> None:  # noqa: N802
            if not RELAIS_POST.match(self.path):
                self._repondre(HTTPStatus.NOT_FOUND, b"{}")
                return
            taille = int(self.headers.get("Content-Length", 0))
            self._relayer("POST", self.rfile.read(taille))

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            if self.command == "POST":
                sys.stderr.write(f"POST {self.path} -> {args[1]}\n")

    return Gestionnaire


def main() -> int:
    parser = argparse.ArgumentParser(description="Tableau de bord de test de l'API.")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--api", default="http://127.0.0.1:8000", help="Adresse de l'API")
    args = parser.parse_args()

    settings = Settings()
    url_base = settings.url_admin()
    if settings.api_key is None or url_base is None:
        print("API_KEY et ADMIN_DATABASE_URL (ou DATABASE_URL) doivent être définies.")
        return 1

    employes = charger_employes(url_base.get_secret_value())
    if not employes:
        print("La table employes est vide : lancer d'abord scripts/importer_dataset.py.")
        return 1
    donnees = json.dumps({"employes": employes, "champs": decrire_champs()}, ensure_ascii=False)

    cle = settings.api_key.get_secret_value()
    gestionnaire = creer_gestionnaire(donnees.encode(), args.api.rstrip("/"), cle)
    serveur = ThreadingHTTPServer(("127.0.0.1", args.port), gestionnaire)
    print(f"{len(employes)} employés chargés. Tableau de bord : http://127.0.0.1:{args.port}")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
