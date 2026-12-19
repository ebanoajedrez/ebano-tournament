#!/usr/bin/env bash
# Arranca ÉbanoTournament en modo desarrollo (crea el entorno la primera vez).
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  uv venv --python python3 .venv
  uv pip install --python .venv/bin/python -e .
fi
if [ ! -f bin/bbpPairings ] && [ ! -f bin/bbpPairings.exe ]; then
  bash scripts/descargar-motor.sh
fi
exec .venv/bin/python -m etournament "$@"
