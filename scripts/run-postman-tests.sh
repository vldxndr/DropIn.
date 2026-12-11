#!/bin/bash
cd "$(dirname "$0")/.."
npx newman run tests/postman/DropIn.postman_collection.json
