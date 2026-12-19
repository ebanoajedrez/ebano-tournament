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

Se abre `http://127.0.0.1:8080/admin`. Opciones: `--port 9000`, `--no-browser`, `--host 127.0.0.1` (solo este equipo) o `0.0.0.0` (por defecto: también para los móviles de la Wi-Fi).

## Ejecutable empaquetado (recomendado para árbitros)
- **Windows**: descarga el ZIP de la release (`EbanoTournament-windows-x86_64.zip`), descomprímelo y ejecuta `EbanoTournament.exe`. No requiere administrador ni Python.
- **Linux**: descarga `EbanoTournament-linux-x86_64.tar.gz`, descomprime y ejecuta `./EbanoTournament`.
- Los paquetes los genera GitHub Actions (`.github/workflows/construir.yml`) al empujar un tag `v*`, o en local con `./construir.sh`.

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
