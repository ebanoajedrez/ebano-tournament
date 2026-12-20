# ÉbanoTournament (♞)

Aplicación para **arbitrar torneos de ajedrez** — suizo FIDE (sistema holandés) y liga —
con inscripción rápida buscando en la FIDE, emparejamientos, colores, desempates,
clasificaciones por categoría y **publicación con QR** (red local y enlace público).
Funciona **sin Internet** en el portátil del árbitro; el enlace público es opcional.

- Licencia: **GPL-3.0-or-later**
- Autor: Club de Ajedrez Ébano (Tenerife)
- Motor de emparejamiento: [bbpPairings](https://github.com/BieremaBoyzProgramming/bbpPairings) v6.0.0 (Apache-2.0)
- Reglas: FIDE C.04 (sistemas suizos, edición 2026) y C.07 (desempates, 2026)

## Descargas (v0.8.9)

Todas las versiones están en [Releases](https://github.com/ebanoajedrez/ebano-tournament/releases/tag/v0.8.9):

| Plataforma | Fichero |
|---|---|
| **Windows** | [`EbanoTournament-Setup-0.8.9.exe`](https://github.com/ebanoajedrez/ebano-tournament/releases/download/v0.8.9/EbanoTournament-Setup-0.8.9.exe) (instalador) · [`EbanoTournament-windows-x86_64.zip`](https://github.com/ebanoajedrez/ebano-tournament/releases/download/v0.8.9/EbanoTournament-windows-x86_64.zip) (portátil, sin instalar) |
| **Linux** | [`EbanoTournament-0.8.9-x86_64.AppImage`](https://github.com/ebanoajedrez/ebano-tournament/releases/download/v0.8.9/EbanoTournament-0.8.9-x86_64.AppImage) (doble clic) · `EbanoTournament-linux-x86_64.tar.gz` · `EbanoTournament-linux-instalar.sh` (acceso en el menú) |
| **Android** | [`EbanoTournament-0.8.9-android.apk`](https://github.com/ebanoajedrez/ebano-tournament/releases/download/v0.8.9/EbanoTournament-0.8.9-android.apk) (Android 7+, ARM64 y x86_64; permite orígenes desconocidos) |

La versión de **Android** es el mismo ÉbanoTournament dentro de una app nativa: Python 3.12 embebido
(Chaquopy) que levanta el servidor en `127.0.0.1` y una WebView que abre la administración, con
bbpPairings compilado para Android. Se construye con `bash scripts/android-prep.sh` y Gradle
(ver [`android/README.md`](android/README.md)). En Android no hay túnel temporal (cloudflared no existe
allí); la copia pública de GitHub Pages sí se puede publicar poniendo el repositorio y el token en
«QR / Publicar».

## Arranque rápido

```bash
./arrancar.sh              # crea el entorno la primera vez y abre la ventana propia de la app
./arrancar.sh --navegador  # abrir en el navegador normal
./arrancar.sh --no-browser # solo servidor (para pruebas o si solo se usa con los QR)
```

La ventana propia funciona con **pywebview** (WebKit2 en Linux, Edge WebView2 en Windows);
si no está, usa **Chromium/Chrome/Edge/Brave en modo aplicación** (ventana sin barra de direcciones)
y, si no hay ninguno, el navegador de siempre. El servidor sigue atendiendo la red local para los QR.
Opciones: `--port 9000`, `--navegador`, `--no-browser`, `--host 127.0.0.1`.

## Qué hace ya (v0.1)

- **Torneo nuevo** con asistente: tipo (suizo / liga), fechas, lugar, ciudad, ritmo
  (Clásico / Rápido / Blitz / Bala, que fija el Elo que se usa), número de rondas, horario,
  color inicial (lista blancas/negras), desempates en 5 cajas ordenadas y puntuación.
- **Jugadores**: buscador FIDE por *apellidos y nombre* (autocompleta nombre, ID, federación,
  títulos, Elo clásico/rápido/blitz y año de nacimiento, con caché local); alta manual;
  club; pagado; presentado; retiradas; byes por ronda (½ punto / 0 puntos).
- **Categorías automáticas**: sub-8 a sub-18, absoluto, veteranos +50/+65, femenino,
  tramos de Elo (sub-2000, sub-1800, 2000+, 2200+, sin Elo).
- **Suizo**: emparejamiento FIDE holandés 2026 con bbpPairings, bye de emparejamiento (PAB),
  byes solicitados, entradas tardías, retirados, orden de mesas FIDE.
- **Liga**: calendario Berger (simple o doble vuelta), descansos, colores equilibrados
  (sin tres seguidas; cada pareja con blancas y negras en la ida y vuelta).
- **Resultados**: entrada rápida por ronda; corrección; incomparecencias.
- **Clasificación**: BH (Cut-1/Cut-2/Mediano-1/Mediano-2), SB (y Cut-1), encuentro directo,
  progresiva, victorias, partidas ganadas, partidas/victorias con negras, media de Elo
  de rivales, dorsal y Elo; gestión de byes e incomparecencias (C.07 §16); clasificación
  **tras cada ronda** y **filtrada por categoría**.
- **Enlace permanente** (GitHub Pages) con copia estática del torneo desde el primer día; **importar/exportar
  jugadores** en CSV; **copia de seguridad** JSON completa (descargar/restaurar).
- **Público con QR** (`/p/<token>`): portada, clasificación, clasificación por categoría,
  ronda actual y anteriores, próxima ronda, jugadores inscritos, ficha de jugador
  (rivales, colores, próxima partida) y cuadro cruzado. Pensado para móvil.
- **Enlace público** opcional con túnel Cloudflare (se descarga `cloudflared` la primera vez).
- **Aspecto y ventana**: barra de menú (Archivo/Torneo/Ver/Ayuda), barra de herramientas y barra de estado;
  contenido a todo el ancho; modo claro/oscuro y 4 colores (Verde, Azul, Vino, Grafito); guía rápida en /ayuda.
- **Aplicación instalable**: ejecutable de Windows (instalador Inno Setup + ZIP portable) y Linux (tar.gz + acceso en el menú).
- **TRF** descargable para FIDE/FEDA.

## Estructura

```
etournament/
  __main__.py      arranque (uvicorn + navegador)
  db.py            SQLite (torneos, jugadores, emparejamientos, caché FIDE)
  categories.py    categorías y filtros
  league.py        Berger + colores
  trf.py           TRF para el motor y para FIDE/FEDA
  swiss.py         motor bbpPairings + generación de rondas
  tiebreaks.py     clasificación y desempates C.07
  fide.py          búsqueda de jugadores en ratings.fide.com
  publish.py       QR, IP local y túnel público
  web.py           rutas admin/públicas/API
  templates/       HTML (Jinja2)
  static/          CSS y JS
bin/               bbpPairings (Linux) y bbpPairings.exe (Windows)
tests/             pruebas (pytest)
docs/              guía del árbitro, instalación, decisiones, análisis
```

## Pruebas

```bash
.venv/bin/python -m pytest -q tests/
```

## Empaquetado

```bash
./construir.sh                 # dist/EbanoTournament/ (ejecutable Linux)
bash scripts/construir-appimage.sh   # dist/EbanoTournament-0.1.0-x86_64.AppImage (un solo archivo)
bash scripts/instalar-linux.sh       # copia al menú de aplicaciones
```

El flujo de GitHub Actions (`.github/workflows/construir.yml`) construye y adjunta los
paquetes de **Linux x86_64** y **Windows x86_64** a una release al empujar un tag `v*`.

## Documentación

- [docs/GUIA-RAPIDA.md](docs/GUIA-RAPIDA.md) — del torneo vacío a la clasificación en 5 pasos.
- [docs/INSTALACION.md](docs/INSTALACION.md) — Windows y Linux, datos, copias.
- [docs/DECISIONES.md](docs/DECISIONES.md) — decisiones de diseño y alcance.
- [docs/PENDIENTE.md](docs/PENDIENTE.md) — lo que falta (fase 2 y 3).
- [docs/ANALISIS.md](docs/ANALISIS.md) — análisis previo (reglas, programas existentes).

## Créditos y licencias de terceros

- bbpPairings — © Bierema Boyz Programming, Apache License 2.0 (`bin/bbpPairings-LICENSE.txt`).
- cloudflared — © Cloudflare, Apache License 2.0 (se descarga solo si se usa el enlace público).
- Reglas FIDE C.04 y C.07 (handbook.fide.com).
