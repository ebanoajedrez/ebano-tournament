"""Pruebas de la interfaz web (admin y públicas) con el cliente de pruebas."""
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etournament import db, web  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "web.db")
    db.init_db()
    monkeypatch.setattr(web, "SERVER_PORT", 8099)
    return TestClient(web.app, follow_redirects=True)


def _crear_torneo(client, tipo="suizo", rounds="3", rhythm="clasico", tbs=None):
    tbs = tbs if tbs is not None else ["BH-C1", "BH", "SB", "DE"]
    data = {
        "name": "Torneo de Prueba", "type": tipo, "rounds": rounds, "start_date": "2026-12-19",
        "end_date": "2026-12-19", "venue": "Club Ébano", "city": "Tenerife", "time_control": "10+5",
        "rhythm": rhythm, "initial_color": "white",
        "double_round": "", "league_bye_points": "0", "bye_points": "1",
    }
    for i, tb in enumerate(tbs, start=1):
        data[f"tb{i}"] = tb
    r = client.post("/admin/nuevo", data=data)
    assert r.status_code == 200
    m = re.search(r"/admin/torneo/(\d+)/jugadores", str(r.url))
    assert m, r.text[:500]
    return int(m.group(1))


def _add_player(client, tid, name, rating="1800", **extra):
    data = {"name": name, "rating": rating, "fed": "ESP", "checked_in": "1"}
    data.update(extra)
    r = client.post(f"/admin/torneo/{tid}/jugadores", data=data)
    assert r.status_code == 200


def test_flujo_suizo_completo(client):
    tid = _crear_torneo(client, "suizo", "2")
    for i, (n, e) in enumerate([("ALFA, Ana", "2000"), ("BRAVO, Beto", "1900"), ("CIRA, Carla", "1800"),
                                 ("DANI, David", "1700"), ("EVA, Elena", "1600")]):
        _add_player(client, tid, n, e, birth_year=str(2012 - i), female="1" if i % 2 == 0 else "")

    # Página de jugadores y autocompletado (sin red no debe romper)
    r = client.get(f"/admin/torneo/{tid}/jugadores")
    assert r.status_code == 200 and "ALFA, Ana" in r.text

    # Emparejar ronda 1 (5 jugadores: 2 partidas + PAB)
    r = client.post(f"/admin/torneo/{tid}/emparejar")
    assert r.status_code == 200
    assert "Ronda 1" in r.text
    t = db.get_tournament(tid)
    rows = db.list_pairings(tid, 1)
    games = [p for p in rows if not p["bye_type"]]
    byes = [p for p in rows if p["bye_type"]]
    assert len(games) == 2 and len(byes) == 1 and byes[0]["bye_type"] == "PAB"

    # Guardar resultados como 1-0
    data = {f"res_{p['id']}": "1-0" for p in games}
    r = client.post(f"/admin/torneo/{tid}/ronda/1/resultados", data=data)
    assert r.status_code == 200
    assert db.round_complete(tid, 1)

    # Ronda 2
    r = client.post(f"/admin/torneo/{tid}/emparejar")
    assert r.status_code == 200
    rows2 = db.list_pairings(tid, 2)
    games2 = [p for p in rows2 if not p["bye_type"]]
    assert len(games2) == 2
    # nadie repite pareja de la ronda 1
    prev = {frozenset((p["white_id"], p["black_id"])) for p in games}
    for p in games2:
        assert frozenset((p["white_id"], p["black_id"])) not in prev
    data2 = {f"res_{p['id']}": "1/2-1/2" for p in games2}
    client.post(f"/admin/torneo/{tid}/ronda/2/resultados", data=data2)
    assert db.round_complete(tid, 2)

    # Clasificación admin
    r = client.get(f"/admin/torneo/{tid}/clasificacion")
    assert r.status_code == 200 and "Buchholz" in r.text
    # Clasificación filtrada por categoría
    r = client.get(f"/admin/torneo/{tid}/clasificacion?cat=sub-12")
    assert r.status_code == 200

    # Páginas públicas
    token = db.get_tournament(tid)["token"]
    for path in ("", "/clasificacion", "/clasificacion?cat=femenino", "/clasificacion?hasta=1",
                 "/ronda/1", "/ronda/2", "/proximas", "/jugadores", "/cuadro"):
        r = client.get(f"/p/{token}{path}")
        assert r.status_code == 200, (path, r.text[:300])
    assert "tras la ronda 1" in client.get(f"/p/{token}/clasificacion?hasta=1").text
    eid = db.list_entries(tid)[0]["id"]
    r = client.get(f"/p/{token}/jugador/{eid}")
    assert r.status_code == 200 and "Trayectoria" in r.text

    # QR y publicación
    r = client.get(f"/admin/torneo/{tid}/publicar")
    assert r.status_code == 200 and "/qr.svg" in r.text and "/p/" + token in r.text
    r = client.get("/qr.svg", params={"data": f"http://192.168.1.5:8080/p/{token}"})
    assert r.status_code == 200 and "<svg" in r.text
    r = client.get("/qr.png", params={"data": "x"})
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"

    # TRF descargable
    r = client.get(f"/admin/torneo/{tid}/trf")
    assert r.status_code == 200 and "012 Torneo de Prueba" in r.text


def test_flujo_liga(client):
    tid = _crear_torneo(client, "liga", "0")
    for i, n in enumerate(["UNO", "DOS", "TRES", "CUATRO"]):
        _add_player(client, tid, f"{n}, Jugador", str(2000 - i * 100))
    r = client.post(f"/admin/torneo/{tid}/emparejar")
    assert r.status_code == 200
    t = db.get_tournament(tid)
    assert t["rounds"] == 3
    rows = db.list_pairings(tid, 1)
    assert len([p for p in rows if not p["bye_type"]]) == 2
    for p in rows:
        if not p["bye_type"]:
            db.set_result(p["id"], "1-0")
    assert db.round_complete(tid, 1)
    r = client.post(f"/admin/torneo/{tid}/emparejar")
    assert r.status_code == 200
    assert db.list_pairings(tid, 2)


def test_bye_solicitado_y_retirada(client):
    tid = _crear_torneo(client, "suizo", "3")
    for i in range(4):
        _add_player(client, tid, f"JUG {i+1}", str(1900 - i * 50))
    entries = db.list_entries(tid)
    # bye de medio punto en ronda 1 para el jugador con tpn 2
    e2 = next(e for e in entries if e["tpn"] == 2)
    r = client.post(f"/admin/torneo/{tid}/jugador/{e2['id']}",
                    data={"accion": "bye", "round": "1", "tipo": "half"})
    assert r.status_code == 200
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows = db.list_pairings(tid, 1)
    assert any(p["bye_type"] == "HALF" and p["white_id"] == e2["id"] for p in rows)
    # quedan 3 jugadores: 1 partida + un PAB
    games = [p for p in rows if not p["bye_type"]]
    assert len(games) == 1
    assert sum(1 for p in rows if p["bye_type"] == "PAB") == 1
    # retirar un jugador
    e1 = next(e for e in entries if e["tpn"] == 1)
    client.post(f"/admin/torneo/{tid}/jugador/{e1['id']}", data={"accion": "retirar"})
    assert db.get_entry(e1["id"])["withdrawn_round"] == 2  # retirado desde la ronda siguiente
    for p in games:
        db.set_result(p["id"], "1-0")
    # ronda 2: no debe emparejarse el retirado
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows2 = db.list_pairings(tid, 2)
    assert all(e1["id"] not in (p["white_id"], p["black_id"]) for p in rows2)


def test_ritmo_ordena_por_elo_del_ritmo(client):
    # torneo rápido: manda el Elo rápido, no el clásico
    tid = _crear_torneo(client, "suizo", "3", rhythm="rapido", tbs=["SB", "BH"])
    t = db.get_tournament(tid)
    assert t["rhythm"] == "rapido"
    assert db.tournament_tiebreaks(t) == ["SB", "BH"]  # orden de las cajas
    _add_player(client, tid, "CLASICO, Alto", "2200", rating_rapid="1500")
    _add_player(client, tid, "RAPIDO, Alto", "1600", rating_rapid="2100")
    entries = {e["name"]: e for e in db.list_entries(tid)}
    assert entries["RAPIDO, Alto"]["tpn"] == 1
    assert entries["CLASICO, Alto"]["tpn"] == 2
    # la página de jugadores muestra el Elo del ritmo
    r = client.get(f"/admin/torneo/{tid}/jugadores")
    assert "Elo rápido" in r.text and "2100" in r.text
    # clasificación pública carga con el Elo del ritmo
    token = t["token"]
    assert client.get(f"/p/{token}/clasificacion").status_code == 200
    assert client.get(f"/p/{token}/jugadores").status_code == 200


def test_editar_ritmo_y_desempates(client):
    tid = _crear_torneo(client, "suizo", "3", rhythm="clasico", tbs=["BH", "SB"])
    _add_player(client, tid, "UNO, Jugador", "2000", rating_rapid="1700")
    _add_player(client, tid, "DOS, Jugador", "1800", rating_rapid="1900")
    # el clásico manda: UNO es dorsal 1
    e = {x["name"]: x for x in db.list_entries(tid)}
    assert e["UNO, Jugador"]["tpn"] == 1
    r = client.post(f"/admin/torneo/{tid}/editar", data={
        "name": "Torneo de Prueba", "type": "suizo", "rounds": "3", "rhythm": "rapido",
        "start_date": "2026-12-19", "end_date": "2026-12-19", "venue": "", "city": "",
        "time_control": "10+5", "initial_color": "black", "tb1": "DE", "tb2": "BH-C1", "tb3": "",
        "tb4": "", "tb5": "",
    })
    assert r.status_code == 200
    t = db.get_tournament(tid)
    assert t["rhythm"] == "rapido" and t["initial_color"] == "black"
    assert db.tournament_tiebreaks(t) == ["DE", "BH-C1"]
    e = {x["name"]: x for x in db.list_entries(tid)}
    assert e["DOS, Jugador"]["tpn"] == 1  # ahora manda el Elo rápido


def test_aspecto_modo_y_color_en_paginas(client):
    # el selector de modo/color está en la cabecera de admin y de las páginas públicas
    r = client.get("/admin/nuevo")
    assert 'id="modo-btn"' in r.text and 'id="color-sel"' in r.text
    assert "data-modo" in r.text and "et_color" in r.text
    assert "/static/icono.png" in r.text
    css = client.get("/static/app.css").text
    assert 'data-modo="oscuro"' in css and 'data-color="vino"' in css and 'data-color="azul"' in css


def test_parse_fide_html():
    from etournament import fide
    html = '''<table><tbody>
    <tr><td data-label="FIDEID" class="box-div">14200352</td>
    <td data-label="Name"><a href=/profile/14200352 class="found_name">NUÑEZ, Luis</a></td>
    <td data-label="title"> GM </td>
    <td class="flag-wrapper"><img src="/svg/ESP.svg" alt="ESP">ESP</td>
    <td data-label="Rtg">2640</td><td data-label="Rtg">2610</td><td data-label="Rtg">2595</td>
    <td data-label="B-Year">1995</td></tr>
    </tbody></table>'''
    players = fide.parse_search_html(html)
    assert len(players) == 1
    p = players[0]
    assert p["fide_id"] == "14200352" and p["name"] == "NUÑEZ, Luis" and p["fed"] == "ESP"
    assert (p["rating_std"], p["rating_rapid"], p["rating_blitz"], p["birth_year"]) == (2640, 2610, 2595, 1995)
    assert p["title"] == "GM"
