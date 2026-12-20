"""Arranque de ÉbanoTournament: python -m etournament

Por defecto abre una ventana propia de la aplicación:
  1) pywebview (WebKit2 en Linux, Edge WebView2 en Windows) si está instalado;
  2) si no, Chromium/Chrome/Edge/Brave en «modo aplicación» (ventana sin barra de direcciones);
  3) si no hay ninguno, el navegador normal.
El servidor sigue escuchando en la red local para los móviles (QR).
"""
from __future__ import annotations

import argparse
import shutil
import socket
import subprocess
import threading
import time
import traceback
import webbrowser
from pathlib import Path

import uvicorn

from . import APP_NAME, __version__, db, publish, web


def _preparar_salida() -> None:
    """En el ejecutable de Windows sin consola no hay stdout/stderr: se escribe a un fichero."""
    import sys

    if sys.stdout is None or sys.stderr is None:
        try:
            db.DATA_DIR.mkdir(parents=True, exist_ok=True)
            log = open(db.DATA_DIR / "ebano.log", "a", encoding="utf-8", buffering=1)
            sys.stdout = log
            sys.stderr = log
        except Exception:
            pass


def _servidor_listo(port: int, espera: float = 10.0) -> bool:
    fin = time.time() + espera
    while time.time() < fin:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def _candidatos_navegador() -> list[str]:
    nombres = ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable",
               "brave-browser", "microsoft-edge-stable", "microsoft-edge", "msedge"]
    out = [shutil.which(n) for n in nombres]
    out += [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    return [str(x) for x in out if x and Path(x).exists()]


def _poner_icono_ventana() -> None:
    """Pone el icono de la app en la barra de título de la ventana (GTK en Linux)."""
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GdkPixbuf, Gtk

        icono = Path(__file__).resolve().parent / "static" / "icono-256.png"
        if not icono.exists():
            icono = Path(__file__).resolve().parent / "static" / "icono.png"
        if not icono.exists():
            return
        pix = GdkPixbuf.Pixbuf.new_from_file(str(icono))
        Gtk.Window.set_default_icon(pix)
        for w in Gtk.Window.list_toplevels():
            try:
                w.set_icon(pix)
            except Exception:
                pass
    except Exception:
        pass


def _abrir_ventana_propia(url: str) -> bool:
    """Abre una ventana propia y bloquea hasta que se cierra. Devuelve False si no puede."""
    try:
        import webview  # type: ignore
    except Exception:
        webview = None
    if webview is not None:
        try:
            webview.create_window(APP_NAME, url, width=1220, height=860, min_size=(960, 640))
            webview.start(_poner_icono_ventana)
            return True
        except Exception:
            pass
    # Chromium/Edge/Chrome/Brave en modo aplicación: ventana sin barra de direcciones ni pestañas
    perfil = db.DATA_DIR / "perfil-ventana"
    for exe in _candidatos_navegador():
        try:
            perfil.mkdir(parents=True, exist_ok=True)
            subprocess.run([exe, f"--app={url}", f"--user-data-dir={perfil}",
                            "--window-size=1220,860", "--class=EbanoTournament",
                            "--no-first-run", "--no-default-browser-check"])
            return True
        except Exception:
            continue
    return False


def main() -> None:
    ap = argparse.ArgumentParser(prog="ebano-tournament", description=f"{APP_NAME} {__version__}")
    ap.add_argument("--port", type=int, default=8080, help="puerto local (por defecto 8080)")
    ap.add_argument("--host", default="0.0.0.0", help="interfaz de escucha (0.0.0.0 = también red local)")
    ap.add_argument("--no-browser", action="store_true", help="solo servidor, sin abrir ventana ni navegador")
    ap.add_argument("--navegador", action="store_true", help="abrir en el navegador normal en vez de ventana propia")
    args = ap.parse_args()

    _preparar_salida()
    try:
        db.init_db()
        # los enlaces públicos son temporales: al arrancar la app ya no hay túnel activo
        try:
            with db.connect() as conn:
                conn.execute("UPDATE tournaments SET public_url=''")
        except Exception:
            pass
        try:
            publish.kill_orphan_cloudflared(args.port)
        except Exception:
            pass
        web.SERVER_PORT = args.port
        url = f"http://127.0.0.1:{args.port}/admin"
        print(f"\n  {APP_NAME} {__version__}")
        print(f"  Administración: {url}")
        print("  Para cerrar, pulsa Ctrl+C.\n")

        if args.no_browser:
            uvicorn.run(web.app, host=args.host, port=args.port, log_level="warning")
            return

        server = uvicorn.Server(uvicorn.Config(web.app, host=args.host, port=args.port, log_level="warning"))
        hilo = threading.Thread(target=server.run, daemon=True)
        hilo.start()
        _servidor_listo(args.port)

        if not args.navegador:
            if _abrir_ventana_propia(url):
                return  # al cerrar la ventana termina la aplicación
        webbrowser.open(url)
        while hilo.is_alive():
            hilo.join(timeout=0.5)
    except Exception:
        try:
            db.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(db.DATA_DIR / "error.log", "a", encoding="utf-8") as f:
                traceback.print_exc(file=f)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
