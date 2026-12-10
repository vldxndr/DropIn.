# DropIn. – explicatii pas cu pas (pentru prezentarea M2)

## 1. Cum circula un request

1. Clientul cere un token de la Keycloak: `POST /auth/realms/dropin/protocol/openid-connect/token`
   (prin gateway). Keycloak verifica user/parola si intoarce un **JWT semnat RS256**.
2. Clientul apeleaza API-ul cu `Authorization: Bearer <jwt>`. Nginx (gateway) trimite request-ul
   catre `slope-service:8000`. Acest nume e un **VIP Swarm**, care distribuie cererile pe cele 3 replici.
   Header-ul de raspuns `X-Served-By` arata ce replica a raspuns.
3. Replica verifica token-ul **local**: descarca o data cheia publica a realm-ului (JWKS de la
   `http://keycloak:8080/auth/.../certs`), o tine in cache si verifica semnatura, `exp` si `iss`.
   Nu se face un apel la Keycloak la fiecare request, deci serviciul scaleaza usor.
4. Din claim-uri (`sub`, `preferred_username`, `email`, `realm_access.roles`) se creeaza sau se actualizeaza
   **automat** profilul local din tabela `users` (cerinta „management-ul rolurilor”).
5. Rolul local este cel mai puternic rol din token (`admin` > `dispatcher` > `skier`). Rolurile
   se administreaza in Keycloak, iar aplicatia doar le sincronizeaza la fiecare request.

Cod: `slope-service/app/auth.py`.

## 2. Cele 3 module obligatorii

| Modul | Unde | Ce arat la demo |
|---|---|---|
| Autentificare (SSO, OAuth2/OIDC) | Keycloak + `auth.py` | login in Postman / Swagger, 401 fara token |
| Profil utilizator / roluri | `auth.provision_user`, `routers/users.py` | `GET /users/me` creeaza profilul; 403 cand skier-ul cere `/users`; schimb rolul in consola Keycloak, iar la urmatorul request rolul local e actualizat |
| Baza de date + ORM | `models.py` (SQLAlchemy), Postgres `app-db` | Adminer pe :8081, tabelele `users`, `resorts`, `slopes`, `lifts`, `weather_readings`, `occupancy_events`, `user_favorites` |

## 3. Cazurile netriviale de concurenta (componenta replicata `slope-service`)

### a) Contorul de afluenta (`POST /resorts/{id}/occupancy`)
- Problema: N senzori trimit simultan, iar cererile ajung pe replici diferite. Varianta naiva
  „citesc 100 → adun 1 → scriu 101” in Python pierde actualizari (lost update).
- Solutie: un `UPDATE resorts SET current_occupancy = current_occupancy + :delta` **atomic** in SQL.
  Postgres blocheaza randul pe durata tranzactiei, deci scrierile se serializeaza.
- **Idempotenta**: senzorii fac retry, iar acelasi eveniment poate ajunge de doua ori, pe replici diferite.
  `occupancy_events.event_id` e `UNIQUE`. Inserarea evenimentului si update-ul contorului sunt in
  aceeasi tranzactie. La duplicat, INSERT-ul da `IntegrityError`, se face rollback si raspunsul e 200 `duplicate=true`.
- Dovada: `tests/concurrency/concurrent_ingest.py` trimite 250 de request-uri (200 unice + 50 duplicate)
  pe 32 de thread-uri. Contorul creste exact cu 200, iar toate cele 3 replici raspund.

### b) Doi dispeceri modifica aceeasi partie (`POST /resorts/{id}/status`)
- **Optimistic locking**: `slopes.version` si `lifts.version` (`version_id_col` in SQLAlchemy).
- Clientul trimite `expected_version`. Daca nu corespunde, raspunsul e **409 Conflict**.
- Chiar daca doua request-uri trec simultan de verificare, SQLAlchemy face
  `UPDATE ... WHERE id=? AND version=?`. Al doilea UPDATE afecteaza 0 randuri, se ridica `StaleDataError` si raspunsul e 409.
- Tranzactia este **totul sau nimic**: daca o partie din request e in conflict, nu se aplica nimic.

### c) Primul login in paralel
- Doua request-uri ale aceluiasi user nou, pe replici diferite, incearca amandoua INSERT in `users`.
  `keycloak_id` e UNIQUE, asa ca al doilea primeste `IntegrityError` si citeste randul existent.

### d) Pornirea simultana a replicilor
- Fiecare replica (si fiecare worker uvicorn) incearca la start sa creeze tabelele si datele demo.
  Un **advisory lock Postgres** (`pg_advisory_xact_lock`) lasa o singura replica sa faca asta.
  Datele demo se insereaza doar daca tabela e goala.

## 4. Reguli obligatorii – unde sunt respectate

| Regula | Cum |
|---|---|
| 1. SSO | Keycloak, OAuth2/OpenID Connect, JWT RS256 |
| 2. Roluri | realm roles `skier`, `dispatcher`, `admin`, `sensor`; profil creat automat |
| 3. DB + ORM | PostgreSQL + SQLAlchemy 2 |
| 4. Out-of-the-box | `./scripts/deploy.sh`; realm importat automat, date demo pentru 4 statiuni |
| 5. Dockerfile | `slope-service/Dockerfile`, `turnstile-simulator/Dockerfile` |
| 6. ≥5 componente, ≥2 proprii, 1 replicata | 7 componente; proprii: slope-service (x3), turnstile-simulator (x2) |
| 7. Stack Swarm | `docker-stack.yml` |
| 8. DNS Docker din env | `DB_HOST=app-db`, `KEYCLOAK_INTERNAL_URL=http://keycloak:8080/auth`, `API_URL=http://gateway/...`; nimic hardcodat |
| 9. Retele | 5 retele overlay. Simulatorul nu vede direct nici API-ul, nici DB-ul; gateway-ul nu vede DB-ul. Retelele DB sunt `internal` |
| 10. Teste | pytest pe functionalitati + Postman + test de concurenta |

Securitate in plus: parolele sunt **Docker secrets** (generate aleator de `deploy.sh`, nu sunt in git).
Containerele proprii ruleaza ca user neprivilegiat. Datele de intrare sunt validate cu Pydantic (422).

## 5. Script de demo (~5 minute)

1. `docker stack services dropin`: 7 servicii, `slope-service 3/3`.
2. Swagger `http://localhost/api/docs`: `GET /resorts` (public).
3. Postman: login `skier1`, `GET /users/me` (profil creat automat), apoi `POST /status`, care da 403.
4. Login `dispatcher1`: `POST /status` da 200, iar acelasi request repetat (versiune veche) da 409.
5. `docker service logs -f dropin_turnstile-simulator`: evenimente, retry-uri, replici diferite.
6. Testul de concurenta: rezultatul OK.
7. Adminer: tabelele `users` / `occupancy_events`.
8. Rezilienta: `docker rm -f <container slope-service>`. API-ul raspunde in continuare, iar Swarm reporneste replica.
9. (bonus) In consola Keycloak dai rolul `dispatcher` lui `skier1`; dupa un login nou, `/users/me` arata `dispatcher`.

## 6. Ce urmeaza in M3
- FA1: Grafana conectat la Postgres (dashboard-uri afluenta / meteo / stare).
- FA2: RabbitMQ + Notification Worker (Celery). `slope-service` publica evenimente la schimbari
  (partie favorita deschisa, vreme periculoasa), iar worker-ul trimite notificari abonatilor.
