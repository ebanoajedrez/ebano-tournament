"""Publicación: URL local, códigos QR y túnel público (cloudflared)."""
from __future__ import annotations

import io
import os
import platform
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import segno

from . import db

_tunnels: dict[int, dict] = {}
_tunnel_lock = threading.Lock()


def lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def local_base(port: int) -> str:
    ip = lan_ip()
    if ip.startswith("127."):
        return f"http://127.0.0.1:{port}"
    return f"http://{ip}:{port}"


def qr_svg(data: str, scale: int = 4, border: int = 2) -> str:
    qr = segno.make(data, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=scale, border=border, xmldecl=False, svgns=True)
    return buf.getvalue().decode("utf-8")


def qr_png(data: str, scale: int = 8, border: int = 2) -> bytes:
    qr = segno.make(data, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=scale, border=border)
    return buf.getvalue()


# ------------------------------------------------------------------ cloudflared

def _cloudflared_bin() -> Path | None:
    local = db.DATA_DIR / "bin" / ("cloudflared.exe" if platform.system() == "Windows" else "cloudflared")
    if local.exists():
        return local
    found = shutil.which("cloudflared")
    return Path(found) if found else None


def ensure_cloudflared() -> Path:
    exe = _cloudflared_bin()
    if exe:
        return exe
    import urllib.request

    system = platform.system()
    asset = {"Linux": "cloudflared-linux-amd64", "Windows": "cloudflared-windows-amd64.exe",
             "Darwin": "cloudflared-darwin-amd64.tgz"}.get(system)
    if not asset:
        raise RuntimeError("Sistema no soportado para el túnel público.")
    dest = db.DATA_DIR / "bin" / ("cloudflared.exe" if system == "Windows" else "cloudflared")
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://github.com/cloudflare/cloudflared/releases/latest/download/{asset}"
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "EbanoTournament"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    tmp.chmod(0o755)
    tmp.replace(dest)
    return dest


def tunnel_status(port: int) -> str:
    with _tunnel_lock:
        t = _tunnels.get(port)
        if t and t.get("proc") and t["proc"].poll() is None:
            return t.get("url", "")
    return ""


def start_tunnel(port: int) -> str:
    with _tunnel_lock:
        cur = _tunnels.get(port)
        if cur and cur.get("proc") and cur["proc"].poll() is None and cur.get("url"):
            return cur["url"]
    # limpia túneles antiguos de este mismo puerto antes de abrir uno nuevo
    _kill_orphan_cloudflared(port)
    exe = ensure_cloudflared()
    proc = subprocess.Popen(
        [str(exe), "tunnel", "--url", f"http://127.0.0.1:{port}", "--no-autoupdate"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    url_holder = {"url": ""}
    url_re = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")

    def reader():
        try:
            for line in proc.stderr:  # type: ignore[union-attr]
                m = url_re.search(line)
                if m:
                    url_holder["url"] = m.group(0)
        except Exception:
            pass

    threading.Thread(target=reader, daemon=True).start()
    deadline = time.time() + 40
    while time.time() < deadline:
        if url_holder["url"]:
            break
        if proc.poll() is not None:
            err = (proc.stderr.read() if proc.stderr else "")[:300]
            raise RuntimeError("cloudflared terminó antes de abrir el túnel: " + err)
        time.sleep(0.25)
    if not url_holder["url"]:
        proc.terminate()
        raise RuntimeError("No se pudo abrir el túnel público (tiempo agotado).")
    with _tunnel_lock:
        _tunnels[port] = {"proc": proc, "url": url_holder["url"]}
    return url_holder["url"]


def stop_tunnel(port: int) -> None:
    with _tunnel_lock:
        t = _tunnels.pop(port, None)
    if t and t.get("proc") and t["proc"].poll() is None:
        t["proc"].terminate()


def stop_all() -> None:
    with _tunnel_lock:
        ports = list(_tunnels.keys())
    for p in ports:
        stop_tunnel(p)


import atexit as _atexit

_atexit.register(stop_all)


def _kill_orphan_cloudflared(port: int) -> int:
    """Mata procesos cloudflared huérfanos de arranques anteriores de la app para este puerto."""
    killed = 0
    marker = f"--url http://127.0.0.1:{port}"
    try:
        if platform.system() == "Linux":
            proc = Path("/proc")
            for d in proc.iterdir():
                if not d.name.isdigit():
                    continue
                try:
                    cmd = (d / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "ignore")
                except Exception:
                    continue
                if "cloudflared" in cmd and "tunnel" in cmd and marker in cmd:
                    try:
                        os.kill(int(d.name), 15)
                        killed += 1
                    except Exception:
                        pass
        elif platform.system() == "Windows":
            # No hay forma sencilla sin dependencias: se cierran los cloudflared del usuario
            subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"], capture_output=True)
    except Exception:
        pass
    return killed

