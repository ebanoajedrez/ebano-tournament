# -*- mode: python ; coding: utf-8 -*-
"""Especificación de PyInstaller para ÉbanoTournament (Windows y Linux)."""
import sys

es_windows = sys.platform.startswith("win")
engine = "bin/bbpPairings.exe" if es_windows else "bin/bbpPairings"

# ventana propia nativa (pywebview) solo si está instalado en el entorno de construcción
try:
    import importlib.util as _ilu
    from PyInstaller.utils.hooks import collect_submodules, collect_data_files

    # En Linux empaquetado no se incluye pywebview (arrastra GI/WebKit y engorda mucho):
    # la ventana propia se consigue con Chromium/Edge en modo aplicación. En Windows sí,
    # porque usa Edge WebView2 del sistema y es ligero. Forzar en Linux: EBANO_WEBVIEW=1
    usar_webview = sys.platform.startswith("win") or __import__("os").environ.get("EBANO_WEBVIEW") == "1"
    if usar_webview and _ilu.find_spec("webview") is not None:
        webview_hidden = collect_submodules("webview") + [
            "clr", "webview.platforms.edgechromium", "webview.platforms.winforms",
            "pywebview", "pythonnet",
        ]
        webview_datas = collect_data_files("webview")
        excluir = []
    else:
        webview_hidden, webview_datas = [], []
        excluir = ["webview", "gi", "gi.repository"]
except Exception:
    webview_hidden, webview_datas, excluir = [], [], []

a = Analysis(
    ["run_app.py"],
    pathex=[],
    binaries=[(engine, "bin")],
    datas=[
        ("etournament/templates", "etournament/templates"),
        ("etournament/static", "etournament/static"),
    ] + webview_datas,
    hiddenimports=[
        "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto", "uvicorn.loops.asyncio",
        "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl", "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto", "uvicorn.lifespan", "uvicorn.lifespan.on",
    ] + webview_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluir,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EbanoTournament",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=not es_windows,          # en Windows, sin ventana negra (los errores van a error.log)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="etournament/static/icono.ico" if es_windows else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="EbanoTournament",
)
