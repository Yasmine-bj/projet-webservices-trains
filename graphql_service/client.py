"""
CLIENT GRAPHQL — joue le rôle de l'application mobile du voyageur.

Toutes les requêtes partent vers la MÊME URL (/graphql), en POST, avec un JSON
{"query": "...", "variables": {...}}. C'est le texte de la requête qui décide
quelles données et quels CHAMPS reviennent.

Lancer :  python -m graphql_service.client   (serveur GraphQL démarré)
"""
import json

import requests

URL = "http://localhost:8003/graphql"


def run(title, query, variables=None):
    print(f"========== {title} ==========")
    print(query.strip())
    resp = requests.post(URL, json={"query": query, "variables": variables or {}})
    print(f"-> HTTP {resp.status_code}  ({len(resp.content)} octets)")
    print("  ", json.dumps(resp.json(), ensure_ascii=False), "\n")


def main():
    run("1. REQUÊTE COMMUNE (benchmark) : tous les champs du train 1", """
query { train(id: 1) { id numero type gareDepart gareArrivee heureDepart
                       heureArrivee retardMin quai placesDispo prix } }""")

    run("2. REQUÊTE SPÉCIFIQUE : écran mobile, seulement ce qui s'affiche", """
query { train(id: 1) { numero heureDepart quai retardMin } }""")

    run("3. Écran « Mes voyages » : réservation + train lié, en UNE requête", """
query { reservations(passager: "Alice Martin") {
          id statut prix
          train { numero gareDepart gareArrivee heureDepart quai }
        } }""")

    run("4. Deux besoins en une seule requête (en REST : 2 appels)", """
query {
  versLyon: trains(arrivee: "Lyon") { numero heureDepart placesDispo }
  depuisLyon: trains(depart: "Lyon") { numero gareArrivee heureDepart }
}""")

    run("5. Mutation : réserver (avec variables)", """
mutation Reserver($train: Int!, $nom: String!) {
  reserver(trainId: $train, passager: $nom) { id statut prix train { numero } }
}""", {"train": 2, "nom": "Yasmine"})

    run("6. Erreur métier : train complet (HTTP 200 + champ errors)", """
mutation { reserver(trainId: 5, passager: "Yasmine") { id } }""")

    run("7. Erreur de schéma : champ inexistant, rejeté AVANT exécution", """
query { train(id: 1) { numero wifi } }""")


if __name__ == "__main__":
    main()
