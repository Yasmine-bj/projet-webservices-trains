"""
Démarre les 4 serveurs DANS UN SEUL PROCESSUS.

Avantage : les 4 services partagent la même mémoire (common/data.py), comme s'ils
étaient branchés sur la même base de données. Une réservation créée via GraphQL
peut donc être payée via SOAP, puis consultée via REST (voir demo_parcours.py).

Lancer :  python run_all.py      puis Ctrl+C pour tout arrêter.
"""
import threading
import time

import uvicorn

from graphql_service.server import app as graphql_app
from grpc_service.server import create_server
from rest_service.server import app as rest_app
from soap_service.server import app as soap_app

HTTP_SERVERS = [
    ("SOAP     (banque)         http://localhost:8001/soap?wsdl", soap_app, 8001),
    ("REST     (comparateurs)   http://localhost:8002/docs", rest_app, 8002),
    ("GraphQL  (appli mobile)   http://localhost:8003/graphql", graphql_app, 8003),
]


def main():
    servers = []
    for label, app, port in HTTP_SERVERS:
        server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning"))
        threading.Thread(target=server.run, daemon=True).start()
        servers.append(server)
        print("Démarré :", label)

    grpc_server = create_server(50051)
    grpc_server.start()
    print("Démarré : gRPC     (temps réel)     localhost:50051")
    print("\nLes 4 serveurs tournent. Ctrl+C pour arrêter.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for s in servers:
            s.should_exit = True
        grpc_server.stop(0)
        print("\nServeurs arrêtés.")


if __name__ == "__main__":
    main()
