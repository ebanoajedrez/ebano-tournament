"""Persistencia en SQLite (sin ORM) para ÉbanoTournament."""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import unicodedata
from datetime import datetime
from pathlib import Path

from . import ratings

def _default_data_dir() -> Path:
    if os.environ.get("EBANO_DATA"):
        return Path(os.environ["EBANO_DATA"])
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / "EbanoTournament"
    return Path.home() / ".local" / "share" / "EbanoTournament"


DATA_DIR = _default_data_dir()
DB_PATH = Path(os.environ.get("EBANO_DB", DATA_DIR / "ebano.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS tournaments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  token TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  type TEXT NOT NULL DEFAULT 'suizo',            -- suizo | liga
  system TEXT NOT NULL DEFAULT 'dutch',
  rounds INTEGER NOT NULL DEFAULT 7,
  current_round INTEGER NOT NULL DEFAULT 0,      -- última ronda emparejada
  start_date TEXT DEFAULT '',
  end_date TEXT DEFAULT '',
  venue TEXT DEFAULT '',
  city TEXT DEFAULT '',
  time_control TEXT DEFAULT '',
  rhythm TEXT NOT NULL DEFAULT 'clasico',
  rounds_info TEXT DEFAULT '',
  points_win REAL NOT NULL DEFAULT 1.0,
  points_draw REAL NOT NULL DEFAULT 0.5,
  points_loss REAL NOT NULL DEFAULT 0.0,
  bye_points REAL NOT NULL DEFAULT 1.0,
  league_bye_points REAL NOT NULL DEFAULT 0.0,
  tiebreaks TEXT NOT NULL DEFAULT '["BH-C1","BH","SB","DE","BWG"]',
  double_round INTEGER NOT NULL DEFAULT 0,
  initial_color TEXT NOT NULL DEFAULT 'white',
  status TEXT NOT NULL DEFAULT 'inscripcion',
  public_url TEXT DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  reg_url TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  fide_id TEXT DEFAULT '',
  fed TEXT DEFAULT '',
  title TEXT DEFAULT '',
  rating INTEGER DEFAULT 0,
  rating_rapid INTEGER DEFAULT 0,
  rating_blitz INTEGER DEFAULT 0,
  birth_year INTEGER DEFAULT 0,
  female INTEGER DEFAULT 0,
  club TEXT DEFAULT '',
  tpn INTEGER DEFAULT 0,
  paid INTEGER DEFAULT 0,
  checked_in INTEGER DEFAULT 1,
  withdrawn_round INTEGER DEFAULT 0,             -- 0 = activo; n = retirado desde la ronda n
  byes TEXT DEFAULT '{}',                        -- {"3": "half" | "zero"}
  notes TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pairings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
  round INTEGER NOT NULL,
  board INTEGER NOT NULL DEFAULT 0,
  white_id INTEGER,
  black_id INTEGER,
  result TEXT DEFAULT '',                        -- '', '1-0', '0-1', '1/2-1/2', '1-0F', '0-1F'
  bye_type TEXT DEFAULT '',                      -- '', 'PAB', 'HALF', 'ZERO'
  manual INTEGER DEFAULT 0,
  created_at TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS fide_cache (
  fide_id TEXT PRIMARY KEY,
  name TEXT, fed TEXT, title TEXT,
  rating_std INTEGER, rating_rapid INTEGER, rating_blitz INTEGER,
  birth_year INTEGER, fetched_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_entries_t ON entries(tournament_id);
CREATE INDEX IF NOT EXISTS idx_pairings_t ON pairings(tournament_id, round);
"""

TITLE_ORDER = {"GM": 0, "IM": 1, "WGM": 2, "FM": 3, "WIM": 4, "CM": 5, "WFM": 6, "WCM": 7, "": 9}


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def normalize(text: str) -> str:
    """Mayúsculas, sin tildes y con espacios simples (como busca la FIDE)."""
    t = unicodedata.normalize("NFD", (text or "").strip())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return " ".join(t.upper().split())


def _default_db_path() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DB_PATH


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(_default_db_path()))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # migraciones ligeras para bases de datos creadas con versiones anteriores
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(tournaments)")}
        if "rhythm" not in cols:
            conn.execute("ALTER TABLE tournaments ADD COLUMN rhythm TEXT NOT NULL DEFAULT 'clasico'")
        if "description" not in cols:
            conn.execute("ALTER TABLE tournaments ADD COLUMN description TEXT NOT NULL DEFAULT ''")
        if "reg_url" not in cols:
            conn.execute("ALTER TABLE tournaments ADD COLUMN reg_url TEXT NOT NULL DEFAULT ''")


def row_to_dict(row) -> dict:
    return dict(row) if row is not None else None


def new_token() -> str:
    return secrets.token_urlsafe(5).replace("-", "").replace("_", "")[:7]


# ---------------------------------------------------------------- torneos

def create_tournament(data: dict) -> int:
    fields = {
        "token": new_token(),
        "name": data.get("name", "Torneo sin nombre").strip() or "Torneo sin nombre",
        "type": data.get("type", "suizo"),
        "system": "dutch",
        "rounds": int(data.get("rounds") or 7),
        "start_date": data.get("start_date", ""),
        "end_date": data.get("end_date", ""),
        "venue": data.get("venue", ""),
        "city": data.get("city", ""),
        "time_control": data.get("time_control", ""),
        "rhythm": data.get("rhythm") if data.get("rhythm") in ratings.BY_KEY else "clasico",
        "rounds_info": data.get("rounds_info", ""),
        "points_win": float(data.get("points_win") or 1.0),
        "points_draw": float(data.get("points_draw") if data.get("points_draw") not in (None, "") else 0.5),
        "points_loss": float(data.get("points_loss") if data.get("points_loss") not in (None, "") else 0.0),
        "bye_points": float(data.get("bye_points") if data.get("bye_points") not in (None, "") else 1.0),
        "league_bye_points": float(data.get("league_bye_points") if data.get("league_bye_points") not in (None, "") else 0.0),
        "tiebreaks": json.dumps(data.get("tiebreaks") or ["BH-C1", "BH", "SB", "DE", "BWG"]),
        "double_round": 1 if data.get("double_round") else 0,
        "initial_color": data.get("initial_color", "white"),
        "description": data.get("description", ""),
        "reg_url": data.get("reg_url", ""),
        "created_at": now(),
    }
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    with connect() as conn:
        cur = conn.execute(f"INSERT INTO tournaments ({cols}) VALUES ({marks})", tuple(fields.values()))
        return cur.lastrowid


def get_tournament(tid: int) -> dict | None:
    with connect() as conn:
        return row_to_dict(conn.execute("SELECT * FROM tournaments WHERE id=?", (tid,)).fetchone())


def get_tournament_by_token(token: str) -> dict | None:
    with connect() as conn:
        return row_to_dict(conn.execute("SELECT * FROM tournaments WHERE token=?", (token,)).fetchone())


def list_tournaments() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT t.*, (SELECT COUNT(*) FROM entries e WHERE e.tournament_id=t.id) AS n_players "
            "FROM tournaments t ORDER BY t.id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def update_tournament(tid: int, **fields) -> None:
    if not fields:
        return
    if "tiebreaks" in fields and not isinstance(fields["tiebreaks"], str):
        fields["tiebreaks"] = json.dumps(fields["tiebreaks"])
    sets = ", ".join(f"{k}=?" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE tournaments SET {sets} WHERE id=?", (*fields.values(), tid))


def delete_tournament(tid: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM pairings WHERE tournament_id=?", (tid,))
        conn.execute("DELETE FROM entries WHERE tournament_id=?", (tid,))
        conn.execute("DELETE FROM tournaments WHERE id=?", (tid,))


def tournament_tiebreaks(t: dict) -> list[str]:
    try:
        return list(json.loads(t.get("tiebreaks") or "[]"))
    except Exception:
        return []


# ---------------------------------------------------------------- jugadores

def list_entries(tid: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM entries WHERE tournament_id=? ORDER BY tpn, id", (tid,)
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["byes_d"] = json.loads(d.get("byes") or "{}")
            except Exception:
                d["byes_d"] = {}
            out.append(d)
        return out


def get_entry(eid: int) -> dict | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone()
        if not r:
            return None
        d = dict(r)
        try:
            d["byes_d"] = json.loads(d.get("byes") or "{}")
        except Exception:
            d["byes_d"] = {}
        return d


def _arreglar_anio_en_elos(f: dict) -> dict:
    """Si un año de nacimiento acabó en un campo de Elo (ficheros/pegados con columnas cambiadas),
    se devuelve a birth_year y ese Elo queda en 0. Sólo cuando el resto de Elos está a 0."""
    from datetime import date

    try:
        by = int(f.get("birth_year") or 0)
        r = int(f.get("rating") or 0)
        rr = int(f.get("rating_rapid") or 0)
        rb = int(f.get("rating_blitz") or 0)
    except (TypeError, ValueError):
        return f
    if by or r:
        return f
    maxy = date.today().year + 1
    for campo, otro in (("rating_blitz", rr), ("rating_rapid", rb)):
        val = int(f.get(campo) or 0)
        if 1900 <= val <= maxy and int(f.get(otro) or 0) == 0:
            f["birth_year"] = val
            f[campo] = 0
            break
    return f


def add_entry(tid: int, data: dict) -> int:
    fields = {
        "tournament_id": tid,
        "name": (data.get("name") or "").strip(),
        "fide_id": (data.get("fide_id") or "").strip(),
        "fed": (data.get("fed") or "").strip().upper()[:3],
        "title": (data.get("title") or "").strip().upper()[:3],
        "rating": int(data.get("rating") or 0),
        "rating_rapid": int(data.get("rating_rapid") or 0),
        "rating_blitz": int(data.get("rating_blitz") or 0),
        "birth_year": int(data.get("birth_year") or 0),
        "female": 1 if str(data.get("female") or "") in ("1", "on", "true", "True", "f", "F") else 0,
        "club": (data.get("club") or "").strip(),
        "paid": 1 if data.get("paid") else 0,
        "checked_in": 0 if str(data.get("checked_in", "1")) in ("0", "false", "False") else 1,
        "byes": json.dumps({}),
    }
    _arreglar_anio_en_elos(fields)
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    with connect() as conn:
        cur = conn.execute(f"INSERT INTO entries ({cols}) VALUES ({marks})", tuple(fields.values()))
        return cur.lastrowid


def update_entry(eid: int, **fields) -> None:
    if not fields:
        return
    if "byes" in fields and not isinstance(fields["byes"], str):
        fields["byes"] = json.dumps(fields["byes"])
    if any(k in fields for k in ("rating", "rating_rapid", "rating_blitz", "birth_year")):
        actual = get_entry(eid) or {}
        mezcla = {k: fields.get(k, actual.get(k, 0)) for k in
                  ("rating", "rating_rapid", "rating_blitz", "birth_year")}
        antes = dict(mezcla)
        _arreglar_anio_en_elos(mezcla)
        if mezcla != antes:
            for k in ("rating_rapid", "rating_blitz", "birth_year"):
                if mezcla[k] != antes[k]:
                    fields[k] = mezcla[k]
    sets = ", ".join(f"{k}=?" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE entries SET {sets} WHERE id=?", (*fields.values(), eid))


def delete_entry(eid: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM entries WHERE id=?", (eid,))


def entry_sort_key(e: dict, rhythm: str = "clasico"):
    rating = ratings.elo_de(e, rhythm)
    return (
        0 if rating > 0 else 1,
        -rating,
        TITLE_ORDER.get((e.get("title") or "").upper(), 9),
        normalize(e.get("name") or ""),
    )


def assign_tpns(tid: int) -> None:
    """Orden inicial FIDE: Elo (del ritmo del torneo), título, alfabético. Numera los TPN 1..n."""
    t = get_tournament(tid)
    rhythm = (t or {}).get("rhythm") or "clasico"
    entries = list_entries(tid)
    entries.sort(key=lambda e: entry_sort_key(e, rhythm))
    with connect() as conn:
        for i, e in enumerate(entries, start=1):
            conn.execute("UPDATE entries SET tpn=? WHERE id=?", (i, e["id"]))


def entry_has_pairings(eid: int) -> bool:
    """¿El jugador aparece en algún emparejamiento (partida o bye)?"""
    with connect() as conn:
        r = conn.execute(
            "SELECT 1 FROM pairings WHERE white_id=? OR black_id=? LIMIT 1", (eid, eid)
        ).fetchone()
    return bool(r)


def compact_tpns(tid: int) -> None:
    """Renumera los dorsales 1..n conservando el orden actual (sin huecos para el TRF)."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id FROM entries WHERE tournament_id=? ORDER BY tpn, id", (tid,)
        ).fetchall()
        for i, r in enumerate(rows, start=1):
            conn.execute("UPDATE entries SET tpn=? WHERE id=?", (i, r["id"]))


def append_entry_tpn(tid: int) -> None:
    """TPN provisional para una entrada tardía: va al final."""
    with connect() as conn:
        mx = conn.execute("SELECT COALESCE(MAX(tpn),0) FROM entries WHERE tournament_id=?", (tid,)).fetchone()[0]
        conn.execute(
            "UPDATE entries SET tpn=? WHERE tournament_id=? AND tpn=0", (int(mx) + 1, tid)
        )


# ---------------------------------------------------------------- emparejamientos

def list_pairings(tid: int, round_no: int | None = None) -> list[dict]:
    with connect() as conn:
        if round_no is None:
            rows = conn.execute(
                "SELECT * FROM pairings WHERE tournament_id=? ORDER BY round, board, id", (tid,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM pairings WHERE tournament_id=? AND round=? ORDER BY board, id", (tid, round_no)
            ).fetchall()
        return [dict(r) for r in rows]


def save_round_pairings(tid: int, round_no: int, rows: list[dict]) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM pairings WHERE tournament_id=? AND round=?", (tid, round_no))
        for r in rows:
            conn.execute(
                "INSERT INTO pairings (tournament_id, round, board, white_id, black_id, result, bye_type, manual, created_at)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (tid, round_no, r.get("board", 0), r.get("white_id"), r.get("black_id"),
                 r.get("result", ""), r.get("bye_type", ""), r.get("manual", 0), now()),
            )


def set_result(pairing_id: int, result: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE pairings SET result=? WHERE id=?", (result, pairing_id))


def delete_round_pairings(tid: int, round_no: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM pairings WHERE tournament_id=? AND round=?", (tid, round_no))


def rounds_paired(tid: int) -> int:
    with connect() as conn:
        r = conn.execute("SELECT COALESCE(MAX(round),0) FROM pairings WHERE tournament_id=?", (tid,)).fetchone()[0]
        return int(r)


def round_complete(tid: int, round_no: int) -> bool:
    rows = list_pairings(tid, round_no)
    if not rows:
        return False
    for p in rows:
        if p["bye_type"]:
            continue
        if p["black_id"] is None:
            continue
        if not (p["result"] or "").strip():
            return False
    return True


# ---------------------------------------------------------------- caché FIDE

def cache_fide_players(players: list[dict]) -> None:
    with connect() as conn:
        for p in players:
            conn.execute(
                "INSERT INTO fide_cache (fide_id, name, fed, title, rating_std, rating_rapid, rating_blitz, birth_year, fetched_at)"
                " VALUES (?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(fide_id) DO UPDATE SET name=excluded.name, fed=excluded.fed, title=excluded.title,"
                " rating_std=excluded.rating_std, rating_rapid=excluded.rating_rapid, rating_blitz=excluded.rating_blitz,"
                " birth_year=excluded.birth_year, fetched_at=excluded.fetched_at",
                (p["fide_id"], p["name"], p.get("fed", ""), p.get("title", ""), p.get("rating_std", 0),
                 p.get("rating_rapid", 0), p.get("rating_blitz", 0), p.get("birth_year", 0), now()),
            )


# ---------------------------------------------------------------- ajustes y copias

def get_setting(key: str, default: str = "") -> str:
    with connect() as conn:
        r = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default


def set_setting(key: str, value: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value or ""),
        )


def export_backup() -> dict:
    """Copia de seguridad completa (torneos, jugadores y emparejamientos) en JSON."""
    with connect() as conn:
        return {
            "app": "EbanoTournament",
            "schema": 1,
            "exported_at": now(),
            "tournaments": [dict(r) for r in conn.execute("SELECT * FROM tournaments ORDER BY id")],
            "entries": [dict(r) for r in conn.execute("SELECT * FROM entries ORDER BY id")],
            "pairings": [dict(r) for r in conn.execute("SELECT * FROM pairings ORDER BY id")],
        }


def import_backup(data: dict) -> dict:
    """Restaura una copia de seguridad: sustituye todos los torneos, jugadores y rondas."""
    if not isinstance(data, dict) or not isinstance(data.get("tournaments"), list) or not isinstance(data.get("entries"), list):
        raise ValueError("El archivo no es una copia de seguridad de ÉbanoTournament.")
    counts = {}
    with connect() as conn:
        conn.execute("DELETE FROM pairings")
        conn.execute("DELETE FROM entries")
        conn.execute("DELETE FROM tournaments")
        for table in ("tournaments", "entries", "pairings"):
            rows = data.get(table) or []
            cols_db = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})") if r["name"] != "id"]
            n = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                cols = [c for c in cols_db if c in row]
                if not cols:
                    continue
                marks = ", ".join("?" for _ in cols)
                conn.execute(
                    f"INSERT INTO {table} (id, {', '.join(cols)}) VALUES (?, {marks})",
                    [row.get("id")] + [row.get(c) for c in cols],
                )
                n += 1
            counts[table] = n
    return counts


def search_fide_cache(q: str, limit: int = 25) -> list[dict]:
    tokens = [normalize(x) for x in (q or "").split() if x.strip()]
    if not tokens:
        return []
    with connect() as conn:
        rows = conn.execute("SELECT * FROM fide_cache ORDER BY rating_std DESC").fetchall()
    out = []
    for r in rows:
        n = normalize(r["name"])
        if all(t in n for t in tokens):
            out.append({
                "fide_id": r["fide_id"], "name": r["name"], "fed": r["fed"], "title": r["title"],
                "rating_std": r["rating_std"], "rating_rapid": r["rating_rapid"],
                "rating_blitz": r["rating_blitz"], "birth_year": r["birth_year"],
            })
            if len(out) >= limit:
                break
    return out
