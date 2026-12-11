#!/bin/bash
set -e
# keycloak can't read docker secrets, so we load them into env vars
export KC_DB_PASSWORD="$(cat /run/secrets/keycloak_db_password)"
export KC_BOOTSTRAP_ADMIN_PASSWORD="$(cat /run/secrets/keycloak_admin_password)"
# the realm json reads this as the sensor client secret
export SENSOR_CLIENT_SECRET="$(cat /run/secrets/sensor_client_secret)"
exec /opt/keycloak/bin/kc.sh start-dev --import-realm
