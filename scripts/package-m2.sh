#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=${1:-M2_341C5_Birsan_Alexandru-Vlad}
rm -f "../$NAME.zip"
zip -rq "../$NAME.zip" . -x '.git/*' 'secrets/*' '*/__pycache__/*' '*.pyc' '.DS_Store' '*/.DS_Store'
echo "Zip ready: $(cd .. && pwd)/$NAME.zip"
