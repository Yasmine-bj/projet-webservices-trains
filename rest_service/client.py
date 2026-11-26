"""
CLIENT REST — joue le rôle d'un comparateur de voyages.

Un client REST n'a besoin d'aucun code généré : il construit des URL, choisit
un verbe HTTP et lit le JSON. On peut faire exactement la même chose avec
curl ou Postman.

Lancer :  python -m rest_service.client   (serveur REST démarré)
"""
import json

import requests

BASE = "http://localhost:8002"


def call(method: str, path: str, **kwargs):
    """Envoie la requête et affiche : verbe, URL, code HTTP, JSON et taille."""
    resp = requests.request(method, BASE + path, **kwargs)
    print(f"{method} {path}")
    if "json" in kwargs:
        print(f"   corps envoyé : {json.dumps(kwargs['json'], ensure_ascii=False)}")
    print(f"   -> HTTP {resp.status_code}  ({len(resp.content)} octets)")
    if resp.content:
        print("  ", json.dumps(resp.json(), ensure_ascii=False))
    print()
    return resp


def main():
    print("========== 1. REQUÊTE COMMUNE (benchmark) ==========")
    call("GET", "/trains/1")

    print("========== 2. REQUÊTE SPÉCIFIQUE : recherche Paris -> Lyon ==========")
    call("GET", "/trains", params={"depart": "Paris", "arrivee": "Lyon"})

    print("========== 3. Réservation ==========")
    resa = call("POST", "/reservations", json={"train_id": 1, "passager": "Yasmine"}).json()
    call("GET", f"/reservations/{resa['id']}")

    print("========== 4. Les codes HTTP portent les erreurs ==========")
    call("GET", "/trains/999")                                                  # 404
    call("POST", "/reservations", json={"train_id": 5, "passager": "Yasmine"})  # 409 : complet
    call("POST", "/reservations", json={"train_id": "abc"})                     # 422 : JSON invalide


if __name__ == "__main__":
    main()
