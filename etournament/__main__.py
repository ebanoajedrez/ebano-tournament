"""Arranque de ÉbanoTournament: python -m etournament"""
from __future__ import annotations

import argparse
import threading
import webbrowser

import uvicorn

from . import APP_NAME, __version__, db, web


def main() -> None:
    ap = argparse.ArgumentParser(prog="ebano-tournament", description=f"{APP_NAME} {__version__}")
    ap.add_argument("--port", type=int, default=8080, help="puerto local (por defecto 8080)")
    ap.add_argument("--host", default="0.0.0.0", help="interfaz de escucha (0.0.0.0 = también red local)")
    ap.add_argument("--no-browser", action="store_true", help="no abrir el navegador al arrancar")
    args = ap.parse_args()

    db.init_db()
    web.SERVER_PORT = args.port
    url = f"http://127.0.0.1:{args.port}/admin"
    print(f"\n  {APP_NAME} {__version__}")
    print(f"  Administración: {url}")
    print("  Para cerrar, pulsa Ctrl+C.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(web.app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
