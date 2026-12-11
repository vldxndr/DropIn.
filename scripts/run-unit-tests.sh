#!/bin/bash
cd "$(dirname "$0")/../slope-service"
docker build --build-arg INSTALL_DEV=true -t dropin/slope-service:test .
docker run --rm dropin/slope-service:test pytest
