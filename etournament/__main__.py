"""Arranque de ÉbanoTournament: python -m etournament"""
from __future__ import annotations

import argparse
import threading
import traceback
import webbrowser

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


def main() -> None:
    ap = argparse.ArgumentParser(prog="ebano-tournament", description=f"{APP_NAME} {__version__}")
    ap.add_argument("--port", type=int, default=8080, help="puerto local (por defecto 8080)")
    ap.add_argument("--host", default="0.0.0.0", help="interfaz de escucha (0.0.0.0 = también red local)")
    ap.add_argument("--no-browser", action="store_true", help="no abrir el navegador al arrancar")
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
        if not args.no_browser:
            threading.Timer(1.2, lambda: webbrowser.open(url)).start()
        uvicorn.run(web.app, host=args.host, port=args.port, log_level="warning")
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
