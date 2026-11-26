"""
DONNÉES ET LOGIQUE MÉTIER COMMUNES — scénario « Réservation de trains »

Les 4 services (SOAP, REST, GraphQL, gRPC) importent CE fichier.
Ils partagent donc exactement les mêmes données et les mêmes règles métier :
seule la façon de communiquer change. C'est ce qui rend la comparaison équitable.

Rôle de chaque technologie dans le scénario :
  - REST    : API publique pour les comparateurs (recherche de trains, réservation)
  - GraphQL : application mobile du voyageur (écrans qui choisissent leurs champs)
  - gRPC    : suivi du train en temps réel (streaming), comme un tableau d'affichage
  - SOAP    : la banque qui valide le paiement du billet

Requête commune aux 4, utilisée pour le benchmark : « donne-moi le train n°1 ».
"""
import random

# ---------------------------------------------------------------------------
# Données (en mémoire : pas de base de données, on se concentre sur la communication)
# ---------------------------------------------------------------------------

TRAINS = [
    {"id": 1, "numero": "6201", "type": "TGV",
     "gare_depart": "Paris Gare de Lyon", "gare_arrivee": "Lyon Part-Dieu",
     "heure_depart": "08:04", "heure_arrivee": "10:00",
     "retard_min": 5, "quai": "B", "places_dispo": 42, "prix": 59.0},
    {"id": 2, "numero": "6211", "type": "TGV",
     "gare_depart": "Paris Gare de Lyon", "gare_arrivee": "Lyon Part-Dieu",
     "heure_depart": "10:00", "heure_arrivee": "11:56",
     "retard_min": 0, "quai": "C", "places_dispo": 3, "prix": 79.0},
    {"id": 3, "numero": "8501", "type": "TGV",
     "gare_depart": "Paris Montparnasse", "gare_arrivee": "Bordeaux Saint-Jean",
     "heure_depart": "07:52", "heure_arrivee": "09:58",
     "retard_min": 12, "quai": "4", "places_dispo": 120, "prix": 65.0},
    {"id": 4, "numero": "886012", "type": "TER",
     "gare_depart": "Lyon Part-Dieu", "gare_arrivee": "Grenoble",
     "heure_depart": "09:15", "heure_arrivee": "10:40",
     "retard_min": 0, "quai": "K", "places_dispo": 80, "prix": 22.4},
    {"id": 5, "numero": "6101", "type": "TGV",
     "gare_depart": "Paris Gare de Lyon", "gare_arrivee": "Marseille Saint-Charles",
     "heure_depart": "06:07", "heure_arrivee": "09:22",
     "retard_min": 0, "quai": "A", "places_dispo": 0, "prix": 89.0},
]

# Gares desservies par chaque train (utilisées pour le suivi en temps réel gRPC)
ARRETS = {
    1: ["Paris Gare de Lyon", "Le Creusot TGV", "Mâcon-Loché TGV", "Lyon Part-Dieu"],
    2: ["Paris Gare de Lyon", "Lyon Part-Dieu"],
    3: ["Paris Montparnasse", "Saint-Pierre-des-Corps", "Poitiers", "Angoulême", "Bordeaux Saint-Jean"],
    4: ["Lyon Part-Dieu", "Bourgoin-Jallieu", "Grenoble"],
    5: ["Paris Gare de Lyon", "Avignon TGV", "Aix-en-Provence TGV", "Marseille Saint-Charles"],
}

# Deux réservations existent déjà au démarrage (en attente de paiement),
# pour que chaque service puisse être démontré seul (ex. : payer en SOAP).
RESERVATIONS = [
    {"id": 1, "train_id": 1, "passager": "Alice Martin", "prix": 59.0, "statut": "EN_ATTENTE"},
    {"id": 2, "train_id": 3, "passager": "Karim Benali", "prix": 65.0, "statut": "EN_ATTENTE"},
]


class BusinessError(Exception):
    """Erreur métier (train introuvable, train complet, paiement refusé...).

    Chaque technologie la traduit dans SON mécanisme d'erreur :
    REST -> code HTTP, GraphQL -> champ "errors", gRPC -> StatusCode, SOAP -> soap:Fault.
    `code` permet de choisir la bonne traduction.
    """
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code        # "NOT_FOUND", "CONFLICT", "INVALID"
        self.message = message


# ---------------------------------------------------------------------------
# Opérations métier
# ---------------------------------------------------------------------------

def get_train(train_id: int) -> dict:
    """REQUÊTE COMMUNE (benchmark) : un train à partir de son id."""
    for t in TRAINS:
        if t["id"] == train_id:
            return t
    raise BusinessError("NOT_FOUND", f"Train {train_id} introuvable")


def search_trains(depart: str | None = None, arrivee: str | None = None) -> list[dict]:
    """Recherche de trains par gare de départ et/ou d'arrivée (texte partiel, sans casse)."""
    result = TRAINS
    if depart:
        result = [t for t in result if depart.lower() in t["gare_depart"].lower()]
    if arrivee:
        result = [t for t in result if arrivee.lower() in t["gare_arrivee"].lower()]
    return result


def create_reservation(train_id: int, passager: str) -> dict:
    """Réserve une place : vérifie le train et les places, décrémente le stock."""
    train = get_train(train_id)                     # lève NOT_FOUND si besoin
    if not passager.strip():
        raise BusinessError("INVALID", "Le nom du passager est obligatoire")
    if train["places_dispo"] <= 0:
        raise BusinessError("CONFLICT", f"Le train {train['numero']} est complet")
    train["places_dispo"] -= 1
    reservation = {
        "id": max((r["id"] for r in RESERVATIONS), default=0) + 1,
        "train_id": train_id,
        "passager": passager,
        "prix": train["prix"],
        "statut": "EN_ATTENTE",                     # devient PAYEE après le paiement (SOAP)
    }
    RESERVATIONS.append(reservation)
    return reservation


def get_reservation(reservation_id: int) -> dict:
    for r in RESERVATIONS:
        if r["id"] == reservation_id:
            return r
    raise BusinessError("NOT_FOUND", f"Réservation {reservation_id} introuvable")


def list_reservations(passager: str) -> list[dict]:
    return [r for r in RESERVATIONS if r["passager"].lower() == passager.lower()]


def pay_reservation(reservation_id: int, numero_carte: str, montant: float) -> dict:
    """Paiement d'une réservation (rôle de la banque, exposé en SOAP).

    Règles (simulées, aucune vraie carte n'est utilisée) :
      - la réservation doit exister et ne pas être déjà payée
      - le montant doit correspondre au prix du billet
      - la carte doit avoir 16 chiffres ; une carte se terminant par 0000 est refusée
    """
    r = get_reservation(reservation_id)
    if r["statut"] == "PAYEE":
        raise BusinessError("CONFLICT", "Réservation déjà payée")
    if round(montant, 2) != round(r["prix"], 2):
        raise BusinessError("INVALID", f"Montant incorrect : attendu {r['prix']:.2f} €")
    carte = numero_carte.replace(" ", "")
    if len(carte) != 16 or not carte.isdigit():
        raise BusinessError("INVALID", "Numéro de carte invalide (16 chiffres attendus)")
    if carte.endswith("0000"):
        raise BusinessError("CONFLICT", "Paiement refusé par la banque")
    r["statut"] = "PAYEE"
    return {
        "reservation_id": r["id"],
        "statut": "ACCEPTE",
        "montant": r["prix"],
        "transaction_id": f"TX-{r['id']:05d}-{random.randint(1000, 9999)}",
    }


def simulate_trip(train_id: int, seed: int | None = None):
    """Simule le trajet d'un train, gare par gare (utilisé par le streaming gRPC).

    Générateur : renvoie une position à chaque étape. Le retard évolue au hasard
    pour imiter un vrai tableau d'affichage.
    """
    train = get_train(train_id)
    rng = random.Random(seed)
    arrets = ARRETS[train_id]
    retard = train["retard_min"]
    for i, gare in enumerate(arrets):
        retard = max(0, retard + rng.choice([-2, -1, 0, 0, 1, 2, 3]))
        yield {
            "train_id": train_id,
            "numero": train["numero"],
            "gare_actuelle": gare,
            "prochaine_gare": arrets[i + 1] if i + 1 < len(arrets) else "",
            "retard_min": retard,
            "progression": round(100 * i / (len(arrets) - 1)),
            "statut": "ARRIVE" if i == len(arrets) - 1 else ("DEPART" if i == 0 else "EN_ROUTE"),
        }
