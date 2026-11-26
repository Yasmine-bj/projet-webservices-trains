"""
CLIENT gRPC — joue le rôle du tableau d'affichage en gare.

Le client utilise un STUB généré à partir du .proto : on appelle le service
distant comme une fonction locale (stub.GetTrain(...)). Les types sont vérifiés
à la construction des messages.

Lancer :  python -m grpc_service.client   (serveur gRPC démarré)
"""
import grpc

from grpc_service import trains_pb2, trains_pb2_grpc


def main():
    with grpc.insecure_channel("localhost:50051") as channel:
        stub = trains_pb2_grpc.TrainServiceStub(channel)

        print("========== 1. REQUÊTE COMMUNE (benchmark) : GetTrain(1) — unary ==========")
        t = stub.GetTrain(trains_pb2.TrainRequest(id=1))
        print(f"-> TGV {t.numero} {t.gare_depart} -> {t.gare_arrivee}, départ {t.heure_depart}, "
              f"quai {t.quai}, retard {t.retard_min} min")
        binaire = t.SerializeToString()
        print(f"   Message Protobuf : {len(binaire)} octets (binaire, illisible) :")
        print(f"   {binaire!r}\n")

        print("========== 2. REQUÊTE SPÉCIFIQUE : SuivreTrain(1) — server streaming ==========")
        print("   (les positions arrivent une par une, pendant que la connexion reste ouverte)\n")
        for p in stub.SuivreTrain(trains_pb2.SuiviRequest(id=1, intervalle_s=1.0)):
            barre = "#" * (p.progression // 10) + "-" * (10 - p.progression // 10)
            suite = f"  -> prochaine gare : {p.prochaine_gare}" if p.prochaine_gare else ""
            print(f"   [{barre}] {p.progression:3d}%  {p.statut:<8} {p.gare_actuelle:<20} "
                  f"retard {p.retard_min} min{suite}")
        print()

        print("========== 3. Erreur : GetTrain(999) ==========")
        try:
            stub.GetTrain(trains_pb2.TrainRequest(id=999))
        except grpc.RpcError as e:
            print(f"-> code gRPC {e.code().name} : {e.details()}")


if __name__ == "__main__":
    main()
