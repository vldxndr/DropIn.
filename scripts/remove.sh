#!/usr/bin/env bash
set -euo pipefail
STACK=${STACK_NAME:-dropin}
docker stack rm "$STACK"
if [ "${1:-}" = "--volumes" ]; then
  echo ">> Waiting for containers to stop..."
  while [ -n "$(docker ps -q --filter label=com.docker.stack.namespace=$STACK)" ]; do sleep 2; done
  docker volume rm "${STACK}_app-db-data" "${STACK}_keycloak-db-data" 2>/dev/null || true
fi
