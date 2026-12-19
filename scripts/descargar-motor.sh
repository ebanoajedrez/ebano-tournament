#!/usr/bin/env bash
# Descarga el motor de emparejamiento bbpPairings v6.0.0 (Apache-2.0) a bin/.
set -e
cd "$(dirname "$0")/.."
mkdir -p bin
BASE="https://github.com/BieremaBoyzProgramming/bbpPairings/releases/download/v6.0.0"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
if [ "$(uname -s)" = "Darwin" ]; then
  echo "macOS: descarga el binario para tu arquitectura desde $BASE y colócalo en bin/bbpPairings"; exit 1
fi
if [ "$(uname -s)" = "Linux" ]; then
  curl -sL -o "$TMP/engine.tgz" "$BASE/bbpPairings-v6.0.0-x86_64-pc-linux.tar.gz"
  tar xzf "$TMP/engine.tgz" -C "$TMP"
  cp "$(find "$TMP" -name bbpPairings.exe | head -1)" bin/bbpPairings
  chmod +x bin/bbpPairings
else
  curl -sL -o "$TMP/engine.zip" "$BASE/bbpPairings-v6.0.0-x86_64-pc-windows.zip"
  mkdir -p "$TMP/win" && unzip -oq "$TMP/engine.zip" -d "$TMP/win"
  cp "$(find "$TMP/win" -name bbpPairings.exe | head -1)" bin/bbpPairings.exe
fi
echo "Motor descargado en bin/."
