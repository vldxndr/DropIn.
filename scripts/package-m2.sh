#!/usr/bin/env bash
# Creeaza arhiva pentru Moodle: M2_<Grupa>_<Nume>_<Prenume>.zip (fara secrete si fara .git)
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=${1:-M2_341C5_Birsan_Alexandru-Vlad}
rm -f "../$NAME.zip"
zip -rq "../$NAME.zip" . -x '.git/*' 'secrets/*' '*/__pycache__/*' '*.pyc' '.DS_Store' '*/.DS_Store'
echo "Arhiva creata: $(cd .. && pwd)/$NAME.zip"
