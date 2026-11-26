"""
SERVEUR GRAPHQL — port 8003
Rôle dans le scénario : l'APPLICATION MOBILE du voyageur.

Principes GraphQL appliqués :
  - UN SEUL endpoint : POST /graphql (au lieu d'une URL par ressource en REST)
  - Un SCHÉMA fortement typé décrit toutes les données disponibles
  - Le CLIENT choisit les champs qu'il veut -> pas d'over-fetching (idéal sur mobile)
  - Les relations se suivent dans une seule requête : reservation -> train
  - Query = lecture, Mutation = écriture

Schéma (SDL) généré par Strawberry à partir des classes Python ci-dessous :
    type Train { id numero type gareDepart gareArrivee heureDepart heureArrivee
                 retardMin quai placesDispo prix }
    type Reservation { id passager prix statut train: Train! }
    type Query {
      train(id: Int!): Train!                                  # requête commune (benchmark)
      trains(depart: String, arrivee: String): [Train!]!
      reservations(passager: String!): [Reservation!]!         # écran « Mes voyages »
    }
    type Mutation { reserver(trainId: Int!, passager: String!): Reservation! }

Interface de test GraphiQL (dans le navigateur) : http://localhost:8003/graphql

Lancer :  python -m graphql_service.server   (depuis le dossier du projet)
"""
from typing import Optional

import strawberry
import uvicorn
from fastapi import FastAPI
from graphql import GraphQLError
from strawberry.fastapi import GraphQLRouter

from common import data


def graphql_error(e: data.BusinessError) -> GraphQLError:
    """Les erreurs GraphQL arrivent dans le champ "errors" de la réponse (HTTP 200)."""
    return GraphQLError(e.message, extensions={"code": e.code})


@strawberry.type(description="Un train")
class Train:
    id: int
    numero: str
    type: str
    gare_depart: str
    gare_arrivee: str
    heure_depart: str
    heure_arrivee: str
    retard_min: int
    quai: str
    places_dispo: int
    prix: float


@strawberry.type(description="Une réservation de billet")
class Reservation:
    id: int
    passager: str
    prix: float
    statut: str
    train_id: strawberry.Private[int]  # interne, non exposé dans le schéma

    @strawberry.field(description="Le train réservé (relation résolue à la demande)")
    def train(self) -> Train:
        # Ce "resolver" n'est exécuté QUE si le client demande le champ train
        return Train(**data.get_train(self.train_id))


def to_reservation(r: dict) -> Reservation:
    return Reservation(id=r["id"], passager=r["passager"], prix=r["prix"],
                       statut=r["statut"], train_id=r["train_id"])


@strawberry.type
class Query:
    @strawberry.field(description="Un train à partir de son id (requête commune du benchmark)")
    def train(self, id: int) -> Train:
        try:
            return Train(**data.get_train(id))
        except data.BusinessError as e:
            raise graphql_error(e)

    @strawberry.field(description="Rechercher des trains")
    def trains(self, depart: Optional[str] = None, arrivee: Optional[str] = None) -> list[Train]:
        return [Train(**t) for t in data.search_trains(depart, arrivee)]

    @strawberry.field(description="Les réservations d'un passager (écran « Mes voyages »)")
    def reservations(self, passager: str) -> list[Reservation]:
        return [to_reservation(r) for r in data.list_reservations(passager)]


@strawberry.type
class Mutation:
    @strawberry.mutation(description="Réserver une place dans un train")
    def reserver(self, train_id: int, passager: str) -> Reservation:
        try:
            return to_reservation(data.create_reservation(train_id, passager))
        except data.BusinessError as e:
            raise graphql_error(e)


schema = strawberry.Schema(query=Query, mutation=Mutation)

app = FastAPI(title="API Trains — GraphQL")
app.include_router(GraphQLRouter(schema), prefix="/graphql")


if __name__ == "__main__":
    print(schema.as_str())  # affiche le schéma SDL complet au démarrage
    uvicorn.run(app, host="0.0.0.0", port=8003, log_level="warning")
