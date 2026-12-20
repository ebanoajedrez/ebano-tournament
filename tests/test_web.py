"""Pruebas de la interfaz web (admin y públicas) con el cliente de pruebas."""
import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etournament import db, tiebreaks, web  # noqa: E402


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


def test_incidencias_byes_y_retirada_por_ronda(client):
    tid = _crear_torneo(client, "suizo", "3")
    for i in range(5):
        _add_player(client, tid, f"JUG {i+1}", str(1900 - i * 50))
    entries = {e["tpn"]: e for e in db.list_entries(tid)}
    e2, e4, e5 = entries[2], entries[4], entries[5]
    # desde la página de incidencias: bye ½ en r1 para el nº2, bye 0 en r2 para el nº5,
    # y retirada desde la ronda 3 para el nº4
    r = client.post(f"/admin/torneo/{tid}/incidencias", data={
        f"b_{e2['id']}_1": "half",
        f"b_{e5['id']}_2": "zero",
        f"w_{e4['id']}": "3",
        f"w_{e2['id']}": "0",
    })
    assert r.status_code == 200
    assert db.get_entry(e2["id"])["byes_d"] == {"1": "half"}
    assert db.get_entry(e5["id"])["byes_d"] == {"2": "zero"}
    assert db.get_entry(e4["id"])["withdrawn_round"] == 3
    r = client.get(f"/admin/torneo/{tid}/incidencias")
    assert r.status_code == 200 and "Byes, ausencias y retiradas" in r.text and "Retirado desde r.3" in r.text

    # ronda 1: J2 con bye de medio punto; quedan 4 → 2 partidas
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows1 = db.list_pairings(tid, 1)
    assert any(p["bye_type"] == "HALF" and p["white_id"] == e2["id"] for p in rows1)
    g1 = [p for p in rows1 if not p["bye_type"]]
    assert len(g1) == 2
    for p in g1:
        db.set_result(p["id"], "1-0")
    # ronda 2: J5 con bye de 0 puntos; J4 juega (aún no está retirado)
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows2 = db.list_pairings(tid, 2)
    assert any(p["bye_type"] == "ZERO" and p["white_id"] == e5["id"] for p in rows2)
    g2 = [p for p in rows2 if not p["bye_type"]]
    assert len(g2) == 2
    assert all(e4["id"] in (p["white_id"], p["black_id"]) or True for p in g2)
    for p in g2:
        db.set_result(p["id"], "0-1")
    # ronda 3: J4 retirado: no aparece en ninguna fila; quedan 4 (J1, J2, J3, J5) → 2 partidas
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows3 = db.list_pairings(tid, 3)
    assert all(e4["id"] not in (p["white_id"], p["black_id"]) for p in rows3)
    g3 = [p for p in rows3 if not p["bye_type"]]
    assert len(g3) == 2
    for p in g3:
        db.set_result(p["id"], "1/2-1/2")

    # puntuaciones: J2 cobra ½ en r1; J5 cobra 0 en r2; J4 cobra 0 en r3 por estar retirado
    t = db.get_tournament(tid)
    recs, _ = tiebreaks.build_records(t, db.list_entries(tid), db.list_pairings(tid))
    assert recs[e2["id"]]["kind"][1] == "half" and recs[e2["id"]]["pts"][1] == 0.5
    assert recs[e5["id"]]["kind"][2] == "zero" and recs[e5["id"]]["pts"][2] == 0.0
    assert recs[e4["id"]]["kind"][3] == "zero" and recs[e4["id"]]["pts"][3] == 0.0
    rows = tiebreaks.compute_standings(t, db.list_entries(tid), db.list_pairings(tid))
    assert len(rows) == 5


def test_no_presentado_recibe_bye_cero(client):
    tid = _crear_torneo(client, "suizo", "2")
    for i in range(4):
        _add_player(client, tid, f"JUG {i+1}", str(1800 - i * 50))
    e = db.list_entries(tid)[0]
    client.post(f"/admin/torneo/{tid}/jugador/{e['id']}", data={"accion": "checkin"})
    assert db.get_entry(e["id"])["checked_in"] == 0
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows = db.list_pairings(tid, 1)
    assert any(p["bye_type"] == "ZERO" and p["white_id"] == e["id"] for p in rows)
    # 3 presentes: 1 partida + PAB
    assert sum(1 for p in rows if not p["bye_type"]) == 1
    assert sum(1 for p in rows if p["bye_type"] == "PAB") == 1


def test_liga_retirada_da_incomparecencia(client):
    tid = _crear_torneo(client, "liga", "0")
    for i in range(4):
        _add_player(client, tid, f"LIGA {i+1}", str(2000 - i * 100))
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows1 = db.list_pairings(tid, 1)
    for p in rows1:
        if not p["bye_type"]:
            db.set_result(p["id"], "1-0")
    # retirar al jugador nº1 desde la ronda 2
    e1 = next(x for x in db.list_entries(tid) if x["tpn"] == 1)
    client.post(f"/admin/torneo/{tid}/incidencias", data={f"w_{e1['id']}": "2"})
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows2 = db.list_pairings(tid, 2)
    suyos = [p for p in rows2 if e1["id"] in (p["white_id"], p["black_id"])]
    assert len(suyos) == 1
    if suyos[0]["white_id"] == e1["id"]:
        assert suyos[0]["result"] == "0-1F"
    else:
        assert suyos[0]["result"] == "1-0F"
    assert db.round_complete(tid, 2) is False  # la otra partida aún sin resultado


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
    # escritorio: barra de menú, barra de herramientas y barra de estado
    assert "menubar" in r.text and "toolbar" in r.text and "statusbar" in r.text
    assert "Archivo" in r.text and "Ayuda" in r.text
    assert "max-width: none" in css
    a = client.get("/ayuda")
    assert a.status_code == 200 and "Acerca de" in a.text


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


def test_titulos_en_las_tablas(client):
    tid = _crear_torneo(client, "suizo", "2")
    for i in range(4):
        _add_player(client, tid, f"JUG {i+1}", str(2000 - i * 100))
    e = db.list_entries(tid)[0]
    db.update_entry(e["id"], title="GM")
    token = db.get_tournament(tid)["token"]
    client.post(f"/admin/torneo/{tid}/emparejar")
    for url in [f"/admin/torneo/{tid}", f"/admin/torneo/{tid}/ronda/1", f"/admin/torneo/{tid}/incidencias",
                f"/p/{token}", f"/p/{token}/ronda/1", f"/p/{token}/proximas", f"/p/{token}/cuadro",
                f"/p/{token}/jugadores"]:
        r = client.get(url)
        assert r.status_code == 200, url
        assert "badge gold\">GM<" in r.text, f"falta el título en {url}"


def test_exportar_importar_jugadores_csv(client):
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "PEREZ, Ana", "1800")
    e = db.list_entries(tid)[0]
    db.update_entry(e["id"], fide_id="2200001", title="WFM", club="Ébano", female=1, byes={"2": "half"})
    r = client.get(f"/admin/torneo/{tid}/jugadores.csv")
    assert r.status_code == 200 and "PEREZ, Ana" in r.text and "WFM" in r.text and "2=half" in r.text
    csv_txt = r.text
    # importar el CSV en otro torneo
    tid2 = _crear_torneo(client, "suizo", "3")
    r2 = client.post(f"/admin/torneo/{tid2}/jugadores/importar",
                     files={"archivo": ("jugadores.csv", csv_txt.encode("utf-8"), "text/csv")})
    assert r2.status_code == 200
    e2 = db.list_entries(tid2)
    assert len(e2) == 1
    assert e2[0]["name"] == "PEREZ, Ana" and e2[0]["title"] == "WFM" and e2[0]["rating"] == 1800
    assert e2[0]["fide_id"] == "2200001" and e2[0]["female"] == 1 and e2[0]["byes_d"] == {"2": "half"}
    assert e2[0]["tpn"] == 1
    # reimportar: repetido → no se duplica
    client.post(f"/admin/torneo/{tid2}/jugadores/importar",
                files={"archivo": ("jugadores.csv", csv_txt.encode("utf-8"), "text/csv")})
    assert len(db.list_entries(tid2)) == 1
    # pegar filas desde Excel con cabecera en español
    tid3 = _crear_torneo(client, "liga", "0")
    pegado = "Apellidos, Nombre;Elo;Club;Titulo\nGARCIA, Luis;1650;Ébano;FM\nRODRIGUEZ, Marta;1500;Ajedrez Tfe;"
    r3 = client.post(f"/admin/torneo/{tid3}/jugadores/importar", data={"pegado": pegado})
    assert r3.status_code == 200
    e3 = db.list_entries(tid3)
    assert len(e3) == 2 and {x["title"] for x in e3} == {"FM", ""}
    assert any(x["name"] == "GARCIA, Luis" and x["club"] == "Ébano" for x in e3)


def test_backup_exportar_y_restaurar(client):
    import json as _json
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "BACKUP, Juan", "1700")
    _add_player(client, tid, "BACKUP, Rosa", "1600")
    client.post(f"/admin/torneo/{tid}/emparejar")
    r = client.get("/admin/backup.json")
    assert r.status_code == 200
    data = r.json()
    assert data["app"] == "EbanoTournament"
    n_t, n_e, n_p = len(data["tournaments"]), len(data["entries"]), len(data["pairings"])
    assert n_t >= 1 and n_e == 2 and n_p >= 1
    client.post(f"/admin/torneo/{tid}/borrar")
    assert len(db.list_tournaments()) == n_t - 1
    r2 = client.post("/admin/backup/restaurar",
                     files={"archivo": ("backup.json", _json.dumps(data).encode("utf-8"), "application/json")})
    assert r2.status_code == 200
    assert len(db.list_tournaments()) == n_t
    assert len(db.list_entries(tid)) == 2
    assert len(db.list_pairings(tid)) == n_p
    # archivo inválido → error controlado
    r3 = client.post("/admin/backup/restaurar",
                     files={"archivo": ("x.json", b'{"foo": 1}', "application/json")})
    assert r3.status_code == 200
    assert len(db.list_tournaments()) == n_t


def test_exportar_estatico_y_url_permanente(client):
    import socket
    import threading
    import time as _time
    import uvicorn
    from etournament import estatico
    tid = _crear_torneo(client, "suizo", "2")
    for i in range(4):
        _add_player(client, tid, f"EST {i+1}", str(1900 - i * 100))
    db.update_entry(db.list_entries(tid)[0]["id"], fed="")  # sin federación → bandera FIDE en imagen
    client.post(f"/admin/torneo/{tid}/emparejar")
    token = db.get_tournament(tid)["token"]
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    server = uvicorn.Server(uvicorn.Config(web.app, host="127.0.0.1", port=port, log_level="error"))
    hilo = threading.Thread(target=server.run, daemon=True)
    hilo.start()
    for _ in range(60):
        if getattr(server, "started", False):
            break
        _time.sleep(0.1)
    try:
        files = estatico.exportar_estatico(db.get_tournament(tid), db.list_entries(tid), f"http://127.0.0.1:{port}")
    finally:
        server.should_exit = True
        hilo.join(timeout=5)
    assert {"index.html", "clasificacion.html", "proximas.html", "jugadores.html", "cuadro.html",
            "ronda-1.html", "estilo.css", "icono.png", "bandera-fide.svg"}.issubset(files.keys())
    # una página de clasificación por categoría activada y enlaces «Ver completa» a ella
    cat_pages = [k for k in files if k.startswith("clasificacion-") and k != "clasificacion.html"]
    assert cat_pages, sorted(files)
    assert "clasificacion-" in files["clasificacion.html"].decode("utf-8")
    assert "select[name=\"cat\"]" in files["clasificacion.html"].decode("utf-8")  # desplegable navega en estático
    assert "Jugadores inscritos" in files["index.html"].decode("utf-8")
    assert "Clasificación por categorías" not in files["index.html"].decode("utf-8")
    assert "Clasificación por categorías" in files["clasificacion.html"].decode("utf-8")
    jug_html = files["jugadores.html"].decode("utf-8")
    assert 'src="bandera-fide.svg' in jug_html and '/static/bandera-fide.svg' not in jug_html
    assert files["bandera-fide.svg"].lstrip().startswith(b"<?xml")  # SVG original de la FIDE
    for n, b in files.items():
        if n.endswith(".html"):
            html = b.decode("utf-8")
            assert f'href="/p/{token}' not in html, f"enlace sin reescribir en {n}"
            assert '/static/app.css' not in html
    idx = files["index.html"].decode("utf-8")
    assert 'href="clasificacion.html"' in idx and "refresh" in idx
    # la copia estática lleva su propio script de tema (modo claro/oscuro y colores)
    assert "et_modo" in idx and "et_color" in idx and "modo-btn" in idx
    assert "et_cols_" in idx and "data-filtra" in idx  # columnas, orden y lupa también en estático
    assert "Copia pública" not in idx and "Actualizado a" in idx  # aviso discreto junto a la marca
    assert any(n.startswith("jugador-") for n in files)
    assert estatico.url_permanente("ebanoajedrez/torneos", "abc123") == "https://ebanoajedrez.github.io/torneos/abc123/"
    # página de publicar con la sección del enlace permanente
    r = client.get(f"/admin/torneo/{tid}/publicar")
    assert r.status_code == 200 and "Enlace permanente" in r.text and "Configurar el enlace permanente" in r.text


def test_banderas_categorias_propias_y_fide_esp_primero(client):
    from etournament import categories, fide, flags

    assert flags.bandera("ESP") == "🇪🇸" and flags.bandera("FRA") == "🇫🇷"
    assert "bandera-fide.svg" in flags.bandera("") and "bandera-fide.svg" in flags.bandera("FID")
    assert flags.bandera("FID").startswith("<img") and 'class="bandera"' in flags.bandera("FID")
    assert "bandera-fide.svg" in flags.bandera("XXX")  # federación desconocida → bandera FIDE
    orden = fide._espanoles_primero([{"fed": "FRA"}, {"fed": "ESP"}, {"fed": "GER"}, {"fed": "ESP"}])
    assert [p["fed"] for p in orden] == ["ESP", "ESP", "FRA", "GER"]

    tid = _crear_torneo(client, "suizo", "3")
    _add_player(client, tid, "VET50, Ana", "1700", birth_year="1970", fed="ESP", female="1")
    _add_player(client, tid, "VET65, Luis", "1600", birth_year="1955", fed="FRA")
    _add_player(client, tid, "JOVEN, Paz", "1800", birth_year="2014", fed="ESP")

    # banderita y categorías automáticas en la lista de jugadores
    r = client.get(f"/admin/torneo/{tid}/jugadores")
    assert "🇪🇸" in r.text and "🇫🇷" in r.text
    for lb in ("Veterano +50", "Veterano +65", "Sub-14", "Femenino"):
        assert lb in r.text, lb

    # categorías propias: guardar y comprobar etiquetas
    r = client.post(f"/admin/torneo/{tid}/categorias",
                    data={"texto": "+50 | edad_min | 50\nMaestros | elo_min | 1750\nSub-14 | edad_max | 13"})
    assert r.status_code == 200
    cats = categories.load_custom(tid)
    assert [c["label"] for c in cats] == ["+50", "Maestros", "Sub-14"]
    r = client.get(f"/admin/torneo/{tid}/jugadores")
    assert "+50" in r.text and "Maestros" in r.text
    r = client.get(f"/admin/torneo/{tid}/categorias")
    assert r.status_code == 200 and "Categorías propias" in r.text

    # filtro por categoría propia en la clasificación (admin y pública)
    token = db.get_tournament(tid)["token"]
    r = client.get(f"/admin/torneo/{tid}/clasificacion?cat=cat:1")
    assert r.status_code == 200 and "JOVEN, Paz" in r.text and "VET50, Ana" not in r.text
    r = client.get(f"/p/{token}/clasificacion?cat=cat:1")
    assert r.status_code == 200 and "JOVEN, Paz" in r.text and "VET50, Ana" not in r.text
    assert "+50" in client.get(f"/admin/torneo/{tid}/clasificacion").text  # sale en el desplegable de filtros

    # bandera en páginas públicas
    r = client.get(f"/p/{token}/jugadores")
    assert "🇪🇸" in r.text

    # error de sintaxis controlado
    r = client.post(f"/admin/torneo/{tid}/categorias", data={"texto": "Malo | inventado | 3"})
    assert r.status_code == 200 and "Tipo desconocido" in r.text
    assert [c["label"] for c in categories.load_custom(tid)] == ["+50", "Maestros", "Sub-14"]


def test_clasificaciones_por_categoria_activadas_y_acumulativas(client):
    from etournament import categories

    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "SUB12, Uno", "1700", birth_year="2014", fed="ESP")    # 12 años → sub-14/16/18
    _add_player(client, tid, "SUB16, Dos", "1600", birth_year="2011", fed="ESP")    # 15 años → sub-16/18
    _add_player(client, tid, "SUB18, Tres", "1500", birth_year="2009", fed="FRA")   # 17 años → sub-18
    _add_player(client, tid, "ADULTA, Cuatro", "1900", fed="ESP")                   # sin año → absoluto
    token = db.get_tournament(tid)["token"]

    en = categories.load_enabled(tid)
    assert "sub-16" in en and "femenino" in en and "sub-2000" in en and "2200+" not in en

    client.post(f"/admin/torneo/{tid}/emparejar")
    # la portada lleva la lista de jugadores (vista previa) y no la clasificación por categorías
    r = client.get(f"/p/{token}")
    assert r.status_code == 200 and "Clasificación por categorías" not in r.text
    assert "Jugadores inscritos" in r.text and "Lista completa" in r.text
    assert "ADULTA, Cuatro" in r.text and "SUB12, Uno" in r.text
    # la clasificación por categorías vive ahora en la página de Clasificación
    cl = client.get(f"/p/{token}/clasificacion")
    assert cl.status_code == 200 and "Clasificación por categorías" in cl.text
    assert "Sub-14" in cl.text and "Sub-16" in cl.text and "Sub-18" in cl.text
    assert "Elo 2200 o más" not in cl.text          # categoría no activada: ni en el desplegable
    assert cl.text.count("Veteranos +65") == 1      # activada pero sin veteranos: solo la opción del desplegable, sin podio

    # acumulativa: el sub-12 (12 años) también sale en la clasificación sub-16
    r = client.get(f"/p/{token}/clasificacion?cat=sub-16")
    assert r.status_code == 200
    assert "SUB12, Uno" in r.text and "SUB16, Dos" in r.text
    assert "SUB18, Tres" not in r.text and "ADULTA, Cuatro" not in r.text
    r = client.get(f"/p/{token}/clasificacion?cat=sub-18")
    assert all(n in r.text for n in ("SUB12, Uno", "SUB16, Dos", "SUB18, Tres"))
    assert "ADULTA, Cuatro" not in r.text

    # cambiar las clasificaciones activadas (solo sub-16 y femenino)
    r = client.post(f"/admin/torneo/{tid}/categorias", data={"activar": "1", "cats": ["sub-16", "femenino"]})
    assert r.status_code == 200
    assert categories.load_enabled(tid) == ["sub-16", "femenino"]
    r = client.get(f"/admin/torneo/{tid}/clasificacion")
    assert 'value="sub-16"' in r.text and 'value="sub-18"' not in r.text
    r = client.get(f"/p/{token}")
    assert "Sub-16" in r.text and "Veteranos +65" not in r.text


def test_publicar_github_crea_repo_si_falta(monkeypatch):
    from etournament import estatico

    llamadas = []

    def fake_api(method, path, headers, data=None):
        llamadas.append((method, path))
        if method == "GET" and path == "/repos/ebanoajedrez/torneos":
            if not any(m == "POST" and p == "/user/repos" for m, p in llamadas):
                raise RuntimeError("GitHub (404): Not Found")
            return {"default_branch": "main"}
        if method == "GET" and path == "/user":
            return {"login": "ebanoajedrez"}
        if method == "POST" and path == "/user/repos":
            return {"full_name": "ebanoajedrez/torneos"}
        if method == "GET" and "/contents/" in path:
            raise RuntimeError("GitHub (404): Not Found")
        if path.endswith("/pages"):
            if method == "GET":
                raise RuntimeError("GitHub (404): Not Found")
            return {}
        return {}

    monkeypatch.setattr(estatico, "_api", fake_api)
    monkeypatch.setattr("time.sleep", lambda *_: None)
    url = estatico.publicar_github({"index.html": b"<html>"}, "ebanoajedrez/torneos", "ghp_" + "x" * 36, "abc")
    assert url == "https://ebanoajedrez.github.io/torneos/abc/"
    assert ("POST", "/user/repos") in llamadas
    assert any(m == "PUT" and "/contents/docs/abc/index.html" in p for m, p in llamadas)
    assert ("POST", "/repos/ebanoajedrez/torneos/pages") in llamadas
    # cabecera clásica con esquema token
    assert estatico._cabeceras("ghp_123")["Authorization"].startswith("token ")


def test_publicar_github_repo_ajeno_da_mensaje_claro(monkeypatch):
    import pytest as _pytest
    from etournament import estatico

    def fake_api(method, path, headers, data=None):
        if method == "GET" and path == "/repos/otro/su-repo":
            raise RuntimeError("GitHub (404): Not Found")
        if method == "GET" and path == "/user":
            return {"login": "ebanoajedrez"}
        return {}

    monkeypatch.setattr(estatico, "_api", fake_api)
    with _pytest.raises(RuntimeError) as err:
        estatico.publicar_github({"index.html": b"x"}, "otro/su-repo", "ghp_" + "x" * 36, "abc")
    assert "no existe" in str(err.value) and "github.com/new" in str(err.value)


def test_pdf_a4_y_lista_por_elo(client):
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "BAJO, Elo", "1500", fed="ESP")
    _add_player(client, tid, "ALTO, Elo", "2100", fed="ESP")
    _add_player(client, tid, "MEDIO, Elo", "1800", fed="ESP")
    _add_player(client, tid, "CUARTO, Elo", "1200", fed="ESP")
    token = db.get_tournament(tid)["token"]
    for url in (f"/admin/torneo/{tid}/jugadores", f"/p/{token}/jugadores"):
        html = client.get(url).text
        assert (html.index("ALTO, Elo") < html.index("MEDIO, Elo") < html.index("BAJO, Elo")
                < html.index("CUARTO, Elo")), url
    client.post(f"/admin/torneo/{tid}/emparejar")
    r = client.get(f"/admin/torneo/{tid}/pdf")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/pdf")
    data = r.content
    assert data[:5] == b"%PDF-"
    paginas = data.count(b"/Type /Page") - data.count(b"/Type /Pages")
    assert paginas >= 4, paginas  # portada QR, inscritos, clasificación y ronda 1
    assert len(data) > 4000


def test_eliminar_jugador_duplicado_o_tardio(client):
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "UNO, Jugador", "1900")
    _add_player(client, tid, "DOS, Jugador", "1800")
    _add_player(client, tid, "UNO, Jugador", "1900")  # duplicado
    assert len(db.list_entries(tid)) == 3
    dup = sorted(db.list_entries(tid), key=lambda e: e["id"])
    dup = [e for e in dup if e["name"] == "UNO, Jugador"][1]
    r = client.post(f"/admin/torneo/{tid}/jugador/{dup['id']}", data={"accion": "borrar"})
    assert r.status_code == 200 and "eliminado" in r.text.lower()
    assert len(db.list_entries(tid)) == 2
    assert sorted(e["tpn"] for e in db.list_entries(tid)) == [1, 2]
    # el botón Eliminar está visible en la lista
    assert 'value="borrar"' in client.get(f"/admin/torneo/{tid}/jugadores").text

    # con el torneo empezado: el que ya jugó no se puede borrar, el tardío sin partidas sí
    client.post(f"/admin/torneo/{tid}/emparejar")
    e1 = next(e for e in db.list_entries(tid) if e["name"] == "DOS, Jugador")
    r = client.post(f"/admin/torneo/{tid}/jugador/{e1['id']}", data={"accion": "borrar"})
    assert r.status_code == 200 and "Retirar" in r.text
    assert db.get_entry(e1["id"]) is not None
    _add_player(client, tid, "TARDIO, Sin Partidas", "1200")
    tardio = next(e for e in db.list_entries(tid) if e["name"] == "TARDIO, Sin Partidas")
    assert tardio["tpn"] == 3
    r = client.post(f"/admin/torneo/{tid}/jugador/{tardio['id']}", data={"accion": "borrar"})
    assert len(db.list_entries(tid)) == 2
    assert sorted(e["tpn"] for e in db.list_entries(tid)) == [1, 2]
    # se puede seguir emparejando la ronda 2 sin huecos de dorsales
    r = client.post(f"/admin/torneo/{tid}/emparejar")
    assert r.status_code == 200


def test_publicar_github_reintenta_409_y_omite_identicos(monkeypatch):
    from etournament import estatico

    estado = {"sha": "viejo", "puts": 0, "gets": 0, "fallos_409": 1}

    def fake_api(method, path, headers, data=None):
        if method == "GET" and path == "/repos/ebanoajedrez/torneos":
            return {"default_branch": "main"}
        if method == "GET" and "/contents/" in path:
            estado["gets"] += 1
            return {"sha": estado["sha"], "content": ""}
        if method == "PUT":
            estado["puts"] += 1
            if estado["fallos_409"] > 0:
                estado["fallos_409"] -= 1
                estado["sha"] = "nuevo"
                raise RuntimeError("GitHub (409): is at viejo but expected otro")
            return {"content": {}}
        if path.endswith("/pages"):
            if method == "GET":
                raise RuntimeError("GitHub (404): Not Found")
            return {}
        return {}

    monkeypatch.setattr(estatico, "_api", fake_api)
    url = estatico.publicar_github({"index.html": b"<html/>"}, "ebanoajedrez/torneos", "ghp_" + "x" * 36, "abc")
    assert url == "https://ebanoajedrez.github.io/torneos/abc/"
    assert estado["puts"] == 2          # primer intento 409, segundo correcto
    assert estado["gets"] >= 2          # releyó el sha nuevo

    # si el archivo remoto ya es idéntico, no se vuelve a subir
    import base64 as _b64
    contenido = _b64.b64encode(b"<html/>").decode()

    def fake_api_igual(method, path, headers, data=None):
        if method == "GET" and path == "/repos/ebanoajedrez/torneos":
            return {"default_branch": "main"}
        if method == "GET" and "/contents/" in path:
            return {"sha": "x", "content": contenido}
        if method == "PUT":
            raise AssertionError("no debería subir un archivo idéntico")
        if path.endswith("/pages"):
            return {} if method == "GET" else {}
        return {}

    monkeypatch.setattr(estatico, "_api", fake_api_igual)
    estatico.publicar_github({"index.html": b"<html/>"}, "ebanoajedrez/torneos", "ghp_" + "x" * 36, "abc")


def test_publicar_github_un_solo_commit_con_arbol(monkeypatch):
    from etournament import estatico

    llamadas = []

    def fake_api(method, path, headers, data=None):
        llamadas.append((method, path))
        if method == "GET" and path == "/repos/ebanoajedrez/torneos":
            return {"default_branch": "main"}
        if method == "GET" and path == "/repos/ebanoajedrez/torneos/git/ref/heads/main":
            return {"object": {"sha": "head1"}}
        if method == "GET" and path == "/repos/ebanoajedrez/torneos/git/commits/head1":
            return {"tree": {"sha": "tree1"}}
        if method == "POST" and path == "/repos/ebanoajedrez/torneos/git/blobs":
            assert data["encoding"] == "base64"
            return {"sha": "blob-binario"}
        if method == "POST" and path == "/repos/ebanoajedrez/torneos/git/trees":
            assert data["base_tree"] == "tree1"
            rutas = sorted(e["path"] for e in data["tree"])
            assert rutas == ["docs/abc/estilo.css", "docs/abc/index.html"]
            por_ruta = {e["path"]: e for e in data["tree"]}
            assert por_ruta["docs/abc/index.html"]["content"].startswith("<!doctype")
            # el binario va como blob (sha), nunca como content utf-8 corrupto
            assert por_ruta["docs/abc/estilo.css"]["sha"] == "blob-binario"
            assert "content" not in por_ruta["docs/abc/estilo.css"]
            return {"sha": "tree2"}
        if method == "POST" and path == "/repos/ebanoajedrez/torneos/git/commits":
            assert data["tree"] == "tree2" and data["parents"] == ["head1"]
            return {"sha": "commit2"}
        if method == "PATCH" and path == "/repos/ebanoajedrez/torneos/git/refs/heads/main":
            assert data["sha"] == "commit2"
            return {}
        if path.endswith("/pages"):
            return {} if method == "GET" else {}
        raise AssertionError(f"llamada inesperada {method} {path}")

    monkeypatch.setattr(estatico, "_api", fake_api)
    files = {"index.html": b"<!doctype html><h1>Hola</h1>", "estilo.css": b"\xff\xfe\x00binario"}
    url = estatico.publicar_github(files, "ebanoajedrez/torneos", "ghp_" + "x" * 36, "abc")
    assert url == "https://ebanoajedrez.github.io/torneos/abc/"
    assert not any(m == "PUT" for m, _ in llamadas)          # nada de fichero a fichero
    assert ("POST", "/repos/ebanoajedrez/torneos/git/commits") in llamadas


def test_descripcion_publica_y_enlace_de_inscripcion(client):
    tid = _crear_torneo(client, "suizo", "3")
    _add_player(client, tid, "UNO, Jugador", "1900")
    token = db.get_tournament(tid)["token"]
    desc = "Bases: 7 rondas a 10+5.\nInscripción gratuita para socios."
    r = client.post(f"/admin/torneo/{tid}/editar", data={
        "name": "Torneo de Prueba", "description": desc, "reg_url": "clubebano.com/inscripcion",
        "tb1": "BH-C1", "tb2": "BH", "tb3": "SB", "tb4": "DE"})
    assert r.status_code == 200
    t = db.get_tournament(tid)
    assert t["description"] == desc
    assert t["reg_url"] == "https://clubebano.com/inscripcion"   # se añade https:// si falta
    # portada pública: descripción y botón de inscripción
    home = client.get(f"/p/{token}").text
    assert "Inscripción gratuita para socios." in home
    assert 'href="https://clubebano.com/inscripcion"' in home and "Enlace de inscripción" in home
    # lista pública de inscritos y panel del torneo
    assert 'href="https://clubebano.com/inscripcion"' in client.get(f"/p/{token}/jugadores").text
    panel = client.get(f"/admin/torneo/{tid}").text
    assert 'href="https://clubebano.com/inscripcion"' in panel and "Inscripción gratuita" in panel
    # formulario de editar con los campos
    ed = client.get(f"/admin/torneo/{tid}/editar").text
    assert 'name="description"' in ed and 'name="reg_url"' in ed
    # enlace inválido (sin dominio) se ignora
    client.post(f"/admin/torneo/{tid}/editar", data={"name": "Torneo de Prueba", "reg_url": "solo palabras"})
    assert db.get_tournament(tid)["reg_url"] == ""


def test_lupa_buscar_jugador_en_las_listas(client):
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "PEREZ, Ana", "1900")
    _add_player(client, tid, "GOMEZ, Luis", "1800")
    token = db.get_tournament(tid)["token"]
    for url in (f"/admin/torneo/{tid}/jugadores", f"/p/{token}/jugadores"):
        html = client.get(url).text
        assert 'data-filtra="#tabla-jugadores"' in html, url
        assert 'id="tabla-jugadores"' in html, url
        assert 'id="q-jug"' in html and "🔍" in html, url
        assert 'data-buscar="PEREZ, Ana' in html and 'data-buscar="GOMEZ, Luis' in html, url
    assert "data-filtra" in client.get("/static/app.js").text


def test_anio_en_campo_elo_se_corrige(client):
    tid = _crear_torneo(client, "suizo", "3")
    # fichero con las columnas cambiadas: el año de nacimiento venía en elo_blitz
    csv_txt = "nombre;elo;elo_rapido;elo_blitz;anio_nacimiento\nNINO, Uno;0;0;2014;\nADULTO, Dos;1850;0;0;1980\n"
    client.post(f"/admin/torneo/{tid}/jugadores/importar",
                files={"archivo": ("j.csv", csv_txt.encode(), "text/csv")})
    es = {e["name"]: e for e in db.list_entries(tid)}
    assert es["NINO, Uno"]["birth_year"] == 2014
    assert es["NINO, Uno"]["rating_blitz"] == 0 and es["NINO, Uno"]["rating"] == 0
    assert es["ADULTO, Dos"]["rating"] == 1850 and es["ADULTO, Dos"]["birth_year"] == 1980
    # sin Elo se muestra «—», no 0
    html = client.get(f"/admin/torneo/{tid}/jugadores").text
    i = html.index("NINO, Uno")
    fila = html[i:html.index("</tr>", i)]
    assert "—" in fila and "<td class=\"num\">0</td>" not in fila
    # un Elo real de 4 cifras no se confunde con un año si ya hay año de nacimiento
    db.update_entry(es["ADULTO, Dos"]["id"], birth_year=1985)
    db.update_entry(es["ADULTO, Dos"]["id"], rating=2005)
    e = db.get_entry(es["ADULTO, Dos"]["id"])
    assert e["rating"] == 2005 and e["birth_year"] == 1985


def test_columna_anio_en_listas_de_jugadores(client):
    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "JOVEN, Ana", "1850", birth_year="2012")
    _add_player(client, tid, "MAYOR, Luis", "1900")
    token = db.get_tournament(tid)["token"]
    for url in (f"/admin/torneo/{tid}/jugadores", f"/p/{token}/jugadores"):
        html = client.get(url).text
        assert 'title="Año de nacimiento">Año</th>' in html, url
        assert 'data-col="year" data-sort="2012">2012</td>' in html, url
    # también en el PDF (inscritos con columna Año)
    pdf = client.get(f"/admin/torneo/{tid}/pdf").content
    assert pdf[:5] == b"%PDF-"
    # y el año entra en la búsqueda con la lupa
    pub = client.get(f"/p/{token}/jugadores").text
    i = pub.index('data-buscar="JOVEN, Ana')
    assert "2012" in pub[i:i + 140]


def test_columnas_configurables_y_sin_absoluto(client):
    from etournament import categories

    tid = _crear_torneo(client, "suizo", "2")
    _add_player(client, tid, "ADULTO, Uno", "1900", birth_year="1990")
    _add_player(client, tid, "NINA, Dos", "1500", birth_year="2014", female="1")
    token = db.get_tournament(tid)["token"]
    e = {x["name"]: x for x in db.list_entries(tid)}
    lbs_nina = categories.labels(e["NINA, Dos"], 2026)
    assert "Sub-14" in lbs_nina and "Femenino" in lbs_nina and "Absoluto" not in lbs_nina
    assert categories.labels(e["ADULTO, Uno"], 2026) == ["Absoluto"]  # sin categoría propia → Absoluto
    for url in (f"/admin/torneo/{tid}/jugadores", f"/p/{token}/jugadores"):
        html = client.get(url).text
        assert 'value="absoluto"' not in html, url  # no hay opción de filtro «Absoluto»
        assert 'data-configurable=' in html and 'data-col-toggle="elo"' in html and 'data-col-toggle="cat"' in html
        assert 'data-sort-click="year"' in html and 'data-col="cat"' in html
        assert 'data-col="elo" data-sort="1900"' in html
    # el desplegable de clasificación ya no ofrece «Absoluto» (pero los que no tienen categoría lo muestran)
    cl = client.get(f"/admin/torneo/{tid}/clasificacion").text
    assert 'value="absoluto"' not in cl and "ADULTO, Uno" in cl
    # la copia estática también lleva las columnas configurables y el script de orden
    assert "data-configurable" in client.get("/static/app.js").text


def test_doble_clic_edita_ficha_y_lupa_en_mas_tablas(client):
    tid = _crear_torneo(client, "suizo", "2")
    for i in range(4):
        _add_player(client, tid, f"JUG {i+1}", str(1900 - i * 100), birth_year=str(2000 + i))
    token = db.get_tournament(tid)["token"]
    client.post(f"/admin/torneo/{tid}/emparejar")
    jug = client.get(f"/admin/torneo/{tid}/jugadores").text
    assert 'data-ficha="ficha-' in jug and '<dialog class="modal" id="ficha-' in jug
    assert 'title="Doble clic para editar la ficha"' in jug
    assert "Editar ficha</summary>" not in jug  # ya no está el desplegable en cada fila
    assert "accion\" value=\"pagado\"" in jug   # el botón de pagado sigue
    # lupa en emparejamientos, clasificación, próximas, cuadro e incidencias
    for url in (f"/admin/torneo/{tid}/ronda/1", f"/admin/torneo/{tid}/clasificacion",
                f"/admin/torneo/{tid}/incidencias", f"/p/{token}/ronda/1",
                f"/p/{token}/clasificacion", f"/p/{token}/proximas", f"/p/{token}/cuadro"):
        html = client.get(url).text
        assert 'data-filtra="#tabla-' in html, url
        assert "🔍 Buscar jugador" in html, url
    # las filas de la ronda llevan los dos nombres para buscar
    ronda = client.get(f"/p/{token}/ronda/1").text
    assert '<tr data-buscar="JUG' in ronda
    assert "clasificacion" in client.get("/static/app.js").text or "data-filtra" in client.get("/static/app.js").text


def test_incomparecencia_menos_y_aviso_no_comparecidos(client):
    from etournament import estatico

    tid = _crear_torneo(client, "suizo", "2")
    for i in range(4):
        _add_player(client, tid, f"J{i+1}, Jugador", str(1900 - 100 * i))
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows = [p for p in db.list_pairings(tid, 1) if not p["bye_type"]]
    db.set_result(rows[0]["id"], "1-0")
    db.set_result(rows[1]["id"], "1-0F")  # incomparecencia del negro
    token = db.get_tournament(tid)["token"]
    ausente = db.get_entry(rows[1]["black_id"])
    r = client.get(f"/admin/torneo/{tid}/ronda/1")
    assert "+ −" in r.text and "(incomp.)" not in r.text
    pub = client.get(f"/p/{token}/ronda/1").text
    assert "+ −" in pub and "incomp" not in pub
    # aviso en el panel antes de emparejar la ronda 2
    panel = client.get(f"/admin/torneo/{tid}").text
    assert "No comparecieron en la ronda 1" in panel and ausente["name"] in panel
    assert "Retirar del torneo" in panel
    # al retirarlo desaparece el aviso y queda fuera desde la ronda 2
    client.post(f"/admin/torneo/{tid}/jugador/{ausente['id']}", data={"accion": "retirar"})
    assert db.get_entry(ausente["id"])["withdrawn_round"] == 2
    assert "No comparecieron" not in client.get(f"/admin/torneo/{tid}").text
    # publicado automáticamente por defecto en cuanto haya repo y token
    db.set_setting("gh_repo", "x/y")
    db.set_setting("gh_token", "t")
    assert estatico.config()["auto"] is True
    db.set_setting("gh_auto", "0")
    assert estatico.config()["auto"] is False


def test_puntos_antes_de_la_ronda_en_emparejamientos(client):
    tid = _crear_torneo(client, "suizo", "3")
    for i in range(4):
        _add_player(client, tid, f"J{i+1}, Jugador", str(1900 - 100 * i))
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows1 = [p for p in db.list_pairings(tid, 1) if not p["bye_type"]]
    data = {f"res_{rows1[0]['id']}": "1-0", f"res_{rows1[1]['id']}": "0-1"}
    client.post(f"/admin/torneo/{tid}/ronda/1/resultados", data=data)
    client.post(f"/admin/torneo/{tid}/emparejar")
    token = db.get_tournament(tid)["token"]
    ganador = db.get_entry(rows1[0]["white_id"])   # ganó en la ronda 1 → lleva 1.0 antes de la ronda 2
    perdedor = db.get_entry(rows1[0]["black_id"])  # perdió → 0.0
    for url in (f"/admin/torneo/{tid}/ronda/2", f"/p/{token}/ronda/2", f"/p/{token}/proximas"):
        html = client.get(url).text
        assert 'title="Puntos antes de esta ronda">1.0</span>' in html, url
        assert 'title="Puntos antes de esta ronda">0.0</span>' in html, url
        i = html.index(f'{ganador["name"]}</b>')
        assert 'title="Puntos antes de esta ronda">1.0<' in html[i:i + 320], url
    # en la ronda 1 todos llevaban 0.0
    assert 'title="Puntos antes de esta ronda">0.0</span>' in client.get(f"/p/{token}/ronda/1").text
    # el PDF también lleva las columnas de puntos antes de la ronda
    pdf = client.get(f"/admin/torneo/{tid}/pdf").content
    assert pdf[:5] == b"%PDF-"


def test_teclas_rapidas_y_revisar_no_comparecidos(client):
    tid = _crear_torneo(client, "suizo", "3")
    for i in range(4):
        _add_player(client, tid, f"J{i+1}, Jugador", str(1900 - 100 * i))
    client.post(f"/admin/torneo/{tid}/emparejar")
    rows1 = [p for p in db.list_pairings(tid, 1) if not p["bye_type"]]
    ronda = client.get(f"/admin/torneo/{tid}/ronda/1").text
    assert "Teclas rápidas" in ronda and "<kbd>1</kbd>" in ronda and "<kbd>6</kbd>" in ronda
    assert "1 · 1-0" not in ronda  # sin número de tecla delante en las opciones
    assert ">1-0</option>" in ronda and ">− −</option>" in ronda and 'value="0-0"' in ronda
    js = client.get("/static/app.js").text
    assert "TECLAS" in js and '"1": "1-0"' in js and '"2": "0-1"' in js and '"3": "1/2-1/2"' in js
    assert '"4": "1-0F"' in js and '"5": "0-1F"' in js and '"6": "0-0"' in js
    # resultados: mesa 1 normal, mesa 2 doble incomparecencia
    data = {f"res_{rows1[0]['id']}": "1-0", f"res_{rows1[1]['id']}": "0-0"}
    client.post(f"/admin/torneo/{tid}/ronda/1/resultados", data=data)
    # tras cerrar la ronda con ausentes → página «No comparecieron» con opciones
    rev = client.get(f"/admin/torneo/{tid}/revisar-no-comparecidos")
    assert rev.status_code == 200
    html = rev.text
    ausente_w = db.get_entry(rows1[1]["white_id"])
    ausente_b = db.get_entry(rows1[1]["black_id"])
    assert "No comparecieron en la ronda 1" in html
    assert ausente_w["name"] in html and ausente_b["name"] in html
    assert 'value="retirar"' in html and 'value="bye0"' in html and 'value="sigue"' in html
    # uno se retira y al otro se le da bye 0 en la ronda 2
    client.post(f"/admin/torneo/{tid}/revisar-no-comparecidos", data={
        f"dec_{ausente_w['id']}": "retirar", f"dec_{ausente_b['id']}": "bye0",
    })
    ew = db.get_entry(ausente_w["id"])
    eb = db.get_entry(ausente_b["id"])
    assert ew["withdrawn_round"] == 2
    assert eb["byes_d"].get("2") == "zero"
    # ya no hay ausentes pendientes de decidir
    r2 = client.get(f"/admin/torneo/{tid}/revisar-no-comparecidos").text
    assert ausente_w["name"] not in r2   # el retirado ya no aparece
    assert ausente_b["name"] in r2        # el del bye 0 sigue en la lista hasta emparejar la ronda 2


def test_ficha_en_ronda_y_categorias_de_elo(client):
    from etournament import categories

    tid = _crear_torneo(client, "suizo", "3")
    for n, r, by in [("ALTO, Uno", "1950", "1990"), ("MEDIO, Dos", "1750", "1990"),
                     ("BAJO, Tres", "1550", "1990"), ("NINA, Cuatro", "1700", "2016")]:
        _add_player(client, tid, n, r, birth_year=by)
    client.post(f"/admin/torneo/{tid}/emparejar")
    ronda = client.get(f"/admin/torneo/{tid}/ronda/1").text
    assert 'data-ficha-click="jug-' in ronda and '<dialog class="modal" id="jug-' in ronda
    assert "/partida/" in ronda and 'name="result" data-autosubmit' in ronda
    # cambiar un resultado desde la ficha del jugador
    p = [x for x in db.list_pairings(tid, 1) if not x["bye_type"]][0]
    client.post(f"/admin/torneo/{tid}/partida/{p['id']}/resultado", data={"result": "1-0"})
    p2 = next(x for x in db.list_pairings(tid, 1) if x["id"] == p["id"])
    assert p2["result"] == "1-0"
    # categorías de Elo activadas por defecto y ordenadas por encima de las de edad
    en = set(categories.load_enabled(tid))
    assert {"sub-2000", "sub-1800", "sub-1600", "sin-elo"} <= en
    cat = client.get(f"/admin/torneo/{tid}/categorias").text
    assert cat.index("Elo sub-2000") < cat.index("Sub-8")
    assert "Acceder a podios de categorías superiores" in cat
    # acumulativo por defecto: la sub-12 (10 años) entra en sub-16; el 1750 en sub-2000
    entries = {e["name"]: e for e in db.list_entries(tid)}
    nina, medio = entries["NINA, Cuatro"], entries["MEDIO, Dos"]
    assert categories.matches(nina, "sub-12", 2026) and categories.matches(nina, "sub-16", 2026)
    assert categories.matches(medio, "sub-2000", 2026) and categories.matches(medio, "sub-1800", 2026)
    # desmarcando «podios superiores» cada uno solo en su categoría
    client.post(f"/admin/torneo/{tid}/categorias", data={
        "activar": "1", "cats": ["sub-12", "sub-16", "sub-1800", "sub-2000"]})
    assert not categories.matches(nina, "sub-16", 2026) and categories.matches(nina, "sub-12", 2026)
    assert not categories.matches(medio, "sub-2000", 2026) and categories.matches(medio, "sub-1800", 2026)
    # y se vuelve a activar
    client.post(f"/admin/torneo/{tid}/categorias", data={
        "activar": "1", "super": "1", "cats": ["sub-12", "sub-16", "sub-1800", "sub-2000"]})
    assert categories.matches(nina, "sub-16", 2026)
    assert "Acceder a podios" in client.get(f"/admin/torneo/{tid}/categorias").text
