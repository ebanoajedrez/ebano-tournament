"""TRF (Tournament Report File) para el motor bbpPairings y para FIDE/FEDA."""
from __future__ import annotations

import re
import unicodedata

from . import tiebreaks


def _ascii(text: str) -> str:
    t = unicodedata.normalize("NFD", text or "")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.encode("ascii", "ignore").decode("ascii")


def _score_str(score: float) -> str:
    return f"{score:>4.1f}"


def _blank_line() -> list[str]:
    return [" "] * 91


def _player_line(tpn: int, entry: dict, score: float, rounds: list[tuple[str, str, str, int]],
                 full: bool = False) -> str:
    """Línea 001. `rounds`: tuplas (opp_tpn|0, color, resultado, opp_tpn_original)."""
    b = _blank_line()
    b[0:3] = list("001")
    b[4:8] = list(f"{tpn:>4}")
    if full:
        b[9] = "f" if entry.get("female") else "m"
        title = (entry.get("title") or "").upper()[:3]
        b[10:13] = list(title.ljust(3)[:3])
        name = _ascii(entry.get("name") or "")[:33]
        b[14:47] = list(name.ljust(33)[:33])
        b[48:52] = list(f"{int(entry.get('rating') or 0):>4}")
        b[53:56] = list((entry.get("fed") or "").upper()[:3].ljust(3))
        b[57:70] = list((entry.get("fide_id") or "")[:13].ljust(13))
        by = int(entry.get("birth_year") or 0)
        b[71:79] = list((f"{by:04d}/01/01" if by else "").ljust(8)[:8])
    else:
        b[10:13] = list((entry.get("title") or "").upper()[:3].ljust(3))
        name = _ascii(entry.get("name") or "")[:33]
        b[14:47] = list(name.ljust(33)[:33])
        b[48:52] = list(f"{int(entry.get('rating') or 0):>4}")
        b[53:56] = list((entry.get("fed") or "").upper()[:3].ljust(3))
    b[80:84] = list(_score_str(score))
    b[85:91] = list("      ")
    s = "".join(b)
    for opp_tpn, color, result, _orig in rounds:
        opp = "0000" if str(opp_tpn).strip() in ("", "0", "0000") else f"{int(opp_tpn):>4}"
        # Cada ronda ocupa un bloque fijo de 10 caracteres: opp(4), espacio, color, espacio,
        # resultado, espacio y espacio. El motor avanza de 10 en 10.
        s += f"{opp} {color} {result}  "
    return s


def _rounds_for_entry(entry: dict, rec: dict, t: dict, upto: int) -> tuple[float, list[tuple[str, str, str, int]]]:
    """Traduce el historial de una entrada a columnas TRF de las rondas 1..upto."""
    win = float(t.get("points_win", 1.0))
    loss = float(t.get("points_loss", 0.0))
    out = []
    entry_by_id = entry  # noqa: F841 (legibilidad)
    for r in range(1, upto + 1):
        kind = rec["kind"].get(r)
        if kind is None:
            out.append(("0000", "-", "Z", 0))
            continue
        if kind == "game":
            opp_id = rec["opp"].get(r)
            opp_tpn = rec.get("_tpn_of", {}).get(opp_id, 0)
            pts = rec["pts"].get(r, 0.0)
            if pts >= win - 1e-9:
                res = "1"
            elif pts <= loss + 1e-9:
                res = "0"
            else:
                res = "="
            out.append((f"{opp_tpn:>4}", rec["color"].get(r) or "w", res, opp_tpn))
        elif kind == "forfeit_win":
            opp_id = rec["opp"].get(r)
            opp_tpn = rec.get("_tpn_of", {}).get(opp_id, 0)
            out.append((f"{opp_tpn:>4}", rec["color"].get(r) or "w", "+", opp_tpn))
        elif kind == "forfeit_loss":
            opp_id = rec["opp"].get(r)
            opp_tpn = rec.get("_tpn_of", {}).get(opp_id, 0)
            out.append((f"{opp_tpn:>4}", rec["color"].get(r) or "w", "-", opp_tpn))
        elif kind == "pab":
            out.append(("0000", "-", "+", 0))
        elif kind == "half":
            out.append(("0000", "-", "=", 0))
        else:
            out.append(("0000", "-", "Z", 0))
    return rec["score"], out


def build_engine_trf(t: dict, entries: list[dict], pairings: list[dict], round_no: int) -> str:
    """TRF de entrada para bbpPairings: historial hasta round_no-1 y ausencias de round_no."""
    recs, last_round = tiebreaks.build_records(t, entries, pairings)
    tpn_of = {e["id"]: int(e.get("tpn") or 0) for e in entries}
    for rec in recs.values():
        rec["_tpn_of"] = tpn_of

    ordered = sorted(entries, key=lambda e: (int(e.get("tpn") or 0), e["id"]))
    rounds_total = int(t.get("rounds") or 0) or (round_no if round_no > 1 else 0)
    header = [f"012 {_ascii(t.get('name') or 'Torneo')}"]
    if t.get("city"):
        header.append(f"022 {_ascii(t['city'])}")
    if _fmt_date(t.get("start_date")):
        header.append(f"042 {_fmt_date(t.get('start_date'))}")
    if _fmt_date(t.get("end_date")):
        header.append(f"052 {_fmt_date(t.get('end_date'))}")
    header.append(f"062 {len(ordered)}")
    if t.get("time_control"):
        header.append(f"122 {_ascii(t['time_control'])}")
    if rounds_total:
        header.append(f"XXR {rounds_total}")
    header.append("XXC " + ("white1" if t.get("initial_color", "white") == "white" else "black1"))
    lines = header

    # Ausencias de la ronda a emparejar: byes solicitados y retirados
    absent: list[tuple[str, int]] = []
    for e in ordered:
        tpn = tpn_of[e["id"]]
        bye = (e.get("byes_d") or {}).get(str(round_no))
        if e.get("withdrawn_round") and int(e["withdrawn_round"]) <= round_no:
            absent.append(("Z", tpn))
        elif bye == "half":
            absent.append(("H", tpn))
        elif bye == "zero":
            absent.append(("Z", tpn))
        elif bye == "full":
            absent.append(("F", tpn))
        elif int(e.get("checked_in", 1)) == 0:
            absent.append(("Z", tpn))
    if absent:
        for typ in ("H", "F", "Z"):
            ids = [tp for tt, tp in absent if tt == typ]
            if ids:
                line = "240 " + typ + " " + f"{round_no:>3}" + " " + " ".join(f"{i:>4} " for i in ids)
                lines.append(line.rstrip())

    for e in ordered:
        rec = recs[e["id"]]
        score, rnds = _rounds_for_entry(e, rec, t, round_no - 1)
        lines.append(_player_line(tpn_of[e["id"]], e, score, rnds, full=False))
    return "\n".join(lines) + "\n"


def _fmt_date(s: str | None) -> str:
    if not s:
        return ""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s.strip())
    if m:
        return f"{m.group(1)}/{m.group(2)}/{m.group(3)}"
    return ""


def export_trf26(t: dict, entries: list[dict], pairings: list[dict]) -> str:
    """TRF completo (estilo TRF16/26 con campos de identificación) para FIDE/FEDA."""
    recs, last_round = tiebreaks.build_records(t, entries, pairings)
    tpn_of = {e["id"]: int(e.get("tpn") or 0) for e in entries}
    for rec in recs.values():
        rec["_tpn_of"] = tpn_of
    ordered = sorted(entries, key=lambda e: (int(e.get("tpn") or 0), e["id"]))
    tied = [e for e in ordered if e.get("title")]
    lines = [
        f"012 {_ascii(t.get('name') or 'Torneo')}",
        f"022 {_ascii(t.get('city') or '')}".rstrip(),
        f"032 {_ascii(t.get('fed') or 'ESP')}".rstrip(),
        f"042 {_fmt_date(t.get('start_date'))}".rstrip(),
        f"052 {_fmt_date(t.get('end_date'))}".rstrip(),
        f"062 {len(ordered)}",
        f"072 {len(tied)}",
        f"092 {_ascii('Swiss' if t.get('type') == 'suizo' else 'Round Robin')}",
        f"122 {_ascii(t.get('time_control') or '')}".rstrip(),
        f"XXR {int(t.get('rounds') or 0)}",
        "XXC " + ("white1" if t.get("initial_color", "white") == "white" else "black1"),
    ]
    lines = [ln for ln in lines if ln.strip() and not ln.endswith(" ")]
    for tp in ("H", "Z"):
        pass
    for e in ordered:
        rec = recs[e["id"]]
        score, rnds = _rounds_for_entry(e, rec, t, int(t.get("rounds") or last_round))
        lines.append(_player_line(tpn_of[e["id"]], e, score, rnds, full=True))
    return "\n".join(lines) + "\n"
