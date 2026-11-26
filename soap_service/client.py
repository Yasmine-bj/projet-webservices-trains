"""
CLIENT SOAP — joue le rôle du site de réservation qui demande le paiement à la banque.

Le client ne connaît QUE l'URL du WSDL. La bibliothèque zeep lit le contrat et
génère les opérations automatiquement (comme wsdl2java dans le TP Axis2, qui
génère le "stub"). On appelle client.service.PayReservation(...) comme une
fonction : zeep construit l'enveloppe XML et vérifie les types du contrat.

Les numéros de carte sont FICTIFS (simulation) : une carte finissant par 0000
est refusée par la "banque".

Lancer :  python -m soap_service.client   (serveur SOAP démarré)
"""
from lxml import etree
from zeep import Client
from zeep.exceptions import Fault
from zeep.plugins import HistoryPlugin

WSDL_URL = "http://localhost:8001/soap?wsdl"


def show_xml(history):
    print("   --- Enveloppe SOAP envoyée ---")
    print(etree.tostring(history.last_sent["envelope"], pretty_print=True, encoding="unicode"))
    print("   --- Enveloppe SOAP reçue ---")
    print(etree.tostring(history.last_received["envelope"], pretty_print=True, encoding="unicode"))


def main():
    history = HistoryPlugin()       # garde les vrais messages XML échangés
    client = Client(WSDL_URL, plugins=[history])

    print("========== 1. REQUÊTE COMMUNE (benchmark) : GetTrain(1) ==========")
    t = client.service.GetTrain(id=1)
    print(f"-> TGV {t.numero} {t.gareDepart} -> {t.gareArrivee}, {t.prix} €\n")

    print("========== 2. REQUÊTE SPÉCIFIQUE : payer la réservation n°1 (59 €) ==========")
    try:
        r = client.service.PayReservation(reservationId=1,
                                          numeroCarte="4970 1012 3456 7890", montant=59.0)
        print(f"-> Paiement {r.statut}, transaction {r.transactionId}\n")
        show_xml(history)
    except Fault as f:
        print(f"-> soap:Fault : {f.message}  (déjà payée ? relancez le serveur)\n")

    print("========== 3. Paiement refusé par la banque (carte ...0000) ==========")
    try:
        client.service.PayReservation(reservationId=2, numeroCarte="4970 1012 3456 0000", montant=65.0)
    except Fault as f:
        print(f"-> soap:Fault : {f.message}\n")
        show_xml(history)

    print("========== 4. Mauvais montant ==========")
    try:
        client.service.PayReservation(reservationId=2, numeroCarte="4970 1012 3456 7890", montant=10.0)
    except Fault as f:
        print(f"-> soap:Fault : {f.message}\n")

    print("========== 5. Type invalide : le WSDL impose un xsd:int ==========")
    try:
        client.service.PayReservation(reservationId="abc", numeroCarte="x", montant=1.0)
    except Fault as f:
        print(f"-> soap:Fault : {f.message}")


if __name__ == "__main__":
    main()
