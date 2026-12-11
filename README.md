# DropIn.

Ski resort status app: slopes, lifts, weather and how crowded each resort is.

SCD 2026-2027, Birsan Alexandru-Vlad, 341C5, Milestone 2

## Services

- `slope-service` (mine, FastAPI + SQLAlchemy, 3 replicas): the REST API
- `turnstile-simulator` (mine, Python, 2 replicas): fake turnstiles that send people in/out events
- `gateway`: Nginx, the only exposed port (80)
- `keycloak` + `keycloak-db`: login (OAuth2 / OpenID Connect)
- `app-db`: Postgres for the app
- `adminer`: web UI for the database on port 8081

## Run

```bash
./scripts/deploy.sh
docker stack services dropin
```

Keycloak needs about a minute to start. To stop everything run `./scripts/remove.sh`
(add `--volumes` to also delete the data). After changing `nginx.conf` or the realm file,
run `remove.sh` first, because Swarm configs can't be updated in place.

- API docs: http://localhost/api/docs
- Keycloak admin: http://localhost/auth/admin (user `admin`, password in `secrets/keycloak_admin_password.txt`)
- Adminer: http://localhost:8081

Demo users: `skier1/skier1`, `dispatcher1/dispatcher1`, `admin1/admin1`.

## Concurrency

- Turnstile events: the counter is updated with `current_occupancy = current_occupancy + x` in SQL,
  so two replicas can't overwrite each other. `event_id` is unique, so a retried event is only counted once.
- Slope/lift updates: optimistic locking with a `version` column. If you send an old version you get 409.

## Tests

```bash
./scripts/run-unit-tests.sh
./scripts/run-postman-tests.sh
python3 tests/concurrency/concurrent_ingest.py
```

## AI use

This project was written with the help of Claude (Anthropic). Claude generated most of the code
(slope-service, turnstile-simulator), the tests, the Postman collection, the Docker / Swarm /
Nginx / Keycloak configuration and the scripts. I chose the topic and the architecture,
went through the code, simplified it and tested it.
