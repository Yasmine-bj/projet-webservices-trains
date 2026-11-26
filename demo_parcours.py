"""
DÉMO DU PARCOURS COMPLET — les 4 technologies travaillent ENSEMBLE.

    1. REST     : un comparateur cherche les trains Paris -> Lyon
    2. GraphQL  : le voyageur réserve depuis l'appli mobile
    3. SOAP     : la banque valide le paiement
    4. REST     : on vérifie que la réservation est bien payée
    5. gRPC     : le voyageur suit son train en temps réel

C'est le message clé du projet : dans un vrai système, on ne choisit pas UNE
technologie, on utilise chacune là où elle est la meilleure.

Lancer :  python run_all.py   (terminal 1)
          python demo_parcours.py   (terminal 2)
"""
import grpc
import requests
from zeep import Client

from grpc_service import trains_pb2, trains_pb2_grpc


def etape(n, techno, texte):
    print(f"\n[{n}] {techno:<8} | {texte}")


def main():
    etape(1, "REST", "le comparateur cherche Paris -> Lyon   (GET /trains?depart=Paris&arrivee=Lyon)")
    trains = requests.get("http://localhost:8002/trains", params={"depart": "Paris", "arrivee": "Lyon"}).json()
    for t in trains:
        print(f"           TGV {t['numero']}  départ {t['heure_depart']}  {t['prix']} €  "
              f"({t['places_dispo']} places)")
    choix = trains[0]

    etape(2, "GraphQL", f"le voyageur réserve le TGV {choix['numero']} dans l'appli (mutation reserver)")
    q = ("mutation($t: Int!, $n: String!) { reserver(trainId: $t, passager: $n) "
         "{ id prix statut train { numero quai } } }")
    resa = requests.post("http://localhost:8003/graphql",
                         json={"query": q, "variables": {"t": choix["id"], "n": "Yasmine"}}).json()["data"]["reserver"]
    print(f"           réservation n°{resa['id']} — {resa['prix']} € — statut {resa['statut']}")

    etape(3, "SOAP", "la banque valide le paiement   (opération PayReservation du WSDL)")
    banque = Client("http://localhost:8001/soap?wsdl")
    paiement = banque.service.PayReservation(reservationId=resa["id"],
                                             numeroCarte="4970 1012 3456 7890", montant=resa["prix"])
    print(f"           paiement {paiement.statut} — transaction {paiement.transactionId}")

    etape(4, "REST", f"vérification   (GET /reservations/{resa['id']})")
    r = requests.get(f"http://localhost:8002/reservations/{resa['id']}").json()
    print(f"           statut de la réservation : {r['statut']}")

    etape(5, "gRPC", f"suivi du TGV {choix['numero']} en temps réel   (SuivreTrain, streaming)")
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = trains_pb2_grpc.TrainServiceStub(channel)
        for p in stub.SuivreTrain(trains_pb2.SuiviRequest(id=choix["id"], intervalle_s=1.0)):
            print(f"           {p.progression:3d}%  {p.gare_actuelle:<20} retard {p.retard_min} min")

    print("\nBon voyage ! 4 technologies, chacune dans le rôle où elle est la plus pertinente.")


if __name__ == "__main__":
    main()
