# Réservation de trains : SOAP vs REST vs GraphQL vs gRPC

Projet du module *Système d'information automatisé : web services* (ENSIIE).

Un système de réservation de trains où **chaque technologie joue le rôle où elle est la plus pertinente** :

| Techno | Port | Rôle dans le scénario | Requête spécifique | Contrat | Format |
|---|---|---|---|---|---|
| **REST** | 8002 | API publique pour les comparateurs | Recherche de trains, réservation | OpenAPI (généré) | JSON |
| **GraphQL** | 8003 | Application mobile du voyageur | Écrans qui choisissent leurs champs | Schéma GraphQL | JSON |
| **gRPC** | 50051 | Suivi en temps réel | Position du train en streaming | `trains.proto` | Protobuf (binaire) |
| **SOAP** | 8001 | La banque | Paiement du billet | `trains.wsdl` | XML |

Les 4 services exposent aussi **la même requête commune**, « donne-moi le train n°1 ». Elle sert au **benchmark**, pour les comparer à besoin identique.

Les 4 services partagent les mêmes données et règles métier (`common/data.py`) : seule la communication change.

## Installation (une fois)

Sous Windows (PowerShell), depuis le dossier du projet, avec un **Python 3.10 à 3.12 classique** (pas celui de MSYS2) :

```powershell
python -m venv venv_trains
.\venv_trains\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Sous Linux/macOS : `source venv_trains/bin/activate` à la place de la 2e ligne.

Le code gRPC (`trains_pb2.py`, `trains_pb2_grpc.py`) est généré à partir du `.proto`. Après une modification du `.proto`, ou en cas d'erreur de version Protobuf, regénérez-le :

```powershell
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. grpc_service/trains.proto
```

## Lancer

**Terminal 1 : les 4 serveurs** (dans un seul processus, ils partagent donc les mêmes données)
```powershell
python run_all.py
```

**Terminal 2 : les démos** (activer d'abord `venv_trains`)
```powershell
python -m rest_service.client       # REST
python -m graphql_service.client    # GraphQL
python -m grpc_service.client       # gRPC (streaming)
python -m soap_service.client       # SOAP (enveloppes XML)
python demo_parcours.py             # parcours complet : les 4 technos ensemble
python benchmark.py                 # comparaison taille + latence -> benchmark_results.csv
```

Chaque serveur peut aussi être lancé seul : `python -m rest_service.server`, etc.

**Dans le navigateur :**
- http://localhost:8002/docs : **Swagger** (REST)
- http://localhost:8003/graphql : **GraphiQL** (GraphQL)
- http://localhost:8001/soap?wsdl : le **WSDL** (SOAP)

Le paiement SOAP de la réservation n°1 ne marche qu'une fois (ensuite : « déjà payée »). Relancez `run_all.py` pour remettre les données à zéro.

## Le parcours complet (`demo_parcours.py`)

1. **REST** : le comparateur cherche les trains Paris → Lyon
2. **GraphQL** : le voyageur réserve depuis l'appli mobile
3. **SOAP** : la banque valide le paiement
4. **REST** : la réservation est bien `PAYEE`
5. **gRPC** : le voyageur suit son train en temps réel

C'est le message clé du projet : dans un vrai système, on ne choisit pas *une* technologie, on combine chacune là où elle est la meilleure.

## Un même problème, 4 façons de gérer les erreurs

| Erreur métier | REST | GraphQL | gRPC | SOAP |
|---|---|---|---|---|
| Train introuvable | HTTP **404** | HTTP 200 + champ `errors` | `NOT_FOUND` | `soap:Fault` (HTTP 500) |
| Train complet / paiement refusé | HTTP **409** | HTTP 200 + `errors` (code `CONFLICT`) | `FAILED_PRECONDITION` | `soap:Fault` |
| Donnée mal typée | HTTP **422** (validation Pydantic) | rejet par le schéma avant exécution | impossible à construire (typage Protobuf) | `soap:Fault` (type XSD) |

## Exemple de résultats du benchmark

Requête commune « obtenir le train n°1 », 1000 appels, en local. Les 4 réponses contiennent les mêmes 11 champs :

| Technologie | Requête (octets) | Réponse (octets) | Latence moyenne (ms) |
|---|---|---|---|
| SOAP (XML) | 244 | 620 | 1,19 |
| REST (JSON) | 0 (GET) | 207 | 1,37 |
| GraphQL (JSON) | 128 | 220 | 3,47 |
| gRPC (Protobuf) | 2 | 79 | 0,47 |

**Interprétation :**
- **Taille.** Pour la même donnée, SOAP est **~8 fois plus lourd** que gRPC : enveloppe, balises ouvrantes et fermantes, namespaces. JSON est intermédiaire. Protobuf est le plus compact, car il envoie des numéros de champ au lieu de noms. Ce classement ne dépend pas de la machine.
- **gRPC est le plus rapide** : sérialisation binaire et connexion HTTP/2 persistante.
- **GraphQL est le plus lent.** À chaque appel, le serveur analyse le texte de la requête, la valide contre le schéma, puis résout chaque champ. C'est le prix de la flexibilité. En échange, il permet de demander **moins** de données : l'écran mobile (4 champs) ne pèse que 83 octets contre 220.
- **Limite de la mesure.** Notre serveur SOAP est minimal (XML assemblé directement), alors que FastAPI valide chaque réponse REST avec Pydantic. En local, sans réseau, la latence mesure surtout le coût du framework. Sur un vrai réseau, la taille des messages pèserait davantage et désavantagerait SOAP.
- Les chiffres varient selon la machine : **relancez le benchmark** et utilisez vos propres résultats.

## Choix techniques

- **Python pour tout** : seule la technologie de communication varie, ce qui rend la comparaison équitable.
- **SOAP en « contract-first »** : le WSDL est écrit à la main, puis implémenté (comme le TP `Addition.wsdl`). La bibliothèque serveur SOAP de Python (spyne) ne fonctionne plus avec Python 3.12+, donc le serveur traite le XML avec `lxml`. Le client `zeep` génère ses appels à partir du WSDL, ce qui prouve que le contrat est valide.
- **Données en mémoire** pour se concentrer sur la communication. `run_all.py` fait tourner les 4 serveurs dans un même processus pour qu'ils partagent l'état, comme avec une base de données commune.
- **Paiement simulé** : aucun vrai numéro de carte. Une carte finissant par `0000` est refusée pour la démo.

## Structure

```
API/
├── common/data.py              données + règles métier partagées
├── rest_service/               REST  : server.py, client.py
├── graphql_service/            GraphQL : server.py, client.py
├── grpc_service/               gRPC  : trains.proto, trains_pb2*.py (générés), server.py, client.py
├── soap_service/               SOAP  : trains.wsdl, server.py, client.py
├── run_all.py                  lance les 4 serveurs
├── demo_parcours.py            parcours complet (les 4 technos ensemble)
├── benchmark.py                comparaison taille + latence
└── requirements.txt
```
