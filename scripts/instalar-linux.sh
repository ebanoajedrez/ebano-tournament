#!/usr/bin/env bash
# Instala ÉbanoTournament para el usuario en Linux (menú de aplicaciones + lanzador).
# Antes hay que tener construida la carpeta dist/EbanoTournament (con ./construir.sh).
set -e
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
ORIGEN="$RAIZ/dist/EbanoTournament"
DESTINO="$HOME/.local/opt/EbanoTournament"
ICONO="$HOME/.local/share/icons/hicolor/256x256/apps/ebano-tournament.png"
DESKTOP="$HOME/.local/share/applications/ebano-tournament.desktop"

if [ ! -x "$ORIGEN/EbanoTournament" ]; then
  echo "No existe $ORIGEN/EbanoTournament. Ejecuta primero: ./construir.sh"
  exit 1
fi

mkdir -p "$(dirname "$DESTINO")" "$(dirname "$ICONO")" "$(dirname "$DESKTOP")"
rm -rf "$DESTINO"
cp -r "$ORIGEN" "$DESTINO"
cp "$RAIZ/etournament/static/icono-256.png" "$ICONO"

cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=ÉbanoTournament
Comment=Arbitraje de torneos de ajedrez: suizo FIDE, liga, QR y clasificaciones
Exec=$DESTINO/EbanoTournament
Icon=$ICONO
Terminal=false
Categories=Game;BoardGame;
StartupNotify=true
EOF
chmod +x "$DESTINO/EbanoTournament"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true
echo "Instalado. Busca «ÉbanoTournament» en el menú de aplicaciones."
echo "Para desinstalar: rm -rf \"$DESTINO\" \"$DESKTOP\" \"$ICONO\""
