"""
BENCHMARK — la REQUÊTE COMMUNE (« donne-moi le train n°1 ») avec les 4 technologies.

Mesures :
  1. Taille de la requête et de la réponse (corps du message, sans les en-têtes)
  2. Latence moyenne et médiane sur N appels (connexion réutilisée)

Les 4 réponses contiennent exactement les mêmes 11 champs du train : la seule
différence est le format (XML, JSON, Protobuf) et le protocole.

Attention à l'interprétation : tout tourne en local, donc on mesure surtout le coût
de sérialisation et du framework, pas celui du réseau. Sur un vrai réseau (mobile,
4G...), l'écart de taille des messages pèserait davantage.

Lancer :  python run_all.py   (terminal 1)
          python benchmark.py          (terminal 2) — ou : python benchmark.py 5000
"""
import statistics
import sys
import time

import grpc
import requests

from grpc_service import trains_pb2, trains_pb2_grpc

N = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
WARMUP = 50

SOAP_REQUEST = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" '
    'xmlns:tns="http://ensiie.fr/trains">'
    "<soap:Body><tns:GetTrainRequest><tns:id>1</tns:id></tns:GetTrainRequest></soap:Body>"
    "</soap:Envelope>"
).encode()
SOAP_HEADERS = {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": "http://ensiie.fr/trains/GetTrain"}
GRAPHQL_BODY = {"query": "{ train(id: 1) { id numero type gareDepart gareArrivee heureDepart "
                         "heureArrivee retardMin quai placesDispo prix } }"}


def measure(call):
    """Exécute call() N fois (après un échauffement), renvoie les durées en ms."""
    for _ in range(WARMUP):
        call()
    durees = []
    for _ in range(N):
        t0 = time.perf_counter()
        call()
        durees.append((time.perf_counter() - t0) * 1000)
    return durees


def main():
    http = requests.Session()   # connexion HTTP réutilisée (keep-alive), comme gRPC
    channel = grpc.insecure_channel("localhost:50051")
    stub = trains_pb2_grpc.TrainServiceStub(channel)
    results = []
    print(f"Benchmark en cours ({N} appels par technologie)...")

    # SOAP
    def soap():
        return http.post("http://localhost:8001/soap", data=SOAP_REQUEST, headers=SOAP_HEADERS)
    results.append(("SOAP (XML)", len(SOAP_REQUEST), len(soap().content), measure(soap)))

    # REST
    def rest():
        return http.get("http://localhost:8002/trains/1")
    results.append(("REST (JSON)", 0, len(rest().content), measure(rest)))

    # GraphQL
    def gql():
        return http.post("http://localhost:8003/graphql", json=GRAPHQL_BODY)
    req_size = len(requests.Request("POST", "http://x", json=GRAPHQL_BODY).prepare().body)
    results.append(("GraphQL (JSON)", req_size, len(gql().content), measure(gql)))

    # gRPC
    request = trains_pb2.TrainRequest(id=1)
    def rpc():
        return stub.GetTrain(request)
    results.append(("gRPC (Protobuf)", len(request.SerializeToString()),
                    len(rpc().SerializeToString()), measure(rpc)))
    channel.close()

    print(f"\nRequête commune : obtenir le train n°1 — {N} appels par technologie\n")
    print(f"{'Technologie':<17}{'Requête (o)':>12}{'Réponse (o)':>13}{'Moyenne (ms)':>14}{'Médiane (ms)':>14}")
    print("-" * 70)
    for name, rq, rs, t in results:
        print(f"{name:<17}{rq:>12}{rs:>13}{statistics.mean(t):>14.3f}{statistics.median(t):>14.3f}")
    print("\nREST : requête GET sans corps (l'id est dans l'URL).")
    print("gRPC : taille du message Protobuf seul (hors trames HTTP/2).")

    with open("benchmark_results.csv", "w", encoding="utf-8") as f:
        f.write("technologie,requete_octets,reponse_octets,moyenne_ms,mediane_ms\n")
        for name, rq, rs, t in results:
            f.write(f"{name},{rq},{rs},{statistics.mean(t):.3f},{statistics.median(t):.3f}\n")
    print("Résultats enregistrés dans benchmark_results.csv")


if __name__ == "__main__":
    main()
