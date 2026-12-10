#!/bin/bash
# Keycloak nu stie sa citeasca singur Docker secrets (*_FILE), asa ca le exportam
# in variabile de mediu inainte de pornire. Parolele nu apar deci in docker-stack.yml.
set -e
export KC_DB_PASSWORD="$(cat /run/secrets/keycloak_db_password)"
export KC_BOOTSTRAP_ADMIN_PASSWORD="$(cat /run/secrets/keycloak_admin_password)"
# folosit ca placeholder ${SENSOR_CLIENT_SECRET} in dropin-realm.json
export SENSOR_CLIENT_SECRET="$(cat /run/secrets/sensor_client_secret)"
exec /opt/keycloak/bin/kc.sh start-dev --import-realm
