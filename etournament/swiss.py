"""Emparejamiento: motor bbpPairings (suizo holandés) y liga Berger."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import db, league, tiebreaks, trf


class PairingError(RuntimeError):
    pass


def engine_path() -> Path | None:
    root = Path(__file__).resolve().parent.parent
    cands = []
    if os.environ.get("EBANO_BBP"):
        cands.append(Path(os.environ["EBANO_BBP"]))
    cands += [
        root / "bin" / "bbpPairings",
        root / "bin" / "bbpPairings.exe",
        root / "engines" / "bbpPairings" / "bbpPairings.exe",
        root / "engines" / "bbpPairings" / "bbpPairings",
    ]
    for c in cands:
        if c.exists():
            return c
    return None


def run_engine(trf_text: str, system: str = "dutch") -> list[tuple[int, int]]:
    """Devuelve [(blancas_tpn, negras_tpn)] con negras=0 para el PAB."""
    exe = engine_path()
    if exe is None:
        raise PairingError("No se encuentra el motor bbpPairings.")
    with tempfile.TemporaryDirectory(prefix="ebano_") as td:
        inp = Path(td) / "in.trf"
        out = Path(td) / "out.txt"
        inp.write_text(trf_text, encoding="utf-8")
        flag = "--dutch" if system in ("dutch", "holandes", "holandés") else "--burstein"
        try:
            cp = subprocess.run([str(exe), flag, str(inp), "-p", str(out)],
                                capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired as exc:
            raise PairingError("El motor de emparejamiento tardó demasiado.") from exc
        if cp.returncode != 0 or not out.exists():
            msg = (cp.stderr or cp.stdout or "").strip().splitlines()
            raise PairingError("El motor no pudo emparejar: " + (msg[-1] if msg else f"código {cp.returncode}"))
        lines = out.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        n = int(lines[0].strip())
    except Exception as exc:
        raise PairingError("Respuesta inesperada del motor de emparejamiento.") from exc
    pairs: list[tuple[int, int]] = []
    for line in lines[1:1 + n]:
        parts = line.split()
        if len(parts) >= 2:
            pairs.append((int(parts[0]), int(parts[1])))
    return pairs


def _pair_key(row: dict, recs: dict, tpn_of: dict) -> tuple:
    w, b = row["white_id"], row["black_id"]
    sw, sb = recs[w]["score"], recs[b]["score"]
    tw, tb = tpn_of[w], tpn_of[b]
    if (sw, -tw) >= (sb, -tb):
        hr_score, hr_tpn = sw, tw
    else:
        hr_score, hr_tpn = sb, tb
    return (-hr_score, -(sw + sb), hr_tpn)


def pair_swiss_round(tid: int, round_no: int) -> list[dict]:
    t = db.get_tournament(tid)
    entries = db.list_entries(tid)
    pairings = db.list_pairings(tid)
    if len(entries) < 2:
        raise PairingError("Hacen falta al menos 2 jugadores inscritos.")

    recs, _last = tiebreaks.build_records(t, entries, pairings)
    tpn_of = {e["id"]: int(e.get("tpn") or 0) for e in entries}
    by_id = {e["id"]: e for e in entries}

    # Jugadores que no se emparejan esta ronda: byes solicitados y no presentados
    rows: list[dict] = []
    for e in sorted(entries, key=lambda x: (int(x.get("tpn") or 0), x["id"])):
        bye = (e.get("byes_d") or {}).get(str(round_no))
        withdrawn = e.get("withdrawn_round") and int(e["withdrawn_round"]) <= round_no
        if withdrawn or int(e.get("checked_in", 1)) == 0:
            continue
        if bye in ("half", "zero"):
            rows.append({"board": 0, "white_id": e["id"], "black_id": None,
                         "bye_type": "HALF" if bye == "half" else "ZERO"})
    n_absent = len(rows) + sum(
        1 for e in entries
        if (e.get("withdrawn_round") and int(e["withdrawn_round"]) <= round_no)
        or int(e.get("checked_in", 1)) == 0
    )
    # ¿Quedan al menos 2 jugadores para emparejar?
    pairable = [
        e for e in entries
        if not (e.get("withdrawn_round") and int(e["withdrawn_round"]) <= round_no)
        and int(e.get("checked_in", 1)) == 1
        and (e.get("byes_d") or {}).get(str(round_no)) not in ("half", "zero")
    ]
    if len(pairable) == 0:
        raise PairingError("No hay jugadores disponibles para emparejar esta ronda.")
    if len(pairable) == 1:
        only = pairable[0]
        rows.append({"board": 0, "white_id": only["id"], "black_id": None, "bye_type": "PAB"})
        return rows

    text = trf.build_engine_trf(t, entries, pairings, round_no)
    pairs = run_engine(text, t.get("system") or "dutch")

    tpn_to_entry = {tpn_of[e["id"]]: e["id"] for e in entries}
    games: list[dict] = []
    for wt, bt in pairs:
        w = tpn_to_entry.get(wt)
        if w is None:
            continue
        if bt == 0:
            rows.append({"board": 0, "white_id": w, "black_id": None, "bye_type": "PAB"})
        else:
            b = tpn_to_entry.get(bt)
            if b is None:
                continue
            games.append({"board": 0, "white_id": w, "black_id": b, "bye_type": ""})

    # Orden de mesas (C.04.2 §3.6)
    games.sort(key=lambda g: _pair_key(g, recs, tpn_of))
    for i, g in enumerate(games, start=1):
        g["board"] = i
    rows.extend(games)
    rows.sort(key=lambda r: (0 if r["board"] else 1, r["bye_type"], r["white_id"]))
    return rows


def pair_league_round(tid: int, round_no: int) -> list[dict]:
    t = db.get_tournament(tid)
    entries = sorted(db.list_entries(tid), key=lambda e: (int(e.get("tpn") or 0), e["id"]))
    # Solo jugadores presentes en la liga (no retirados)
    active = [e for e in entries if not (e.get("withdrawn_round") and int(e["withdrawn_round"]) <= 1)]
    if len(active) < 2:
        raise PairingError("Hacen falta al menos 2 jugadores para la liga.")
    ids = [e["id"] for e in active]
    double = bool(int(t.get("double_round") or 0))
    schedule = league.build_schedule(ids, double)
    total = len(schedule)
    if int(t.get("rounds") or 0) != total:
        db.update_tournament(tid, rounds=total)
    if round_no > total:
        raise PairingError("La liga ya tiene todas sus rondas.")
    rows = []
    for i, g in enumerate(schedule[round_no - 1], start=1):
        if g.get("bye_id") is not None:
            rows.append({"board": 0, "white_id": g["bye_id"], "black_id": None, "bye_type": "LBYE"})
        else:
            rows.append({"board": i, "white_id": g["white_id"], "black_id": g["black_id"], "bye_type": ""})
    rows.sort(key=lambda r: (0 if r["board"] else 1, r["board"]))
    return rows


def generate_next_round(tid: int) -> int:
    """Empareja la siguiente ronda y la guarda. Devuelve el número de ronda."""
    t = db.get_tournament(tid)
    if not t:
        raise PairingError("Torneo no encontrado.")
    current = int(t.get("current_round") or 0)
    if t["type"] == "liga" and current == 0:
        db.assign_tpns(tid)
    if current > 0 and not db.round_complete(tid, current):
        raise PairingError(f"Antes falta cerrar los resultados de la ronda {current}.")
    round_no = current + 1
    if t["type"] == "suizo":
        if int(t.get("rounds") or 0) > 0 and round_no > int(t["rounds"]):
            raise PairingError("El torneo ya ha disputado todas sus rondas.")
        rows = pair_swiss_round(tid, round_no)
    else:
        rows = pair_league_round(tid, round_no)
    db.save_round_pairings(tid, round_no, rows)
    db.update_tournament(tid, current_round=round_no,
                         status="en_curso")
    return round_no


def undo_last_round(tid: int) -> None:
    t = db.get_tournament(tid)
    current = int(t.get("current_round") or 0)
    if current <= 0:
        raise PairingError("No hay rondas emparejadas.")
    rows = db.list_pairings(tid, current)
    if any(p.get("result") for p in rows):
        raise PairingError("No se puede deshacer una ronda con resultados.")
    db.delete_round_pairings(tid, current)
    db.update_tournament(tid, current_round=current - 1,
                         status="inscripcion" if current - 1 == 0 else "en_curso")
