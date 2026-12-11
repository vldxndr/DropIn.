#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../slope-service"
docker build -q --build-arg INSTALL_DEV=true -t dropin/slope-service:test . >/dev/null
docker run --rm dropin/slope-service:test pytest "$@"
