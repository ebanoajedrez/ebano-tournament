#!/usr/bin/env bash
# Construye una AppImage de ÉbanoTournament a partir de dist/EbanoTournament.
# Resultado: dist/EbanoTournament-<versión>-x86_64.AppImage
set -e
cd "$(dirname "$0")/.."

VERSION="$(grep -m1 '^version' pyproject.toml | sed -E 's/.*"([^"]+)".*/\1/')"
APP="dist/EbanoTournament"
if [ ! -x "$APP/EbanoTournament" ]; then
  echo "No existe $APP/EbanoTournament. Ejecuta primero: ./construir.sh"
  exit 1
fi

BUILD="build/AppDir"
rm -rf "$BUILD"
mkdir -p "$BUILD/usr/app"
cp -r "$APP/." "$BUILD/usr/app/"
cp etournament/static/icono-256.png "$BUILD/ebano-tournament.png"
cp etournament/static/icono-256.png "$BUILD/.DirIcon"

cat > "$BUILD/EbanoTournament.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=ÉbanoTournament
Comment=Arbitraje de torneos de ajedrez: suizo FIDE, liga, QR y clasificaciones
Exec=EbanoTournament
Icon=ebano-tournament
Terminal=false
Categories=Game;BoardGame;
StartupWMClass=EbanoTournament
EOF

cat > "$BUILD/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/app/EbanoTournament" "$@"
EOF
chmod +x "$BUILD/AppRun"

TOOLS="${XDG_CACHE_HOME:-$HOME/.cache}/ebano-appimage"
AIT="$TOOLS/appimagetool-x86_64.AppImage"
if [ ! -x "$AIT" ]; then
  mkdir -p "$TOOLS"
  echo "Descargando appimagetool…"
  curl -sL -o "$AIT" "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
  chmod +x "$AIT"
fi

OUT="dist/EbanoTournament-${VERSION}-x86_64.AppImage"
echo "Construyendo $OUT …"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$AIT" --no-appstream "$BUILD" "$OUT" 2>&1 | tail -4
chmod +x "$OUT"
echo "Listo: $OUT ($(du -h "$OUT" | cut -f1))"
