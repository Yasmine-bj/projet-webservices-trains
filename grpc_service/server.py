"""
SERVEUR gRPC — port 50051
Rôle dans le scénario : SUIVI DES TRAINS EN TEMPS RÉEL.

Principes gRPC appliqués :
  - Contrat d'abord : trains.proto définit les messages et les méthodes (rpc)
  - Le code de base est GÉNÉRÉ par protoc : trains_pb2.py (messages)
    et trains_pb2_grpc.py (classe de base du serveur + stub du client)
  - Transport HTTP/2 (connexion persistante, multiplexage, streaming)
  - Encodage binaire Protobuf (compact, rapide, mais illisible pour un humain)
  - On implémente simplement une classe avec une méthode par rpc

Lancer :  python -m grpc_service.server   (depuis le dossier du projet)
"""
import time
from concurrent import futures

import grpc

from common import data
from grpc_service import trains_pb2, trains_pb2_grpc

# Traduction des erreurs métier en codes de statut gRPC (normalisés, comme les codes HTTP)
GRPC_CODES = {
    "NOT_FOUND": grpc.StatusCode.NOT_FOUND,
    "CONFLICT": grpc.StatusCode.FAILED_PRECONDITION,
    "INVALID": grpc.StatusCode.INVALID_ARGUMENT,
}


class TrainServicer(trains_pb2_grpc.TrainServiceServicer):

    def GetTrain(self, request, context):
        try:
            return trains_pb2.Train(**data.get_train(request.id))
        except data.BusinessError as e:
            context.abort(GRPC_CODES[e.code], e.message)

    def SuivreTrain(self, request, context):
        intervalle = request.intervalle_s or 1.0
        try:
            trajet = list(data.simulate_trip(request.id))
        except data.BusinessError as e:
            context.abort(GRPC_CODES[e.code], e.message)
        for position in trajet:
            if not context.is_active():      # le client a coupé le flux
                return
            yield trains_pb2.Position(**position)   # "yield" = envoi d'un message dans le flux
            time.sleep(intervalle)


def create_server(port: int = 50051) -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    trains_pb2_grpc.add_TrainServiceServicer_to_server(TrainServicer(), server)
    # En production : server.add_secure_port(...) avec des certificats TLS
    server.add_insecure_port(f"[::]:{port}")
    return server


if __name__ == "__main__":
    srv = create_server()
    srv.start()
    print("Serveur gRPC démarré sur le port 50051 (Ctrl+C pour arrêter)")
    srv.wait_for_termination()
