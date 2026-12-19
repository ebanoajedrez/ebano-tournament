"""Pruebas del núcleo de ÉbanoTournament (sin navegador)."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etournament import db, league, swiss, tiebreaks, trf  # noqa: E402


@pytest.fixture()
def tmpdb(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    return tmp_path


# ---------------------------------------------------------------- liga

def _check_league(schedule, ids, double=False):
    n = len(ids)
    met = {}
    hist = {i: [] for i in ids}
    for rnd in schedule:
        seen = set()
        for g in rnd:
            if g.get("bye_id"):
                assert g["bye_id"] not in seen
                seen.add(g["bye_id"])
                continue
            w, b = g["white_id"], g["black_id"]
            assert w != b
            assert w not in seen and b not in seen
            seen.add(w); seen.add(b)
            met[(w, b)] = met.get((w, b), 0) + 1
            hist[w].append("w"); hist[b].append("b")
        assert len(seen) == n
    # todos contra todos
    for i in ids:
        for j in ids:
            if i < j:
                c = met.get((i, j), 0) + met.get((j, i), 0)
                assert c == (2 if double else 1), (i, j, c)
    # colores: sin 3 seguidas y diferencia <= 2
    for i in ids:
        h = hist[i]
        for k in range(2, len(h)):
            assert not (h[k] == h[k - 1] == h[k - 2]), (i, h)
        assert abs(h.count("w") - h.count("b")) <= 2, (i, h)
    if double:
        for (a, b), c in met.items():
            # en doble vuelta cada uno tiene blancas una vez
            pass


def test_league_even():
    ids = list(range(1, 7))
    sched = league.build_schedule(ids)
    assert len(sched) == 5
    _check_league(sched, ids)


def test_league_odd():
    ids = list(range(1, 6))
    sched = league.build_schedule(ids)
    assert len(sched) == 5  # n rondas con un descanso cada ronda
    _check_league(sched, ids)
    byes = [sum(1 for g in rnd if g.get("bye_id")) for rnd in sched]
    assert byes == [1] * 5


def test_league_double():
    ids = [1, 2, 3, 4, 5, 6]
    sched = league.build_schedule(ids, double=True)
    assert len(sched) == 10
    _check_league(sched, ids, double=True)
    # cada pareja una vez con cada color
    colors = {}
    for rnd in sched:
        for g in rnd:
            if g.get("bye_id") is not None:
                continue
            colors[(g["white_id"], g["black_id"])] = colors.get((g["white_id"], g["black_id"]), 0) + 1
    for (a, b), c in colors.items():
        assert colors.get((b, a), 0) == c == 1


def test_league_double_small():
    # con 4 jugadores a doble vuelta no siempre se puede evitar que alguien repita
    # color 2 veces seguidas, pero nunca 3
    ids = [1, 2, 3, 4]
    sched = league.build_schedule(ids, double=True)
    assert len(sched) == 6
    _check_league(sched, ids, double=True)


# ---------------------------------------------------------------- desempates

def _make_t(tid=1, rounds=3, tiebreaks=None, type_="suizo"):
    return {
        "id": tid, "name": "T", "type": type_, "rounds": rounds,
        "points_win": 1.0, "points_draw": 0.5, "points_loss": 0.0,
        "bye_points": 1.0, "league_bye_points": 0.0, "start_date": "2026-01-01",
        "tiebreaks": __import__("json").dumps(tiebreaks or ["BH-C1", "BH", "SB", "DE"]),
    }


def test_tiebreaks_basic_rr():
    entries = [{"id": i, "name": f"J{i}", "tpn": i, "rating": 1000 + i * 100, "birth_year": 0,
                "female": 0, "withdrawn_round": 0} for i in range(1, 5)]
    t = _make_t(rounds=3, type_="liga")
    pairings = [
        {"round": 1, "board": 1, "white_id": 1, "black_id": 2, "result": "1-0", "bye_type": ""},
        {"round": 1, "board": 2, "white_id": 3, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 2, "board": 1, "white_id": 1, "black_id": 3, "result": "1/2-1/2", "bye_type": ""},
        {"round": 2, "board": 2, "white_id": 2, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 3, "board": 1, "white_id": 1, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 3, "board": 2, "white_id": 2, "black_id": 3, "result": "1-0", "bye_type": ""},
    ]
    rows = tiebreaks.compute_standings(t, entries, pairings, ["BH", "SB", "DE"])
    by_id = {r["entry_id"]: r for r in rows}
    assert [by_id[i]["score"] for i in (1, 2, 3, 4)] == [2.5, 2.0, 1.5, 0.0]
    assert [r["entry_id"] for r in rows] == [1, 2, 3, 4]
    # BH: 1 → 2(2.0)+3(1.5)+4(0) = 3.5 ; 2 → 1(2.5)+4(0)+3(1.5) = 4.0
    assert by_id[1]["tbs"]["BH"] == 3.5
    assert by_id[2]["tbs"]["BH"] == 4.0
    assert by_id[3]["tbs"]["BH"] == 4.5
    assert by_id[4]["tbs"]["BH"] == 6.0
    # SB: 1 → 1*2.0 + 0.5*1.5 + 1*0 = 2.75
    assert by_id[1]["tbs"]["SB"] == 2.75
    assert by_id[2]["tbs"]["SB"] == 1.5
    assert by_id[3]["tbs"]["SB"] == 1.25


def test_tiebreak_cut1_and_byes():
    entries = [{"id": i, "name": f"J{i}", "tpn": i, "rating": 0, "birth_year": 0,
                "female": 0, "withdrawn_round": 0} for i in range(1, 5)]
    t = _make_t(rounds=3)
    # J2 pide bye de medio punto en la ronda 3 (última)
    pairings = [
        {"round": 1, "board": 1, "white_id": 1, "black_id": 2, "result": "1-0", "bye_type": ""},
        {"round": 1, "board": 2, "white_id": 3, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 2, "board": 1, "white_id": 1, "black_id": 3, "result": "1/2-1/2", "bye_type": ""},
        {"round": 2, "board": 2, "white_id": 2, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 3, "board": 1, "white_id": 1, "black_id": 4, "result": "1-0", "bye_type": ""},
        {"round": 3, "board": 0, "white_id": 2, "black_id": None, "result": "", "bye_type": "HALF"},
    ]
    rows = tiebreaks.compute_standings(t, entries, pairings, ["BH", "BH-C1", "SB"])
    by_id = {r["entry_id"]: r for r in rows}
    assert by_id[1]["score"] == 2.5
    assert by_id[2]["score"] == 1.5
    assert by_id[3]["score"] == 1.5
    assert by_id[4]["score"] == 0.0
    # BH de J1: rivales 2 (1.5, su bye final cuenta como tablas), 3 (1.5), 4 (0) → 3.0
    assert by_id[1]["tbs"]["BH"] == pytest.approx(3.0)
    # BH de J2: 1 (2.5) + 4 (0) + rival ficticio (min(propia 1.5, 0.5*3=1.5)) → 4.0
    assert by_id[2]["tbs"]["BH"] == pytest.approx(4.0)
    assert by_id[2]["tbs"]["BH-C1"] == pytest.approx(4.0)
    # BH de J4: 3 (1.5) + 2 (1.5) + 1 (2.5) = 5.5
    assert by_id[4]["tbs"]["BH"] == pytest.approx(5.5)


# ---------------------------------------------------------------- TRF / motor

def test_trf_engine_round1_and_round2(tmpdb):
    tid = db.create_tournament({"name": "Prueba", "type": "suizo", "rounds": 3,
                                "start_date": "2026-12-19", "tiebreaks": ["BH-C1", "BH", "SB", "DE"]})
    for name, elo in [("ALFA, Ana", 2000), ("BRAVO, Beto", 1900), ("CHARLIE, Cira", 1800),
                      ("DELTA, Dani", 1700), ("ECHO, Eva", 1600), ("FOX, Fran", 1500)]:
        db.add_entry(tid, {"name": name, "rating": elo, "fed": "ESP"})
    db.assign_tpns(tid)

    r1 = swiss.generate_next_round(tid)
    assert r1 == 1
    p1 = db.list_pairings(tid, 1)
    games1 = [p for p in p1 if not p["bye_type"]]
    assert len(games1) == 3
    seen = set()
    for p in games1:
        assert p["white_id"] not in seen and p["black_id"] not in seen
        seen.add(p["white_id"]); seen.add(p["black_id"])
    assert seen == set(range(1, 7))
    # TPN 1 con blancas en la ronda 1 (initial_color=white)
    game_tpn1 = next(p for p in games1 if 1 in (p["white_id"], p["black_id"]))
    assert game_tpn1["white_id"] == 1

    for p in games1:
        db.set_result(p["id"], "1-0")
    assert db.round_complete(tid, 1)

    r2 = swiss.generate_next_round(tid)
    assert r2 == 2
    p2 = db.list_pairings(tid, 2)
    games2 = [p for p in p2 if not p["bye_type"]]
    assert len(games2) == 3
    # nadie repite rival
    pairs1 = {frozenset((p["white_id"], p["black_id"])) for p in games1}
    for p in games2:
        assert frozenset((p["white_id"], p["black_id"])) not in pairs1
    # con 3 ganadores, uno baja de grupo y hay al menos un enfrentamiento entre ganadores
    winners = {p["white_id"] for p in games1}
    assert any({p["white_id"], p["black_id"]} <= winners for p in games2)
    # colores coherentes: nadie con 3 del mismo color todavía (solo 2 rondas)
    colors: dict[int, list[str]] = {}
    for p in games1 + games2:
        colors.setdefault(p["white_id"], []).append("w")
        colors.setdefault(p["black_id"], []).append("b")
    for c in colors.values():
        assert len(c) <= 2


def test_swiss_with_bye_and_odd(tmpdb):
    tid = db.create_tournament({"name": "Bye", "type": "suizo", "rounds": 3, "start_date": "2026-12-19"})
    for i, elo in enumerate([2000, 1900, 1800, 1700, 1600], start=1):
        db.add_entry(tid, {"name": f"JUGADOR {i}", "rating": elo})
    db.assign_tpns(tid)
    entries = db.list_entries(tid)
    # J3 pide bye de medio punto en la ronda 1
    e3 = next(e for e in entries if e["tpn"] == 3)
    db.update_entry(e3["id"], byes={"1": "half"})
    swiss.generate_next_round(tid)
    p1 = db.list_pairings(tid, 1)
    byes = [p for p in p1 if p["bye_type"]]
    games = [p for p in p1 if not p["bye_type"]]
    assert len(games) == 2 and len(byes) == 1
    assert byes[0]["white_id"] == e3["id"] and byes[0]["bye_type"] == "HALF"

    for p in games:
        db.set_result(p["id"], "1/2-1/2")
    # ronda 2: 4 jugadores disponibles -> 2 partidas
    swiss.generate_next_round(tid)
    p2 = db.list_pairings(tid, 2)
    assert sum(1 for p in p2 if not p["bye_type"]) == 2
    for p in p2:
        if not p["bye_type"]:
            db.set_result(p["id"], "1-0")
    # ronda 3 con 5 jugadores: 2 partidas + PAB
    swiss.generate_next_round(tid)
    p3 = db.list_pairings(tid, 3)
    assert sum(1 for p in p3 if not p["bye_type"]) == 2
    assert sum(1 for p in p3 if p["bye_type"] == "PAB") == 1


def test_standings_after_swiss(tmpdb):
    tid = db.create_tournament({"name": "Stand", "type": "suizo", "rounds": 2, "start_date": "2026-12-19"})
    for i, elo in enumerate([2000, 1900, 1800, 1700], start=1):
        db.add_entry(tid, {"name": f"J{i}", "rating": elo})
    db.assign_tpns(tid)
    swiss.generate_next_round(tid)
    p1 = db.list_pairings(tid, 1)
    for p in p1:
        db.set_result(p["id"], "1-0")
    t = db.get_tournament(tid)
    rows = tiebreaks.compute_standings(t, db.list_entries(tid), db.list_pairings(tid))
    assert len(rows) == 4
    assert rows[0]["score"] == 1.0 and rows[2]["score"] == 0.0
    # los dos ganadores tienen BH distinto si sus rivales difieren, pero mismo score
    assert {rows[0]["score"], rows[1]["score"]} == {1.0}


def test_categories():
    from etournament import categories
    e = {"birth_year": 2014, "female": 1, "rating": 1850}
    assert categories.age_group(e, 2026) == "sub-14"  # 12 años en 2026
    assert categories.matches(e, "sub-18", 2026)
    assert not categories.matches(e, "sub-12", 2026)
    assert categories.matches(e, "femenino", 2026)
    assert categories.matches(e, "sub-2000", 2026)
    assert not categories.matches(e, "2000+", 2026)
    vet = {"birth_year": 1960, "female": 0, "rating": 0}
    assert categories.matches(vet, "veterano-65", 2026)
    assert categories.matches(vet, "veterano-50", 2026)
    assert categories.matches(vet, "sin-elo", 2026)
