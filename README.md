# DropIn.

Platforma de monitorizare a starii partiilor de schi: statiuni, partii, instalatii pe cablu,
meteo / strat de zapada si afluenta in timp real.

Proiect SCD 2026-2027 – Birsan Alexandru-Vlad, 341C5 – **Milestone 2**

## Arhitectura (stack Docker Swarm)

```
                    :80                         auth-net
 client / Postman ──────► gateway (Nginx) ─────────────────► keycloak ──► keycloak-db
                             │   ▲                              ▲    keycloak-db-net
                     api-net │   │ edge-net                     │ JWKS (auth-net)
                             ▼   │                              │
                 slope-service x3 (FastAPI) ────────────────────┘
                             │  app-db-net
                             ▼
                          app-db (Postgres) ◄── adminer (:8081)

 turnstile-simulator x2 ──► gateway (edge-net), cu token client_credentials
```

| Componenta | Tip | Tehnologie | Replici |
|---|---|---|---|
| `slope-service` | **proprie** | Python FastAPI + SQLAlchemy | **3** |
| `turnstile-simulator` | **proprie** | Python (senzori turnicheti) | 2 |
| `gateway` | open-source | Nginx | 1 |
| `keycloak` | open-source | Keycloak 26 (OAuth2 / OIDC, SSO) | 1 |
| `keycloak-db` | open-source | PostgreSQL 16 | 1 |
| `app-db` | open-source | PostgreSQL 16 | 1 |
| `adminer` | open-source | Adminer (administrare DB) | 1 |

Functionalitatile avansate (Grafana – FA1, RabbitMQ + Notification Worker – FA2) vin in Milestone 3.

## Pornire

Cerinte: Docker cu Swarm (scriptul face `docker swarm init` daca e nevoie).

```bash
./scripts/deploy.sh          # build imagini, genereaza secrete, docker stack deploy
docker stack services dropin # asteptati ca toate sa fie N/N (Keycloak ~1 min)
./scripts/remove.sh          # opreste stack-ul (--volumes sterge si datele)
```

| URL | Ce este |
|---|---|
| http://localhost/api/docs | Swagger UI (API-ul) |
| http://localhost/auth/admin | Consola Keycloak (`admin` / `secrets/keycloak_admin_password.txt`) |
| http://localhost:8081 | Adminer (server `app-db`, user `dropin`, parola in `secrets/app_db_password.txt`) |

### Utilizatori demo (realm `dropin`)

| User / parola | Roluri | Poate |
|---|---|---|
| `skier1` / `skier1` | skier | vede statiuni, meteo; favorite |
| `dispatcher1` / `dispatcher1` | skier, dispatcher | + actualizeaza partii/instalatii, meteo, afluenta |
| `admin1` / `admin1` | skier, admin | + lista utilizatorilor |
| client `turnstile-sensor` | sensor | ingestie afluenta (client_credentials) |

Obtinere token:

```bash
TOKEN=$(curl -s -d grant_type=password -d client_id=dropin-app \
  -d username=dispatcher1 -d password=dispatcher1 \
  http://localhost/auth/realms/dropin/protocol/openid-connect/token | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -H "Authorization: Bearer $TOKEN" http://localhost/api/v1/users/me
```

## API (`/api/v1`)

| Metoda | Ruta | Acces | Descriere |
|---|---|---|---|
| GET | `/resorts` | public | Lista statiunilor + sumar partii/instalatii |
| GET | `/resorts/{id}` | public | Detalii: partii, instalatii, versiuni |
| GET | `/resorts/{id}/weather` | public | Meteo curent + istoric, strat de zapada |
| POST | `/resorts/{id}/weather` | dispatcher, admin | Citire meteo validata |
| POST | `/resorts/{id}/status` | dispatcher, admin | Deschide/inchide partii, stare instalatii (optimistic locking, 409 la conflict) |
| POST | `/resorts/{id}/occupancy` | sensor, dispatcher, admin | Eveniment turnichet (idempotent dupa `event_id`) |
| GET | `/users/me` | autentificat | Profilul propriu (creat automat din token) |
| PUT / DELETE | `/users/me/favorites/{id}` | autentificat | Statiuni favorite |
| GET | `/users` | admin | Toti utilizatorii |

## Teste

Organizate pe functionalitati:

```
slope-service/tests/auth/        modul autentificare (JWT: semnatura, expirare, issuer)
slope-service/tests/profile/     profil utilizator + roluri (creare automata, sincronizare roluri)
slope-service/tests/resorts/     baza de date: statiuni, meteo, stare + optimistic locking
slope-service/tests/occupancy/   ingestie turnicheti: idempotenta, contor
tests/postman/                   colectie Postman end-to-end pe stack-ul pornit
tests/concurrency/               test de concurenta pe cele 3 replici
```

```bash
./scripts/run-unit-tests.sh                 # unit tests (pytest, in container) - 36 teste
./scripts/run-postman-tests.sh              # Postman pe stack (Postman CLI sau newman)
docker service scale dropin_turnstile-simulator=0
python3 tests/concurrency/concurrent_ingest.py   # 250 request-uri paralele pe 3 replici
docker service scale dropin_turnstile-simulator=2
```

Detalii despre design si deciziile de concurenta: [docs/EXPLICATII.md](docs/EXPLICATII.md).
