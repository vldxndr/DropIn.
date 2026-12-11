#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."

# turn on swarm if needed
if [ "$(docker info --format '{{.Swarm.LocalNodeState}}')" != "active" ]; then
  docker swarm init
fi

# random passwords, only made the first time
mkdir -p secrets
for s in app_db_password keycloak_db_password keycloak_admin_password sensor_client_secret; do
  if [ ! -s "secrets/$s.txt" ]; then
    openssl rand -hex 16 | tr -d '\n' > "secrets/$s.txt"
  fi
done

docker build -t dropin/slope-service ./slope-service
docker build -t dropin/turnstile-simulator ./turnstile-simulator
docker stack deploy --resolve-image never -c docker-stack.yml dropin
