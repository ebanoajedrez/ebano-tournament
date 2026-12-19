#!/usr/bin/env bash
# Arranca ÉbanoTournament en modo desarrollo (crea el entorno la primera vez).
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  # --system-site-packages permite usar PyGObject/WebKit del sistema para la ventana propia
  uv venv --python python3 --system-site-packages .venv
  uv pip install --python .venv/bin/python -e ".[escritorio]"
fi
if [ ! -f bin/bbpPairings ] && [ ! -f bin/bbpPairings.exe ]; then
  bash scripts/descargar-motor.sh
fi
exec .venv/bin/python -m etournament "$@"
