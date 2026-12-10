#!/usr/bin/env bash
# Ruleaza colectia Postman pe stack-ul pornit (necesita Postman CLI sau newman).
set -euo pipefail
cd "$(dirname "$0")/.."
COLLECTION=tests/postman/DropIn.postman_collection.json
if command -v postman >/dev/null; then
  postman collection run "$COLLECTION"
elif [ -x "$HOME/.local/bin/postman" ]; then
  "$HOME/.local/bin/postman" collection run "$COLLECTION"
else
  npx --yes newman run "$COLLECTION"
fi
