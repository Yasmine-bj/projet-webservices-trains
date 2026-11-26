"""
SERVEUR REST — port 8002
Rôle dans le scénario : API PUBLIQUE pour les comparateurs de voyages (type Trainline).

Principes REST appliqués :
  - Tout est une RESSOURCE identifiée par une URL : /trains, /trains/1, /reservations/3
  - On agit dessus avec les VERBES HTTP : GET (lire), POST (créer)
  - Les CODES HTTP disent ce qui s'est passé : 200 OK, 201 Created, 404, 409, 422
  - Sans état (stateless) : chaque requête contient tout ce qu'il faut
  - Échanges en JSON

Routes :
    GET  /trains/{id}                       -> REQUÊTE COMMUNE (benchmark)
    GET  /trains?depart=Paris&arrivee=Lyon  -> recherche de trains (requête spécifique)
    POST /reservations                      -> réserver une place (201 Created)
    GET  /reservations/{id}                 -> consulter une réservation

Documentation générée automatiquement par FastAPI (OpenAPI / Swagger) :
    http://localhost:8002/docs          interface Swagger interactive
    http://localhost:8002/openapi.json  spécification OpenAPI (importable dans Postman)

Lancer :  python -m rest_service.server   (depuis le dossier du projet)
"""
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from common import data

app = FastAPI(
    title="API Trains — REST",
    version="1.0",
    description="API publique de réservation de trains (projet comparatif SOAP / REST / GraphQL / gRPC).",
)

# Traduction des erreurs métier en codes HTTP : c'est LE mécanisme d'erreur de REST
HTTP_CODES = {"NOT_FOUND": 404, "CONFLICT": 409, "INVALID": 422}


def http_error(e: data.BusinessError) -> HTTPException:
    return HTTPException(status_code=HTTP_CODES[e.code], detail=e.message)


# --- Modèles : décrivent le JSON échangé (et alimentent la doc Swagger) ---

class Train(BaseModel):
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


class ReservationCreate(BaseModel):
    train_id: int
    passager: str


class Reservation(BaseModel):
    id: int
    train_id: int
    passager: str
    prix: float
    statut: str


# --- Routes ---

@app.get("/trains/{train_id}", response_model=Train, tags=["Trains"],
         summary="Obtenir un train (requête commune du benchmark)")
def read_train(train_id: int):
    try:
        return data.get_train(train_id)
    except data.BusinessError as e:
        raise http_error(e)


@app.get("/trains", response_model=list[Train], tags=["Trains"],
         summary="Rechercher des trains par gare de départ et/ou d'arrivée")
def search(depart: str | None = None, arrivee: str | None = None):
    return data.search_trains(depart, arrivee)


@app.post("/reservations", response_model=Reservation, status_code=201, tags=["Réservations"],
          summary="Réserver une place")
def create_reservation(payload: ReservationCreate):
    try:
        return data.create_reservation(payload.train_id, payload.passager)
    except data.BusinessError as e:
        raise http_error(e)


@app.get("/reservations/{reservation_id}", response_model=Reservation, tags=["Réservations"],
         summary="Consulter une réservation")
def read_reservation(reservation_id: int):
    try:
        return data.get_reservation(reservation_id)
    except data.BusinessError as e:
        raise http_error(e)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="warning")
