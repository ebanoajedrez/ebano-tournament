"""Clasificación y desempates FIDE (C.07, versión vigente 2026).

Incluye:
- Puntuación con byes (PAB, medio punto, cero) e incomparecencias.
- Desempates: BH (con Cut-1/Cut-2/Median-1/Median-2), SB (y Cut-1),
  DE, PS, WIN, WON, BPG, BWG, ARO, TPN, RTNG.
- Gestión de rondas no jugadas en suizo (C.07 §16) de forma aproximada:
  * para el cálculo de los rivales, los byes solicitados al final (o seguidos
    solo de rondas no voluntarias) cuentan como tablas;
  * para el propio cálculo, cada ronda no jugada se valora contra un rival
    ficticio con la propia puntuación (con los topes del §16.4).
"""
from __future__ import annotations

import math
from typing import Iterable

from . import categories

TIEBREAK_LABELS = {
    "BH": "Buchholz",
    "BH-C1": "Buchholz Cut-1",
    "BH-C2": "Buchholz Cut-2",
    "BH-M1": "Buchholz Mediano-1",
    "BH-M2": "Buchholz Mediano-2",
    "SB": "Sonneborn-Berger",
    "SB-C1": "Sonneborn-Berger Cut-1",
    "DE": "Encuentro directo",
    "PS": "Puntuación progresiva",
    "WIN": "Número de victorias",
    "WON": "Partidas ganadas",
    "BPG": "Partidas con negras",
    "BWG": "Victorias con negras",
    "ARO": "Media Elo de rivales",
    "TPN": "Dorsal (TPN)",
    "RTNG": "Elo",
}

TIEBREAK_ORDER = ["BH-C1", "BH", "BH-C2", "BH-M1", "BH-M2", "SB", "SB-C1", "DE",
                  "PS", "WIN", "WON", "BPG", "BWG", "ARO", "TPN", "RTNG"]

RESULT_POINTS = {
    "1-0": ("w", "l"),
    "0-1": ("l", "w"),
    "1/2-1/2": ("d", "d"),
    "1-0F": ("fw", "fl"),
    "0-1F": ("fl", "fw"),
    "0-0": ("fl", "fl"),   # ambos ausentes (p. ej. dos retirados en liga)
}


def _points_for(outcome: str, t: dict) -> float:
    if outcome == "w" or outcome == "fw":
        return float(t.get("points_win", 1.0))
    if outcome == "d":
        return float(t.get("points_draw", 0.5))
    return float(t.get("points_loss", 0.0))


def build_records(t: dict, entries: list[dict], pairings: list[dict]) -> tuple[dict, int]:
    """Devuelve (records por id de entrada, última ronda con datos)."""
    total_rounds = int(t.get("rounds") or 0)
    by_id = {e["id"]: e for e in entries}
    recs = {}
    for e in entries:
        recs[e["id"]] = {
            "entry": e, "pts": {}, "kind": {}, "opp": {}, "color": {},
            "score": 0.0, "withdrawn": int(e.get("withdrawn_round") or 0),
        }

    max_round = 0
    for p in pairings:
        r = int(p["round"])
        bye = p.get("bye_type") or ""
        if bye:
            eid = p.get("white_id")
            if eid not in recs:
                continue
            if bye == "PAB":
                pts, kind = float(t.get("bye_points", 1.0)), "pab"
            elif bye == "LBYE":
                pts, kind = float(t.get("league_bye_points", 0.0)), "pab"
            elif bye == "FULL":
                pts, kind = float(t.get("bye_points", 1.0)), "pab"
            elif bye == "HALF":
                pts, kind = float(t.get("points_win", 1.0)) * 0.5, "half"
            else:
                pts, kind = 0.0, "zero"
            recs[eid]["pts"][r] = pts
            recs[eid]["kind"][r] = kind
            recs[eid]["opp"][r] = None
            recs[eid]["color"][r] = None
            max_round = max(max_round, r)
            continue
        res = (p.get("result") or "").strip()
        w, b = p.get("white_id"), p.get("black_id")
        if not res or w not in recs or b not in recs or res not in RESULT_POINTS:
            continue
        ow, ob = RESULT_POINTS[res]
        kw = "game" if res in ("1-0", "0-1", "1/2-1/2") else ("forfeit_win" if ow == "fw" else "forfeit_loss")
        kb = "game" if res in ("1-0", "0-1", "1/2-1/2") else ("forfeit_win" if ob == "fw" else "forfeit_loss")
        recs[w]["pts"][r] = _points_for(ow, t)
        recs[w]["kind"][r] = kw
        recs[w]["opp"][r] = b
        recs[w]["color"][r] = "w"
        recs[b]["pts"][r] = _points_for(ob, t)
        recs[b]["kind"][r] = kb
        recs[b]["opp"][r] = w
        recs[b]["color"][r] = "b"
        max_round = max(max_round, r)

    # Retirados: desde su ronda de retirada, bye de cero puntos (no jugado)
    for eid, rec in recs.items():
        wd = rec["withdrawn"]
        if wd and wd <= total_rounds:
            for r in range(wd, total_rounds + 1):
                if r not in rec["pts"] and r <= max_round:
                    rec["pts"][r] = 0.0
                    rec["kind"][r] = "zero"
                    rec["opp"][r] = None
                    rec["color"][r] = None
        rec["score"] = round(sum(rec["pts"].values()), 4)
    return recs, max_round


def _is_vur(kind: str | None) -> bool:
    """Ronda no jugada voluntaria: bye solicitado o derrota por incomparecencia."""
    return kind in ("half", "zero", "forfeit_loss", "absent")


def adjusted_opponent_scores(t: dict, recs: dict, last_round: int) -> dict:
    """Puntuación de cada jugador tal como la ven sus rivales (C.07 §16.3)."""
    out = {}
    draw = float(t.get("points_draw", 0.5))
    for eid, rec in recs.items():
        s = rec["score"]
        for r, kind in rec["kind"].items():
            if kind not in ("half", "zero"):
                continue
            later = [rec["kind"].get(rr) for rr in range(r + 1, last_round + 1)]
            # categoría 16.2.5: sin ninguna ronda posterior no-VUR (o en la última ronda)
            if r == last_round or all(_is_vur(k) for k in later):
                s += draw - rec["pts"].get(r, 0.0)
        out[eid] = round(s, 4)
    return out


def _apply_modifier(contribs: list[float], mod: str) -> float:
    vals = sorted(contribs)
    if mod == "C1":
        vals = vals[1:] if len(vals) > 1 else vals
    elif mod == "C2":
        vals = vals[2:] if len(vals) > 2 else vals
    elif mod == "M1":
        vals = vals[1:-1] if len(vals) > 2 else vals
    elif mod == "M2":
        vals = vals[2:-2] if len(vals) > 4 else vals
    return round(sum(vals), 4)


def _empty_tbs() -> dict:
    return {k: 0.0 for k in ("BH", "BH-C1", "BH-C2", "BH-M1", "BH-M2", "SB", "SB-C1",
                             "DE", "PS", "WIN", "WON", "BPG", "BWG", "ARO", "TPN", "RTNG")}


def compute_values(t: dict, entries: list[dict], pairings: list[dict]) -> tuple[dict, dict, dict, int]:
    """Calcula los valores de todos los desempates por jugador.

    Devuelve (recs, adj, values, last_round).
    """
    recs, last_round = build_records(t, entries, pairings)
    adj = adjusted_opponent_scores(t, recs, last_round)
    total_rounds = int(t.get("rounds") or max(last_round, 1))
    draw = float(t.get("points_draw", 0.5))
    win = float(t.get("points_win", 1.0))
    values: dict = {}

    for eid, rec in recs.items():
        own_score = rec["score"]
        bh_contribs: list[float] = []
        sb_contribs: list[float] = []
        ps = 0.0
        cumulative = 0.0
        wins = won = bpg = bwg = 0
        opp_ratings: list[int] = []

        for r in range(1, last_round + 1):
            kind = rec["kind"].get(r)
            pts = rec["pts"].get(r, 0.0)
            if kind is None:
                continue
            cumulative += pts
            ps += cumulative
            if pts >= win - 1e-9:
                wins += 1
            if kind == "game":
                opp = rec["opp"].get(r)
                opp_val = adj.get(opp, 0.0)
                if pts >= win - 1e-9:
                    won += 1
                if rec["color"].get(r) == "b":
                    bpg += 1
                    if pts >= win - 1e-9:
                        bwg += 1
                opp_entry = recs[opp]["entry"] if opp in recs else None
                if opp_entry and (opp_entry.get("rating") or 0) > 0:
                    opp_ratings.append(int(opp_entry["rating"]))
            elif kind in ("forfeit_win", "forfeit_loss"):
                opp = rec["opp"].get(r)
                opp_val = adj.get(opp, 0.0) if opp in adj else 0.0
                opp_val = min(own_score, opp_val) if opp is not None else min(own_score, draw * total_rounds)
            else:  # pab / half / zero
                cap = draw * total_rounds
                opp_val = min(own_score, cap)
            bh_contribs.append(round(opp_val, 4))
            sb_contribs.append(round(pts * opp_val, 4))

        v = _empty_tbs()
        v["BH"] = _apply_modifier(bh_contribs, "")
        v["BH-C1"] = _apply_modifier(bh_contribs, "C1")
        v["BH-C2"] = _apply_modifier(bh_contribs, "C2")
        v["BH-M1"] = _apply_modifier(bh_contribs, "M1")
        v["BH-M2"] = _apply_modifier(bh_contribs, "M2")
        v["SB"] = _apply_modifier(sb_contribs, "")
        v["SB-C1"] = _apply_modifier(sb_contribs, "C1")
        v["PS"] = round(ps, 4)
        v["WIN"] = float(wins)
        v["WON"] = float(won)
        v["BPG"] = float(bpg)
        v["BWG"] = float(bwg)
        v["ARO"] = float(math.floor(sum(opp_ratings) / len(opp_ratings) + 0.5)) if opp_ratings else 0.0
        v["TPN"] = float(-int(rec["entry"].get("tpn") or 0))
        v["RTNG"] = float(rec["entry"].get("rating") or 0)
        values[eid] = v
    return recs, adj, values, last_round


def _direct_encounter(eid: int, group: list[int], recs: dict) -> float:
    gset = set(group)
    s = 0.0
    rec = recs[eid]
    for r, kind in rec["kind"].items():
        if kind == "game" and rec["opp"].get(r) in gset:
            s += rec["pts"].get(r, 0.0)
    return round(s, 4)


def _rank_group(group: list[int], tbs: list[str], values: dict, recs: dict) -> list[int]:
    if len(group) <= 1:
        return list(group)
    if not tbs:
        return sorted(group, key=lambda e: (int(recs[e]["entry"].get("tpn") or 0), recs[e]["entry"]["name"]))
    tb = tbs[0]
    if tb == "DE":
        vals = {e: _direct_encounter(e, group, recs) for e in group}
    else:
        vals = {e: values[e].get(tb, 0.0) for e in group}
    ordered = sorted(group, key=lambda e: (-vals[e], int(recs[e]["entry"].get("tpn") or 0) or 9999))
    chunks: list[list[int]] = []
    for e in ordered:
        if chunks and abs(vals[e] - vals[chunks[-1][0]]) < 1e-9:
            chunks[-1].append(e)
        else:
            chunks.append([e])
    out: list[int] = []
    for ch in chunks:
        out += _rank_group(ch, tbs[1:], values, recs)
    return out


def compute_standings(t: dict, entries: list[dict], pairings: list[dict],
                      tiebreaks: list[str] | None = None,
                      filter_slug: str | None = None,
                      custom: list[dict] | None = None) -> list[dict]:
    """Clasificación ordenada con desempates.

    Cada fila: position, entry, score, tbs (dict), colors (str), opponents (list), category.
    """
    if tiebreaks is None:
        try:
            import json
            tiebreaks = json.loads(t.get("tiebreaks") or "[]")
        except Exception:
            tiebreaks = []
    recs, adj, values, last_round = compute_values(t, entries, pairings)
    total_rounds = int(t.get("rounds") or 0)
    season = _season(t)

    ids = [e["id"] for e in entries]
    if filter_slug and filter_slug not in ("todos", ""):
        ids = [eid for eid in ids
               if categories.matches(recs[eid]["entry"], filter_slug, season, custom)]

    # Agrupar por puntuación
    by_score: dict[float, list[int]] = {}
    for eid in sorted(ids, key=lambda e: (-recs[e]["score"], int(recs[e]["entry"].get("tpn") or 0) or 9999)):
        by_score.setdefault(recs[eid]["score"], []).append(eid)

    ranked: list[int] = []
    for sc in sorted(by_score, reverse=True):
        ranked += _rank_group(by_score[sc], tiebreaks, values, recs)

    rows = []
    for pos, eid in enumerate(ranked, start=1):
        rec = recs[eid]
        colors = []
        opps = []
        for r in range(1, last_round + 1):
            kind = rec["kind"].get(r)
            if kind is None:
                colors.append("·")
            elif kind == "game" or kind.startswith("forfeit"):
                colors.append("B" if rec["color"].get(r) == "b" else "N")
                opps.append(rec["opp"].get(r))
            elif kind == "pab":
                colors.append("P")
                opps.append(None)
            elif kind in ("half", "zero"):
                colors.append("D")
                opps.append(None)
            else:
                colors.append("·")
                opps.append(None)
        rows.append({
            "position": pos,
            "entry": rec["entry"],
            "entry_id": eid,
            "score": rec["score"],
            "tbs": values[eid],
            "colors": "".join(colors),
            "opponents": opps,
            "category": categories.age_group_label(rec["entry"], season),
            "labels": categories.labels(rec["entry"], season, custom),
        })
    return rows


def filter_groups(custom: list[dict] | None = None, enabled: list[str] | None = None) -> list[dict]:
    """Agrupa los filtros (incorporados activados + categorías propias) para menús desplegables."""
    groups: dict[str, list[dict]] = {}
    for f in categories.filters_all(custom, enabled):
        groups.setdefault(f["group"], []).append(f)
    return [{"name": k, "items": v} for k, v in groups.items()]


def _season(t: dict) -> int:
    sd = (t.get("start_date") or "").strip()
    if len(sd) >= 4 and sd[:4].isdigit():
        return int(sd[:4])
    from datetime import date
    return date.today().year
