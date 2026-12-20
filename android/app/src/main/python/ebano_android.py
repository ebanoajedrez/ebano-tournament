"""Arranque de ÉbanoTournament dentro de la app de Android (Chaquopy).

Lo llama MainActivity: fija las rutas (datos, plantillas/estáticos, motor bbpPairings),
inicia la base de datos y levanta uvicorn en 127.0.0.1 para que la WebView abra /admin.
"""
import os
import socket
import threading
import time


def arrancar(puerto=8080, res="", datos="", bbp=""):
    try:
        puerto = int(puerto)
        if datos:
            os.environ["EBANO_DATA"] = str(datos)
        if res:
            os.environ["EBANO_RES"] = str(res)
        if bbp:
            os.environ["EBANO_BBP"] = str(bbp)
        from etournament import db, web

        db.init_db()
        import uvicorn

        config = uvicorn.Config(web.app, host="127.0.0.1", port=puerto, log_level="warning",
                                loop="asyncio", http="h11", ws="none", lifespan="off")
        server = uvicorn.Server(config)
        threading.Thread(target=server.run, daemon=True).start()
        fin = time.time() + 25
        while time.time() < fin:
            try:
                with socket.create_connection(("127.0.0.1", puerto), timeout=0.3):
                    return "ok"
            except OSError:
                time.sleep(0.15)
        return "tiempo agotado esperando el servidor"
    except Exception:
        import traceback

        return traceback.format_exc()[-600:]
