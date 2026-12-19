# -*- mode: python ; coding: utf-8 -*-
"""Especificación de PyInstaller para ÉbanoTournament (Windows y Linux)."""
import sys

es_windows = sys.platform.startswith("win")
engine = "bin/bbpPairings.exe" if es_windows else "bin/bbpPairings"

a = Analysis(
    ["run_app.py"],
    pathex=[],
    binaries=[(engine, "bin")],
    datas=[
        ("etournament/templates", "etournament/templates"),
        ("etournament/static", "etournament/static"),
    ],
    hiddenimports=[
        "uvicorn.logging", "uvicorn.loops", "uvicorn.loops.auto", "uvicorn.loops.asyncio",
        "uvicorn.protocols", "uvicorn.protocols.http", "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl", "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto", "uvicorn.lifespan", "uvicorn.lifespan.on",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
