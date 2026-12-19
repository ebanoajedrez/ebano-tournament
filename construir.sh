#!/usr/bin/env bash
# Construye el ejecutable (carpeta dist/EbanoTournament) con PyInstaller.
set -e
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  uv venv --python python3 .venv
  uv pip install --python .venv/bin/python -e . pyinstaller
fi
if [ ! -f bin/bbpPairings ] && [ ! -f bin/bbpPairings.exe ]; then
  bash scripts/descargar-motor.sh
fi
.venv/bin/python -m PyInstaller --noconfirm EbanoTournament.spec
echo "Listo: dist/EbanoTournament/"
