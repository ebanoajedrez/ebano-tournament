"""Búsqueda de jugadores en la lista FIDE por apellidos y nombre (con caché local)."""
from __future__ import annotations

import re
import urllib.parse
import urllib.request

from . import db

URL = "https://ratings.fide.com/incl_search_l.php?search={q}&simple=1"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
    "Referer": "https://ratings.fide.com/",
    "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    "X-Requested-With": "XMLHttpRequest",
}


def _fetch(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_search_html(html: str, limit: int = 30) -> list[dict]:
    out: list[dict] = []
    rows = html.split("<tr")
    for row in rows[1:]:
        m_id = re.search(r'data-label="FIDEID"[^>]*>\s*(\d{5,9})', row)
        m_name = re.search(r'class="found_name">([^<]+)<', row)
        if not m_id or not m_name:
            continue
        name = m_name.group(1).strip()
        m_fed = re.search(r'alt="([A-Z]{3})"', row)
        m_title = re.search(r'data-label="title">\s*([^<]*)<', row)
        raw_title = (m_title.group(1).strip() if m_title else "").upper()
        title = ""
        for tok in raw_title.split():
            if tok in ("GM", "IM", "WGM", "FM", "WIM", "CM", "WFM", "WCM"):
                title = tok
                break
        elos = [int(x) if x else 0 for x in re.findall(r'data-label="Rtg">\s*(\d{3,4})?\s*<', row)]
        m_year = re.search(r'data-label="B-Year">\s*(\d{4})?', row)
        year = int(m_year.group(1)) if m_year and m_year.group(1) else 0
        out.append({
            "fide_id": m_id.group(1),
            "name": name,
            "fed": m_fed.group(1) if m_fed else "",
            "title": title if title else "",
            "rating_std": elos[0] if len(elos) > 0 else 0,
            "rating_rapid": elos[1] if len(elos) > 1 else 0,
            "rating_blitz": elos[2] if len(elos) > 2 else 0,
            "birth_year": year,
        })
        if len(out) >= limit:
            break
    return out


def _espanoles_primero(players: list[dict]) -> list[dict]:
    """Los jugadores de España (ESP) primero; el resto detrás, en el orden que da la FIDE."""
    return sorted(players, key=lambda p: 0 if (p.get("fed") or "").strip().upper() == "ESP" else 1)


def buscar(q: str, limit: int = 25) -> tuple[list[dict], str]:
    """Busca por apellidos y nombre. Devuelve (candidatos, aviso)."""
    raw = (q or "").strip()
    if len(raw) < 3:
        return [], ""
    norm = db.normalize(raw)
    attempts = [norm]
    if "," in norm:
        attempts.append(norm.replace(",", " "))
    else:
        attempts.append(norm.replace(" ", ", ", 1))
    last_err = ""
    for attempt in attempts:
        url = URL.format(q=urllib.parse.quote(attempt))
        try:
            html = _fetch(url)
        except Exception as exc:  # sin red o FIDE caída: se usa la caché
            last_err = str(exc)
            break
        players = parse_search_html(html, limit=limit)
        if players:
            db.cache_fide_players(players)
            return _espanoles_primero(players), ""
    cached = db.search_fide_cache(raw, limit=limit)
    if cached:
        notice = "Sin conexión con la FIDE: resultados de la caché local." if last_err else ""
        return _espanoles_primero(cached), notice
    if last_err:
        return [], "No se pudo consultar la FIDE. Revisa la conexión o rellena los datos a mano."
    return [], "Sin resultados."
