# Instalación

## Usar la aplicación sin instalar nada (modo desarrollo)
Requisitos: Python 3.11+ y `uv` (Linux/macOS) o Python + pip (Windows).

```bash
cd EbanoTournament
./arrancar.sh          # Linux: crea .venv, instala y descarga el motor si falta
```

En Windows, desde PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\pip install -e .
# copia bin\bbpPairings.exe (se descarga del release v6.0.0 de bbpPairings)
.venv\Scripts\python -m etournament
```

Se abre la **ventana propia** de la aplicación (o el navegador si no hay ventana disponible).
Opciones: `--port 9000`, `--navegador` (abrir en el navegador normal), `--no-browser` (solo servidor),
`--host 127.0.0.1` (solo este equipo) o `0.0.0.0` (por defecto: también para los móviles de la Wi-Fi).

### Ventana propia
La app intenta abrir una ventana sin barra de direcciones, en este orden:
1. **pywebview** (`pip install pywebview`; en Linux necesita PyGObject + WebKit2GTK, ya presentes en
   Ubuntu/Fedora/Arch/CachyOS de escritorio; `./arrancar.sh` crea el entorno con `--system-site-packages`
   para que los encuentre). En Windows usa **Edge WebView2**, incluido en Windows 10/11.
2. **Chromium / Chrome / Edge / Brave en modo aplicación** (`--app=`): ventana con título e icono,
   sin pestañas ni barra de direcciones.
3. El **navegador normal**.

Al cerrar la ventana se cierra la aplicación (y el servidor local). Los QR de la red local y el
enlace público siguen funcionando igual mientras la ventana esté abierta.

## Aspecto: modo oscuro y colores
En la cabecera de cualquier página (admin y públicas) hay dos controles:
- **Color**: Verde, Azul, Vino o Grafito (cambia acentos, botones y cabecera del torneo).
- **Modo**: botón ☀️/🌙 para alternar claro y oscuro.
La elección se guarda en el navegador (localStorage) y se aplica a todas las páginas de ese dispositivo.

## Ejecutable empaquetado (recomendado para árbitros)
- **Windows**: descarga `EbanoTournament-Setup-0.1.0.exe` (instalador, no pide administrador, crea acceso en el menú Inicio y, opcionalmente, en el escritorio) o el ZIP portable `EbanoTournament-windows-x86_64.zip` (descomprimir y ejecutar `EbanoTournament.exe`). No requiere Python. El ejecutable de Windows va sin ventana negra; los errores se escriben en `%LOCALAPPDATA%\EbanoTournament\error.log`.
- **Linux (AppImage, lo más cómodo)**: descarga `EbanoTournament-0.1.0-x86_64.AppImage`, dale permiso de ejecución (`chmod +x`) y ábrelo con doble clic o `./EbanoTournament-0.1.0-x86_64.AppImage`. Un solo archivo para cualquier distribución; los datos se guardan en `~/.local/share/EbanoTournament`. Si tu sistema no tiene FUSE: `APPIMAGE_EXTRACT_AND_RUN=1 ./EbanoTournament-0.1.0-x86_64.AppImage`.
- **Linux (tar.gz + menú)**: `EbanoTournament-linux-x86_64.tar.gz`, se descomprime y se ejecuta `./EbanoTournament`; con `EbanoTournament-linux-instalar.sh` queda en el menú de aplicaciones. En local: `./construir.sh && bash scripts/construir-appimage.sh` (AppImage) o `bash scripts/instalar-linux.sh` (menú).
- **Icono**: `etournament/static/icono.png` / `icono.ico` (se regenera con `scripts/crear-icono.py`).
- **Construcción**: en local `./construir.sh` (Linux) o `py -m PyInstaller EbanoTournament.spec` (Windows); en la nube, GitHub Actions (`.github/workflows/construir.yml`) al empujar un tag `v*` construye Linux (tar.gz + script de menú) y Windows (ZIP + instalador Inno Setup) y los adjunta a la release.

## Dónde se guardan los datos
- Linux: `~/.local/share/EbanoTournament/ebano.db` (y `bin/cloudflared` si usas el túnel público).
- Windows: `%LOCALAPPDATA%\EbanoTournament\ebano.db`.
- Variables: `EBANO_DATA=<carpeta>` cambia la carpeta de datos; `EBANO_DB=<archivo>` la base de datos.
- Copia de seguridad: copiar `ebano.db` (con la app cerrada).

## Red local y enlace público
- El servidor escucha en el puerto 8080 (configurable). La app calcula tu IP local y la pone en los QR.
- Windows pedirá permiso de red la primera vez: permitir en **redes privadas**.
- *Abrir enlace público* usa Cloudflare Quick Tunnel: descarga `cloudflared` (~35 MB) la primera vez en `.../EbanoTournament/bin/`, no necesita cuenta y da una URL `https://…trycloudflare.com` mientras la app esté abierta y haya Internet.
- En móvil, la cámara no siempre abre URLs `http://` locales: si el lector del QR no abre el enlace, escanéalo con la app de cámara o copia la dirección corta que aparece en *QR y enlace*.

## Motor de emparejamiento
- bbpPairings v6.0.0 (Apache-2.0): `bin/bbpPairings` (Linux) y `bin/bbpPairings.exe` (Windows).
- `scripts/descargar-motor.sh` los descarga del release oficial.
- Se puede apuntar a otro binario con la variable `EBANO_BBP=/ruta/bbpPairings`.

## Problemas frecuentes
- **«No se encuentra el motor»**: ejecuta `scripts/descargar-motor.sh` o copia el binario en `bin/`.
- **El móvil no abre la página local**: misma Wi-Fi/hotspot, IP correcta, cortafuegos permitido.
- **La búsqueda FIDE no devuelve nada**: sin Internet se usa la caché local de los jugadores ya buscados; puedes escribir la ficha a mano.
