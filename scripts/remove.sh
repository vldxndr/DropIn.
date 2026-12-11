#!/bin/bash
docker stack rm dropin
if [ "$1" = "--volumes" ]; then
  # wait for the containers to stop before deleting the data
  sleep 20
  docker volume rm dropin_app-db-data dropin_keycloak-db-data
fi
