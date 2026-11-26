"""
SERVEUR SOAP — port 8001
Rôle dans le scénario : la BANQUE, qui valide le paiement des billets.

Fonctionnement :
  GET  /soap?wsdl  -> publie le contrat WSDL (trains.wsdl)
  POST /soap       -> reçoit une ENVELOPPE SOAP (XML), exécute l'opération,
                      renvoie une enveloppe SOAP de réponse (XML)
  Erreur           -> <soap:Fault>, le mécanisme d'erreur standard de SOAP (HTTP 500)

Le contrat WSDL est écrit à la main (contract-first). Le serveur lit l'enveloppe
avec lxml. (La bibliothèque serveur SOAP de Python, spyne, ne fonctionne plus
avec Python 3.12+ : on traite donc le XML directement, ce qui rend visible
tout ce qu'un framework comme Axis2 fait en coulisses.)

Sécurité : en production, une banque ajouterait WS-Security (signature et
chiffrement XML, jetons d'authentification) dans l'en-tête <soap:Header>.

Lancer :  python -m soap_service.server   (depuis le dossier du projet)
"""
from pathlib import Path
from xml.sax.saxutils import escape

import uvicorn
from fastapi import FastAPI, Request, Response
from lxml import etree

from common import data

SOAP_ENV = "http://schemas.xmlsoap.org/soap/envelope/"
TNS = "http://ensiie.fr/trains"
NS = {"soap": SOAP_ENV, "tns": TNS}
WSDL = (Path(__file__).parent / "trains.wsdl").read_text(encoding="utf-8")
XML_TYPE = "text/xml; charset=utf-8"

app = FastAPI(title="API Trains — SOAP (banque)")


def envelope(body: str) -> str:
    """Emballe un contenu XML dans une enveloppe SOAP 1.1."""
    return (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<soap:Envelope xmlns:soap="{SOAP_ENV}" xmlns:tns="{TNS}">'
            f"<soap:Body>{body}</soap:Body></soap:Envelope>")


def fault(message: str, code: str = "soap:Client") -> Response:
    """soap:Client = erreur due à la requête ; soap:Server = erreur interne."""
    body = f"<soap:Fault><faultcode>{code}</faultcode><faultstring>{escape(message)}</faultstring></soap:Fault>"
    return Response(envelope(body), status_code=500, media_type=XML_TYPE)


def train_xml(t: dict) -> str:
    fields = [("id", "id"), ("numero", "numero"), ("type", "type"),
              ("gareDepart", "gare_depart"), ("gareArrivee", "gare_arrivee"),
              ("heureDepart", "heure_depart"), ("heureArrivee", "heure_arrivee"),
              ("retardMin", "retard_min"), ("quai", "quai"),
              ("placesDispo", "places_dispo"), ("prix", "prix")]
    inner = "".join(f"<tns:{x}>{escape(str(t[k]))}</tns:{x}>" for x, k in fields)
    return f"<tns:train>{inner}</tns:train>"


def text(op, name: str) -> str:
    value = op.findtext(f"tns:{name}", namespaces=NS)
    if value is None:
        raise ValueError(f"Élément <{name}> manquant")
    return value


def typed(op, name: str, cast, xsd: str):
    """Lit un élément et vérifie son type, comme l'impose le schéma XSD du WSDL."""
    try:
        return cast(text(op, name))
    except ValueError:
        raise ValueError(f"<{name}> doit être de type {xsd}")


# --- Opérations ---

def op_get_train(op) -> str:
    t = data.get_train(typed(op, "id", int, "xsd:int"))
    return f"<tns:GetTrainResponse>{train_xml(t)}</tns:GetTrainResponse>"


def op_pay_reservation(op) -> str:
    result = data.pay_reservation(typed(op, "reservationId", int, "xsd:int"),
                                  text(op, "numeroCarte"),
                                  typed(op, "montant", float, "xsd:double"))
    return ("<tns:PayReservationResponse>"
            f"<tns:reservationId>{result['reservation_id']}</tns:reservationId>"
            f"<tns:statut>{result['statut']}</tns:statut>"
            f"<tns:montant>{result['montant']}</tns:montant>"
            f"<tns:transactionId>{result['transaction_id']}</tns:transactionId>"
            "</tns:PayReservationResponse>")


OPERATIONS = {"GetTrainRequest": op_get_train, "PayReservationRequest": op_pay_reservation}


@app.get("/soap")
def wsdl():
    """Publie le contrat : http://localhost:8001/soap?wsdl"""
    return Response(WSDL, media_type=XML_TYPE)


@app.post("/soap")
async def soap_endpoint(request: Request):
    try:
        root = etree.fromstring(await request.body())
    except etree.XMLSyntaxError:
        return fault("XML mal formé")
    body = root.find("soap:Body", NS)
    if body is None or len(body) == 0:
        return fault("Enveloppe SOAP sans Body")

    op = body[0]
    handler = OPERATIONS.get(etree.QName(op).localname)
    if handler is None:
        return fault(f"Opération inconnue : {etree.QName(op).localname}")
    try:
        return Response(envelope(handler(op)), media_type=XML_TYPE)
    except data.BusinessError as e:
        return fault(e.message)
    except ValueError as e:
        return fault(str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="warning")
