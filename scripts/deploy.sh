#!/usr/bin/env bash
# Construieste imaginile proprii, genereaza secretele (o singura data) si face deploy la stack.
set -euo pipefail
cd "$(dirname "$0")/.."

STACK=${STACK_NAME:-dropin}

# 1. Swarm activ?
if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  echo ">> Initializez Docker Swarm"
  docker swarm init >/dev/null
fi

# 2. Secrete (generate aleator, nu se comit in git)
mkdir -p secrets
for s in app_db_password keycloak_db_password keycloak_admin_password sensor_client_secret; do
  if [ ! -s "secrets/$s.txt" ]; then
    openssl rand -hex 16 | tr -d '\n' > "secrets/$s.txt"
    echo ">> Secret generat: secrets/$s.txt"
  fi
done

# 3. Imaginile componentelor proprii
echo ">> Build imagini"
docker build -q -t dropin/slope-service:0.2 ./slope-service
docker build -q -t dropin/turnstile-simulator:0.2 ./turnstile-simulator

# 4. Hash-uri pentru config-uri (config-urile Swarm sunt imutabile)
hash() { shasum "$1" | cut -c1-10; }
export NGINX_CONF_HASH=$(hash gateway/nginx.conf)
export REALM_HASH=$(hash keycloak/dropin-realm.json)
export KC_ENTRYPOINT_HASH=$(hash keycloak/entrypoint.sh)

# 5. Deploy
echo ">> docker stack deploy $STACK"
docker stack deploy --resolve-image never --prune -c docker-stack.yml "$STACK"

echo
echo "Gata. Serviciile pornesc (Keycloak dureaza ~1 minut). Urmariti cu:"
echo "  docker stack services $STACK"
echo
echo "  API + Swagger:   http://localhost/api/docs"
echo "  Keycloak admin:  http://localhost/auth/admin   (admin / \$(cat secrets/keycloak_admin_password.txt))"
echo "  Adminer (DB):    http://localhost:8081         (server app-db, user dropin, parola din secrets/app_db_password.txt)"
