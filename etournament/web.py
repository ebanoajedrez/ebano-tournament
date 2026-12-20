"""Servidor web local (FastAPI): administración y páginas públicas con QR."""
from __future__ import annotations

import csv
import io
import json
import os
import re
import threading
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from starlette.concurrency import run_in_threadpool

from . import APP_NAME, __version__, categories, db, estatico, fide, flags, league, publish, ratings, swiss, tiebreaks, trf
from . import pdf as pdfdoc

BASE_DIR = (Path(os.environ["EBANO_RES"]) if os.environ.get("EBANO_RES")
            else Path(__file__).resolve().parent)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.globals["rhythm_label"] = ratings.label
templates.env.globals["elo_label"] = ratings.elo_label
templates.env.globals["version_app"] = __version__
templates.env.globals["bandera"] = flags.bandera
templates.env.globals["puerto"] = lambda: SERVER_PORT
templates.env.globals["enlace_publico"] = lambda: bool(publish.tunnel_status(SERVER_PORT))


class _StaticSinCache(StaticFiles):
    """Estáticos con cabecera para que la ventana (WebKit/WebView2) no use una versión vieja."""

    async def get_response(self, path, scope):
        resp = await super().get_response(path, scope)
        resp.headers["Cache-Control"] = "no-cache, must-revalidate"
        return resp


app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None)
app.mount("/static", _StaticSinCache(directory=str(BASE_DIR / "static")), name="static")


@app.middleware("http")
async def _html_sin_cache(request: Request, call_next):
    resp = await call_next(request)
    if resp.headers.get("content-type", "").startswith("text/html"):
        resp.headers["Cache-Control"] = "no-store"
    return resp

SERVER_PORT = 8080

VALID_RESULTS = ["", "1-0", "0-1", "1/2-1/2", "1-0F", "0-1F", "0-0"]
RESULT_LABELS = {
    "1-0": "1-0", "0-1": "0-1", "1/2-1/2": "½-½",
    "1-0F": "+ −", "0-1F": "− +", "0-0": "− −",   # incomparecencia: + se lleva el punto, − el que no comparece
}
BYE_LABELS = {"PAB": "Descanso (1 punto)", "LBYE": "Descansa", "HALF": "Bye ½ punto",
              "ZERO": "Bye 0 puntos", "FULL": "Bye 1 punto (concedido)"}
BYE_SHORT = {"PAB": "PAB", "LBYE": "descansa", "HALF": "½", "ZERO": "0", "FULL": "1"}
BYE_OPCIONES = [("", "Juega"), ("half", "Bye ½ punto"), ("zero", "Bye 0 puntos"), ("full", "Bye 1 punto")]


def _err(url: str, msg: str) -> RedirectResponse:
    sep = "&" if "?" in url else "?"
    return RedirectResponse(url + sep + "err=" + urllib.parse.quote(msg), status_code=303)


def _ok(url: str, msg: str = "") -> RedirectResponse:
    if msg:
        sep = "&" if "?" in url else "?"
        url = url + sep + "ok=" + urllib.parse.quote(msg)
    return RedirectResponse(url, status_code=303)


def _season(t: dict) -> int:
    sd = (t.get("start_date") or "").strip()
    if len(sd) >= 4 and sd[:4].isdigit():
        return int(sd[:4])
    from datetime import date
    return date.today().year


def _status(t: dict, entries: list[dict] | None = None) -> tuple[str, int]:
    """Estado legible y ronda siguiente (0 si no hay más)."""
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0)
    if cur == 0:
        return "inscripcion", 1
    if total and cur >= total and db.round_complete(t["id"], cur):
        return "finalizado", 0
    nxt = cur + 1 if (not total or cur < total) else cur
    if cur > 0 and not db.round_complete(t["id"], cur):
        nxt = cur  # aún hay que cerrar resultados
    return "en_curso", nxt


templates.env.globals["estado_torneo"] = lambda t: _status(t)


def _public_base(request: Request) -> str:
    """URL base local (red) para las páginas públicas."""
    return publish.local_base(SERVER_PORT)


def _public_urls(t: dict) -> dict:
    base = publish.local_base(SERVER_PORT)
    tun = publish.tunnel_status(SERVER_PORT)
    local = f"{base}/p/{t['token']}"
    pub = f"{tun}/p/{t['token']}" if tun else ""
    return {"local": local, "public": pub, "gratis": local, "tunnel": tun, "base": base}


def _flash(request: Request) -> dict:
    return {"err": request.query_params.get("err", ""), "ok": request.query_params.get("ok", "")}


def _url_limpia(raw: str) -> str:
    """URL de inscripción: vacía, o con esquema http(s); si pegan 'dominio.com/form' se añade https://."""
    u = (raw or "").strip()
    if not u:
        return ""
    if u.lower().startswith(("http://", "https://")):
        return u[:500]
    if " " in u or "." not in u:
        return ""
    return ("https://" + u)[:500]


def _ficha_jugador(t: dict, entry: dict, emap: dict, rec: dict, pairings: list[dict],
                   last_round: int, season: int) -> dict:
    """Ficha de un jugador para el diálogo de la ronda: sus emparejamientos ronda a ronda,
    los puntos antes de cada ronda y el id de cada partida para poder cambiar el resultado."""
    eid = entry["id"]
    propias = sorted([p for p in pairings if p.get("white_id") == eid or p.get("black_id") == eid],
                     key=lambda x: (int(x["round"]), 1 if x.get("bye_type") else 0))
    filas = []
    antes = 0.0
    for p in propias:
        r = int(p["round"])
        pts = float((rec.get("pts") or {}).get(r) or 0)
        if p.get("bye_type"):
            etiqueta = {"PAB": "PAB (½)", "HALF": "Bye ½", "LBYE": "Bye liga"}.get(p["bye_type"], "Bye 0")
            filas.append({"round": r, "color": "—", "opp": None, "bye": etiqueta, "antes": antes,
                          "res_txt": etiqueta, "pid": None, "result": ""})
        else:
            es_blanca = p.get("white_id") == eid
            opp = emap.get(p.get("black_id") if es_blanca else p.get("white_id"))
            filas.append({"round": r, "color": "Blancas" if es_blanca else "Negras", "opp": opp, "bye": "",
                          "antes": antes, "res_txt": "", "pid": p.get("id"), "result": p.get("result") or ""})
        antes += pts
    return {"entry": entry, "labels": categories.labels(entry, season), "total": round(antes, 2), "filas": filas}


def _puntos_antes(t: dict, entries: list[dict], pairings: list[dict], ronda: int) -> dict[int, float]:
    """Puntos que llevaba cada jugador antes de empezar la ronda indicada (para revisar los emparejamientos)."""
    if ronda <= 1:
        return {e["id"]: 0.0 for e in entries}
    try:
        recs, _ = tiebreaks.build_records(t, entries, pairings)
    except Exception:
        return {e["id"]: 0.0 for e in entries}
    out: dict[int, float] = {}
    for eid, rec in recs.items():
        out[eid] = round(sum(float(x or 0) for r, x in (rec.get("pts") or {}).items() if r < ronda), 2)
    return out


def _no_comparecidos(tid: int, t: dict) -> list[dict]:
    """Jugadores que perdieron por incomparecencia en la última ronda emparejada y siguen activos.
    Sirve para avisar antes de emparejar la siguiente ronda y preguntar si se retiran."""
    cur = int(t.get("current_round") or 0)
    if cur <= 0:
        return []
    entries = {e["id"]: e for e in db.list_entries(tid)}
    out: list[dict] = []
    vistos: set[int] = set()
    for p in db.list_pairings(tid, cur):
        if p.get("bye_type"):
            continue
        res = (p.get("result") or "").strip()
        if res == "1-0F":
            ids = [p.get("black_id")]
        elif res == "0-1F":
            ids = [p.get("white_id")]
        elif res == "0-0":
            ids = [p.get("white_id"), p.get("black_id")]
        else:
            ids = []
        for eid in ids:
            if eid is None:
                continue
            e = entries.get(eid)
            if e and not e.get("withdrawn_round") and eid not in vistos:
                vistos.add(eid)
                out.append({"entry": e, "round": cur})
    return out


def _auto_publicar(tid: int) -> None:
    """Si el enlace permanente está configurado con publicación automática, republica."""
    try:
        estatico.auto_publicar(tid, f"http://127.0.0.1:{SERVER_PORT}")
    except Exception:
        pass


def _load_entries(t: dict) -> list[dict]:
    """Entradas del torneo con el Elo del ritmo del torneo como `rating`.

    El Elo clásico original queda en `rating_std` (para el formulario de edición);
    `rating_rapid` y `rating_blitz` se conservan tal cual.
    """
    entries = db.list_entries(t["id"])
    rhythm = t.get("rhythm") or "clasico"
    for e in entries:
        e["rating_std"] = e.get("rating") or 0
        used = ratings.elo_de(e, rhythm)
        e["rating_used"] = used
        e["rating"] = used
    return entries


def _entry_lists(t: dict, entries: list[dict]) -> dict:
    season = _season(t)
    out = {}
    for e in entries:
        out[e["id"]] = categories.labels(e, season)
    return out


def _rounds_menu(t: dict) -> list[dict]:
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0)
    out = []
    for n in range(1, max(cur, total) + 1):
        if n > cur:
            break
        out.append({"n": n, "complete": db.round_complete(t["id"], n)})
    return out


# ====================================================================== ADMIN

@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/admin")


@app.get("/health")
def health():
    return {"ok": True, "app": APP_NAME, "version": __version__}


@app.post("/api/salir")
def api_salir(request: Request):
    """Cierra la aplicación (solo desde el propio equipo)."""
    host = (request.client.host if request.client else "") or ""
    if host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        return JSONResponse({"ok": False, "error": "solo local"}, status_code=403)

    def _fin():
        time.sleep(0.4)
        try:
            publish.stop_all()
        except Exception:
            pass
        os._exit(0)

    threading.Thread(target=_fin, daemon=True).start()
    return {"ok": True}


@app.get("/ayuda", response_class=HTMLResponse)
def ayuda(request: Request):
    return templates.TemplateResponse(request, "admin/ayuda.html", {
        "flash": _flash(request), "app_name": APP_NAME, "version_app": __version__,
    })


@app.get("/admin", response_class=HTMLResponse)
def admin_index(request: Request):
    tours = db.list_tournaments()
    for t in tours:
        t["links"] = _public_urls(t)
    return templates.TemplateResponse(request, "admin/index.html", {
        "tours": tours, "flash": _flash(request), "app_name": APP_NAME, "version": __version__,
    })


def _tbs_from_form(tb1: str, tb2: str, tb3: str, tb4: str, tb5: str, tb6: str = "", tb7: str = "", tb8: str = "") -> list[str]:
    """Lista de desempates en el orden de las cajas (sin huecos ni repetidos)."""
    out: list[str] = []
    for x in (tb1, tb2, tb3, tb4, tb5, tb6, tb7, tb8):
        x = (x or "").strip()
        if x in tiebreaks.TIEBREAK_LABELS and x not in out:
            out.append(x)
    return out or ["BH-C1", "BH", "SB", "DE", "BWG"]


@app.get("/admin/nuevo", response_class=HTMLResponse)
def admin_nuevo(request: Request):
    return templates.TemplateResponse(request, "admin/nuevo.html", {
        "flash": _flash(request), "tb_order": tiebreaks.TIEBREAK_ORDER, "tb_labels": tiebreaks.TIEBREAK_LABELS,
        "tb_sel": ["BH-C1", "BH", "SB", "DE", "BWG"],
        "rhythms": ratings.RHYTHMS, "app_name": APP_NAME,
    })


@app.post("/admin/nuevo")
def admin_nuevo_post(
    name: str = Form(...), type: str = Form("suizo"), start_date: str = Form(""),
    end_date: str = Form(""), rounds: str = Form("7"), venue: str = Form(""), city: str = Form(""),
    time_control: str = Form(""), rhythm: str = Form("clasico"), rounds_info: str = Form(""),
    initial_color: str = Form("white"),
    tb1: str = Form(""), tb2: str = Form(""), tb3: str = Form(""), tb4: str = Form(""), tb5: str = Form(""),
    tb6: str = Form(""), tb7: str = Form(""), tb8: str = Form(""),
    double_round: str = Form(""), league_bye_points: str = Form("0"), bye_points: str = Form("1"),
):
    tbs = _tbs_from_form(tb1, tb2, tb3, tb4, tb5, tb6, tb7, tb8)
    rounds_val = int(rounds) if str(rounds).isdigit() and int(rounds) > 0 else 0
    if type == "liga" and rounds_val == 0:
        rounds_val = 0  # se calcula al emparejar
    tid = db.create_tournament({
        "name": name, "type": type, "start_date": start_date, "end_date": end_date,
        "rounds": rounds_val or (7 if type == "suizo" else 0), "venue": venue, "city": city,
        "time_control": time_control, "rhythm": rhythm, "rounds_info": rounds_info,
        "initial_color": initial_color if initial_color in ("white", "black") else "white",
        "tiebreaks": tbs, "double_round": bool(double_round),
        "league_bye_points": league_bye_points, "bye_points": bye_points,
    })
    return _ok(f"/admin/torneo/{tid}/jugadores", "Torneo creado. Ahora inscribe a los jugadores.")


@app.get("/admin/torneo/{tid}", response_class=HTMLResponse)
def admin_torneo(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    pairings = db.list_pairings(tid)
    status, next_round = _status(t, entries)
    cur = int(t.get("current_round") or 0)
    last_round_rows = []
    if cur:
        emap = {e["id"]: e for e in entries}
        rows = db.list_pairings(tid, cur)
        for p in rows:
            if p["bye_type"]:
                last_round_rows.append({"board": None, "white": emap.get(p["white_id"]), "black": None,
                                        "result": BYE_LABELS.get(p["bye_type"], p["bye_type"]), "bye": True})
            else:
                last_round_rows.append({"board": p["board"], "white": emap.get(p["white_id"]),
                                        "black": emap.get(p["black_id"]),
                                        "result": RESULT_LABELS.get(p["result"], p["result"] or "—"), "bye": False})
    t["links"] = _public_urls(t)
    t["tiebreaks_d"] = db.tournament_tiebreaks(t)
    return templates.TemplateResponse(request, "admin/torneo.html", {
        "t": t, "entries": entries, "status": status, "next_round": next_round, "cur": cur,
        "rounds_menu": _rounds_menu(t), "last_round_rows": last_round_rows, "flash": _flash(request),
        "tb_labels": tiebreaks.TIEBREAK_LABELS, "app_name": APP_NAME,
        "league_total": league.total_rounds(len(entries), bool(int(t.get("double_round") or 0))) if t["type"] == "liga" else 0,
        "n_byes": sum(1 for e in entries if e.get("byes_d")),
        "n_retirados": sum(1 for e in entries if e.get("withdrawn_round")),
        "no_comparecidos": _no_comparecidos(tid, t),
    })


@app.get("/admin/torneo/{tid}/editar", response_class=HTMLResponse)
def admin_editar(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    t["tiebreaks_d"] = db.tournament_tiebreaks(t)
    return templates.TemplateResponse(request, "admin/editar.html", {
        "t": t, "tb_order": tiebreaks.TIEBREAK_ORDER, "tb_labels": tiebreaks.TIEBREAK_LABELS,
        "tb_sel": (t["tiebreaks_d"] + [""] * 8)[:8], "rhythms": ratings.RHYTHMS,
        "flash": _flash(request), "app_name": APP_NAME,
    })


@app.post("/admin/torneo/{tid}/editar")
def admin_editar_post(
    tid: int, name: str = Form(...), start_date: str = Form(""), end_date: str = Form(""),
    rounds: str = Form("0"), venue: str = Form(""), city: str = Form(""), time_control: str = Form(""),
    rhythm: str = Form("clasico"), rounds_info: str = Form(""), initial_color: str = Form("white"),
    tb1: str = Form(""), tb2: str = Form(""), tb3: str = Form(""), tb4: str = Form(""), tb5: str = Form(""),
    tb6: str = Form(""), tb7: str = Form(""), tb8: str = Form(""),
    double_round: str = Form(""), league_bye_points: str = Form("0"), bye_points: str = Form("1"),
    description: str = Form(""), reg_url: str = Form(""),
):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    tbs = _tbs_from_form(tb1, tb2, tb3, tb4, tb5, tb6, tb7, tb8)
    fields = {
        "name": name, "start_date": start_date, "end_date": end_date, "venue": venue, "city": city,
        "time_control": time_control, "rhythm": rhythm if rhythm in ratings.BY_KEY else "clasico",
        "rounds_info": rounds_info,
        "initial_color": initial_color if initial_color in ("white", "black") else "white",
        "tiebreaks": tbs, "double_round": 1 if double_round else 0,
        "league_bye_points": float(league_bye_points or 0), "bye_points": float(bye_points or 1),
        "description": description.strip()[:2000], "reg_url": _url_limpia(reg_url),
    }
    if int(t.get("current_round") or 0) == 0 and str(rounds).isdigit():
        if t["type"] == "suizo" and int(rounds) > 0:
            fields["rounds"] = int(rounds)
    db.update_tournament(tid, **fields)
    if int(t.get("current_round") or 0) == 0:
        db.assign_tpns(tid)  # el orden inicial depende del ritmo (Elo que se usa)
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}", "Torneo actualizado.")


@app.post("/admin/torneo/{tid}/borrar")
def admin_borrar(tid: int):
    db.delete_tournament(tid)
    return _ok("/admin", "Torneo borrado.")


# ------------------------------------------------ jugadores: CSV y copia de seguridad

_CSV_SYN = {
    "nombre": "name", "name": "name", "jugador": "name", "jugadora": "name",
    "apellidos_nombre": "name", "nombre_completo": "name", "apellidos": "name", "nombres": "name",
    "fide_id": "fide_id", "id_fide": "fide_id", "idfide": "fide_id", "id": "fide_id", "fide": "fide_id",
    "fed": "fed", "federacion": "fed", "titulo": "title", "title": "title",
    "elo": "rating", "rating": "rating", "elo_clasico": "rating",
    "elo_rapido": "rating_rapid", "rapido": "rating_rapid", "rapid": "rating_rapid",
    "elo_blitz": "rating_blitz", "blitz": "rating_blitz",
    "anio_nacimiento": "birth_year", "ano_nacimiento": "birth_year", "nacimiento": "birth_year",
    "anio": "birth_year", "ano": "birth_year", "birth_year": "birth_year",
    "femenino": "female", "female": "female", "sexo": "female",
    "club": "club", "pagado": "paid", "paid": "paid",
    "presente": "checked_in", "checked_in": "checked_in", "checkin": "checked_in",
    "byes": "byes", "notas": "notes", "notes": "notes", "retirado_desde": "withdrawn_round",
}


def _parse_players_csv(text: str) -> tuple[list[dict], list[str]]:
    """Lee jugadores de un CSV/TSV/pegado con cabecera (o nombre;elo;club sin cabecera)."""
    text = (text or "").lstrip("\ufeff").strip()
    if not text:
        return [], []
    line0 = text.splitlines()[0]
    delim = ";" if line0.count(";") >= line0.count("\t") and line0.count(";") >= line0.count(",") else (
        "\t" if line0.count("\t") >= line0.count(",") else ",")
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any((c or "").strip() for c in r)]
    if not rows:
        return [], []
    header = [re.sub(r"[^a-z0-9_]", "", db.normalize(c).lower().replace(" ", "_").replace("-", "_")) for c in rows[0]]
    mapping: dict[int, str] = {}
    for i, h in enumerate(header):
        key = _CSV_SYN.get(h) or _CSV_SYN.get(h.replace("_", ""))
        if key and key not in mapping.values():
            mapping[i] = key
    start = 1
    if not mapping:
        mapping = {0: "name", 1: "rating", 2: "club"}
        start = 0
    out: list[dict] = []
    errors: list[str] = []
    for ln, r in enumerate(rows[start:], start=start + 1):
        d = {"name": "", "fide_id": "", "fed": "", "title": "", "rating": 0, "rating_rapid": 0,
             "rating_blitz": 0, "birth_year": 0, "female": False, "club": "", "paid": False,
             "checked_in": True, "byes": {}, "withdrawn_round": 0}
        for i, key in mapping.items():
            val = (r[i] if i < len(r) else "").strip()
            if key in ("rating", "rating_rapid", "rating_blitz", "birth_year", "withdrawn_round"):
                d[key] = int(re.sub(r"\D", "", val) or 0)
            elif key == "checked_in":
                d[key] = val.lower() not in ("0", "no", "false", "n")
            elif key in ("female", "paid"):
                d[key] = val.lower() in ("1", "si", "s", "sí", "true", "x", "f", "femenino", "mujer", "y")
            elif key == "title":
                d[key] = val.upper()[:3]
            elif key == "byes":
                for part in re.split(r"[,;\s]+", val):
                    m = re.match(r"r?(\d+)\s*[=:]\s*(half|zero|full|1/2|0|1)", part, re.I)
                    if m:
                        v = m.group(2).lower()
                        d["byes"][m.group(1)] = {"1/2": "half", "0": "zero", "1": "full"}.get(v, v)
            elif key == "notes":
                continue
            else:
                d[key] = val
        if not d["name"]:
            errors.append(f"Línea {ln}: sin nombre")
            continue
        out.append(d)
    return out, errors


@app.get("/admin/torneo/{tid}/jugadores.csv")
def admin_jugadores_csv(tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = sorted(db.list_entries(tid), key=lambda e: (int(e.get("tpn") or 0), e["id"]))
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["tpn", "nombre", "fide_id", "titulo", "fed", "elo", "elo_rapido", "elo_blitz",
                "anio_nacimiento", "femenino", "club", "pagado", "presente", "byes", "retirado_desde"])
    for e in entries:
        byes = ",".join(f"{r}={v}" for r, v in sorted((e.get("byes_d") or {}).items(), key=lambda kv: int(kv[0])))
        w.writerow([e["tpn"], e["name"], e["fide_id"], e["title"], e["fed"],
                    e["rating"] or "", e["rating_rapid"] or "", e["rating_blitz"] or "",
                    e["birth_year"] or "", "1" if e["female"] else "0", e["club"] or "",
                    "1" if e["paid"] else "0", "1" if e["checked_in"] else "0", byes, e["withdrawn_round"] or ""])
    data = "\ufeff" + buf.getvalue()
    return Response(data, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="jugadores_{t["token"]}.csv"'})


@app.post("/admin/torneo/{tid}/jugadores/importar")
async def admin_importar_jugadores(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    form = await request.form()
    text = ""
    up = form.get("archivo")
    if up is not None and hasattr(up, "read"):
        try:
            raw = await up.read()
            if raw:
                text = raw.decode("utf-8-sig", errors="replace")
        except Exception:
            text = ""
    if not text.strip():
        text = str(form.get("pegado") or "")
    if not text.strip():
        return _err(f"/admin/torneo/{tid}/jugadores", "No has subido ningún archivo ni pegado jugadores.")
    players, errors = _parse_players_csv(text)
    existing = db.list_entries(tid)
    have_ids = {e["fide_id"] for e in existing if e.get("fide_id")}
    have_names = {db.normalize(e["name"]) for e in existing}
    started = int(t.get("current_round") or 0) > 0
    added = skipped = 0
    for p in players:
        if (p.get("fide_id") and p["fide_id"] in have_ids) or db.normalize(p["name"]) in have_names:
            skipped += 1
            continue
        eid = db.add_entry(tid, p)
        extra = {}
        if p.get("byes"):
            extra["byes"] = p["byes"]
        if p.get("withdrawn_round") and int(p["withdrawn_round"]) > 0:
            extra["withdrawn_round"] = int(p["withdrawn_round"])
        if extra:
            db.update_entry(eid, **extra)
        if p.get("fide_id"):
            have_ids.add(p["fide_id"])
        have_names.add(db.normalize(p["name"]))
        if started:
            db.append_entry_tpn(tid)
        added += 1
    if added and not started:
        db.assign_tpns(tid)
    msg = f"Importados {added} jugadores ({skipped} repetidos omitidos)."
    if errors:
        msg += " Avisos: " + "; ".join(errors[:3])
    if not players and not errors:
        msg = "No se encontraron jugadores en el texto."
    if added:
        _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/jugadores", msg)


@app.get("/admin/backup.json")
def admin_backup():
    data = db.export_backup()
    fname = "ebano-backup-" + datetime.now().strftime("%Y%m%d-%H%M") + ".json"
    return Response(json.dumps(data, ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{fname}"'})


@app.post("/admin/backup/restaurar")
async def admin_backup_restaurar(request: Request):
    form = await request.form()
    up = form.get("archivo")
    try:
        if up is None or not hasattr(up, "read"):
            raise ValueError("falta el archivo")
        raw = await up.read()
        data = json.loads(raw.decode("utf-8-sig"))
        counts = db.import_backup(data)
    except Exception as exc:  # noqa: BLE001
        return _err("/admin", f"No se pudo restaurar la copia: {exc}")
    return _ok("/admin", f"Copia restaurada: {counts.get('tournaments', 0)} torneos, "
                          f"{counts.get('entries', 0)} jugadores, {counts.get('pairings', 0)} emparejamientos.")


@app.post("/admin/torneo/{tid}/publicar/estatico")
async def admin_publicar_estatico(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    form = await request.form()
    repo = str(form.get("repo") or "").strip()
    gh_token = str(form.get("gh_token") or "").strip()
    auto = "1" if form.get("auto") else "0"
    if repo:
        db.set_setting("gh_repo", repo)
    if gh_token:
        db.set_setting("gh_token", gh_token)
    db.set_setting("gh_auto", auto)
    try:
        ok, res = await run_in_threadpool(estatico.publicar_torneo, tid, f"http://127.0.0.1:{SERVER_PORT}")
    except Exception as exc:  # noqa: BLE001
        ok, res = False, str(exc)
    if not ok:
        return _err(f"/admin/torneo/{tid}/publicar", f"No se pudo publicar: {res}")
    return _ok(f"/admin/torneo/{tid}/publicar",
               f"Publicado. Enlace permanente: {res} (la primera vez GitHub Pages tarda ~1 minuto en activarse).")


@app.post("/admin/torneo/{tid}/publicar/estatico/ahora")
async def admin_publicar_estatico_ahora(tid: int):
    try:
        ok, res = await run_in_threadpool(estatico.publicar_torneo, tid, f"http://127.0.0.1:{SERVER_PORT}")
    except Exception as exc:  # noqa: BLE001
        ok, res = False, str(exc)
    if not ok:
        return _err(f"/admin/torneo/{tid}/publicar", f"No se pudo publicar: {res}")
    return _ok(f"/admin/torneo/{tid}/publicar", f"Publicado de nuevo: {res}")


@app.get("/admin/torneo/{tid}/jugadores", response_class=HTMLResponse)
def admin_jugadores(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    cur = int(t.get("current_round") or 0)
    next_round = cur + 1 if (cur < int(t.get("rounds") or 0) or int(t.get("rounds") or 0) == 0) else cur
    if t["type"] == "liga":
        total = league.total_rounds(len(entries), bool(int(t.get("double_round") or 0)))
        next_round = cur + 1 if cur < total else cur
    season = _season(t)
    for e in entries:
        e["labels"] = categories.labels(e, season)
        e["age_group"] = categories.age_group_label(e, season)
        e["bye_next"] = (e.get("byes_d") or {}).get(str(next_round), "")
    # la lista se ordena por Elo (el del ritmo del torneo), de mayor a menor
    entries.sort(key=lambda e: (-(e.get("rating") or 0), db.normalize(e["name"])))
    return templates.TemplateResponse(request, "admin/jugadores.html", {
        "t": t, "entries": entries, "next_round": next_round, "flash": _flash(request),
        "app_name": APP_NAME, "started": cur > 0, "season": season,
    })


@app.post("/admin/torneo/{tid}/jugadores")
def admin_add_jugador(
    tid: int, name: str = Form(...), fide_id: str = Form(""), fed: str = Form(""), title: str = Form(""),
    rating: str = Form("0"), rating_rapid: str = Form("0"), rating_blitz: str = Form("0"),
    birth_year: str = Form("0"), female: str = Form(""), club: str = Form(""), paid: str = Form(""),
    checked_in: str = Form("1"), source: str = Form(""),
):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    def _int(v, d=0):
        try:
            return int(str(v).strip() or d)
        except ValueError:
            return d
    eid = db.add_entry(tid, {
        "name": name, "fide_id": fide_id, "fed": fed, "title": title, "rating": _int(rating),
        "rating_rapid": _int(rating_rapid), "rating_blitz": _int(rating_blitz),
        "birth_year": _int(birth_year), "female": female, "club": club, "paid": bool(paid),
        "checked_in": True if str(checked_in) != "0" else False,
    })
    if int(t.get("current_round") or 0) == 0:
        db.assign_tpns(tid)
    else:
        db.append_entry_tpn(tid)
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/jugadores", f"Jugador añadido: {name}")


@app.post("/admin/torneo/{tid}/jugador/{eid}")
async def admin_jugador_accion(request: Request, tid: int, eid: int):
    t = db.get_tournament(tid)
    e = db.get_entry(eid)
    if not t or not e or e["tournament_id"] != tid:
        return _err(f"/admin/torneo/{tid}/jugadores", "Jugador no encontrado.")
    form = await request.form()
    accion = (form.get("accion") or "").strip()

    def _int(v, d=0):
        try:
            return int(str(v).strip() or d)
        except ValueError:
            return d

    if accion == "borrar":
        cur = int(t.get("current_round") or 0)
        if cur > 0 and db.entry_has_pairings(eid):
            return _err(f"/admin/torneo/{tid}/jugadores",
                        f"{e['name']} ya tiene emparejamientos: para sacarlo usa «Retirar» (o deshaz la ronda).")
        db.delete_entry(eid)
        if cur == 0:
            db.assign_tpns(tid)
        else:
            db.compact_tpns(tid)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores", f"Jugador eliminado: {e['name']}.")
    if accion == "pagado":
        db.update_entry(eid, paid=0 if e.get("paid") else 1)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores")
    if accion == "checkin":
        db.update_entry(eid, checked_in=0 if e.get("checked_in") else 1)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores")
    if accion == "retirar":
        cur = int(t.get("current_round") or 0)
        db.update_entry(eid, withdrawn_round=max(1, cur + 1))
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores", f"Retirado: {e['name']} (no se emparejará más).")
    if accion == "reincorporar":
        db.update_entry(eid, withdrawn_round=0)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores", f"Reincorporado: {e['name']}")
    if accion == "bye":
        rnd = _int(form.get("round"), 0)
        val = (form.get("tipo") or "").strip()
        byes = dict(e.get("byes_d") or {})
        if val in ("half", "zero"):
            byes[str(rnd)] = val
        else:
            byes.pop(str(rnd), None)
        db.update_entry(eid, byes=byes)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores", f"Bye de la ronda {rnd} actualizado.")
    if accion == "editar":
        db.update_entry(
            eid,
            name=(form.get("name") or e["name"]).strip(),
            fide_id=(form.get("fide_id") or "").strip(),
            fed=(form.get("fed") or "").strip().upper()[:3],
            title=(form.get("title") or "").strip().upper()[:3],
            rating=_int(form.get("rating")),
            rating_rapid=_int(form.get("rating_rapid")),
            rating_blitz=_int(form.get("rating_blitz")),
            birth_year=_int(form.get("birth_year")),
            club=(form.get("club") or "").strip(),
            female=1 if form.get("female") else 0,
            notes=(form.get("notes") or "").strip(),
        )
        if int(t.get("current_round") or 0) == 0:
            db.assign_tpns(tid)
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/jugadores", "Jugador actualizado.")
    return _err(f"/admin/torneo/{tid}/jugadores", "Acción desconocida.")


@app.get("/admin/torneo/{tid}/incidencias", response_class=HTMLResponse)
def admin_incidencias(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    pairings = db.list_pairings(tid)
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0) or cur
    min_wd = cur + 1 if cur > 0 else 1

    # qué pasó en cada ronda ya emparejada
    hecho: dict[tuple[int, int], str] = {}
    for p in pairings:
        r = int(p["round"])
        for eid in (p.get("white_id"), p.get("black_id")):
            if not eid:
                continue
            if p.get("bye_type"):
                hecho[(r, eid)] = BYE_SHORT.get(p["bye_type"], p["bye_type"])
            else:
                res = (p.get("result") or "").strip()
                signo = "=" if res == "1/2-1/2" else ("1-0" if res == "1-0" else ("0-1" if res == "0-1" else res))
                hecho[(r, eid)] = signo or "juega"

    rows = []
    for e in entries:
        wd = int(e.get("withdrawn_round") or 0)
        byes_d = e.get("byes_d") or {}
        celdas = []
        for r in range(1, total + 1):
            if r <= cur:
                celdas.append({"tipo": "hecho", "texto": hecho.get((r, e["id"]), "—")})
            else:
                if wd and r >= wd:
                    celdas.append({"tipo": "retirado", "texto": "retirado"})
                else:
                    celdas.append({"tipo": "editable", "valor": byes_d.get(str(r), "")})
        # opciones de retirada: desde la próxima ronda sin emparejar en adelante
        wd_opts = [0] + [r for r in range(min_wd, total + 1) if not (wd and r < wd)]
        rows.append({"entry": e, "celdas": celdas, "wd": wd, "wd_opts": wd_opts,
                     "wd_label": (f"Retirado desde r.{wd}" if wd else "Activo")})

    return templates.TemplateResponse(request, "admin/incidencias.html", {
        "t": t, "rows": rows, "entries": entries, "cur": cur, "total": total, "min_wd": min_wd,
        "bye_opciones": BYE_OPCIONES, "flash": _flash(request), "app_name": APP_NAME,
        "n_byes": sum(1 for e in entries if e.get("byes_d")),
        "n_retirados": sum(1 for e in entries if e.get("withdrawn_round")),
    })


@app.post("/admin/torneo/{tid}/incidencias")
async def admin_incidencias_post(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries_raw = db.list_entries(tid)
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0) or cur
    min_wd = cur + 1 if cur > 0 else 1
    form = await request.form()
    changed_wd = changed_byes = 0
    for e in entries_raw:
        byes = dict(e.get("byes_d") or {})
        # 1) retirada desde una ronda concreta (o anularla)
        keyw = f"w_{e['id']}"
        if keyw in form:
            raw = str(form.get(keyw) or "").strip()
            new_w = int(raw) if raw.isdigit() else 0
            if new_w and (new_w < min_wd or new_w > total):
                new_w = int(e.get("withdrawn_round") or 0)
            if new_w != int(e.get("withdrawn_round") or 0):
                db.update_entry(e["id"], withdrawn_round=new_w)
                changed_wd += 1
            if new_w:
                byes = {k: v for k, v in byes.items() if int(k) < new_w}
        # 2) byes de las rondas que aún no están emparejadas
        cambio = False
        for r in range(cur + 1, total + 1):
            key = f"b_{e['id']}_{r}"
            if key not in form:
                continue
            val = str(form.get(key) or "").strip()
            if val in ("half", "zero", "full"):
                byes[str(r)] = val
                cambio = True
            elif str(r) in byes:
                byes.pop(str(r), None)
                cambio = True
        if cambio or byes != (e.get("byes_d") or {}):
            db.update_entry(e["id"], byes=byes)
            if cambio:
                changed_byes += 1
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/incidencias",
               f"Guardado: {changed_byes} cambios de bye y {changed_wd} de retirada.")


@app.post("/admin/torneo/{tid}/emparejar")
def admin_emparejar(tid: int):
    try:
        n = swiss.generate_next_round(tid)
    except swiss.PairingError as exc:
        return _err(f"/admin/torneo/{tid}", str(exc))
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/ronda/{n}", f"Ronda {n} emparejada.")


@app.get("/admin/torneo/{tid}/ronda/{n}", response_class=HTMLResponse)
def admin_ronda(request: Request, tid: int, n: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    emap = {e["id"]: e for e in entries}
    rows = db.list_pairings(tid, n)
    cur = int(t.get("current_round") or 0)
    pts_map = _puntos_antes(t, entries, db.list_pairings(tid), n)
    view = []
    for p in rows:
        if p["bye_type"]:
            view.append({"p": p, "white": emap.get(p["white_id"]), "black": None,
                         "w_pts": pts_map.get(p["white_id"], 0.0), "b_pts": None,
                         "bye": BYE_LABELS.get(p["bye_type"], p["bye_type"]), "result": p["result"]})
        else:
            view.append({"p": p, "white": emap.get(p["white_id"]), "black": emap.get(p["black_id"]),
                         "w_pts": pts_map.get(p["white_id"], 0.0), "b_pts": pts_map.get(p["black_id"], 0.0),
                         "bye": "", "result": p["result"]})
    pairings_all = db.list_pairings(tid)
    recs, last_round = tiebreaks.build_records(t, entries, pairings_all)
    season = _season(t)
    vistos: set[int] = set()
    fichas = []
    for rv in view:
        if rv.get("bye"):
            continue
        for quien in (rv.get("white"), rv.get("black")):
            if quien and quien["id"] not in vistos:
                vistos.add(quien["id"])
                fichas.append(_ficha_jugador(t, quien, emap, recs.get(quien["id"]) or {}, pairings_all,
                                             last_round, season))
    return templates.TemplateResponse(request, "admin/ronda.html", {
        "t": t, "n": n, "view": view, "entries": entries, "cur": cur, "fichas": fichas,
        "complete": bool(rows) and db.round_complete(tid, n), "rows": rows,
        "valid_results": VALID_RESULTS, "result_labels": RESULT_LABELS,
        "flash": _flash(request), "app_name": APP_NAME, "rounds_menu": _rounds_menu(t),
        "next_round": cur + 1,
    })


@app.post("/admin/torneo/{tid}/ronda/{n}/resultados")
async def admin_resultados(request: Request, tid: int, n: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    form = await request.form()
    rows = db.list_pairings(tid, n)
    for p in rows:
        if p["bye_type"] or p["black_id"] is None:
            continue
        key = f"res_{p['id']}"
        if key in form:
            val = str(form.get(key) or "").strip()
            if val in VALID_RESULTS:
                db.set_result(p["id"], val)
            else:
                return _err(f"/admin/torneo/{tid}/ronda/{n}", "Resultado no válido.")
    _auto_publicar(tid)
    if db.round_complete(tid, n):
        nc = _no_comparecidos(tid, db.get_tournament(tid) or t)
        if nc:
            nombres = ", ".join(x["entry"]["name"] for x in nc)
            return _ok(f"/admin/torneo/{tid}/revisar-no-comparecidos",
                       f"Ronda {n} cerrada. No comparecieron: {nombres}. Dinos qué hacemos con ellos.")
        return _ok(f"/admin/torneo/{tid}", f"Ronda {n} cerrada. Clasificación actualizada.")
    return _ok(f"/admin/torneo/{tid}/ronda/{n}", "Resultados guardados (faltan partidas por cerrar).")


@app.get("/admin/torneo/{tid}/revisar-no-comparecidos")
def admin_revisar_nc(request: Request, tid: int):
    """Tras cerrar la ronda: qué hacemos con los que no comparecieron (retirar, bye 0 o siguen)."""
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    nc = _no_comparecidos(tid, t)
    if not nc:
        return _ok(f"/admin/torneo/{tid}", "No hay jugadores que no hayan comparecido en la última ronda.")
    ronda = int(t.get("current_round") or 0)
    return templates.TemplateResponse(request, "admin/revisar_nc.html", {
        "t": t, "nc": nc, "ronda": ronda, "siguiente": ronda + 1, "flash": _flash(request),
    })


@app.post("/admin/torneo/{tid}/revisar-no-comparecidos")
async def admin_revisar_nc_post(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    cur = int(t.get("current_round") or 0)
    form = await request.form()
    retirados: list[str] = []
    byes: list[str] = []
    for x in _no_comparecidos(tid, t):
        e = x["entry"]
        dec = str(form.get(f"dec_{e['id']}") or "sigue")
        if dec == "retirar":
            db.update_entry(e["id"], withdrawn_round=cur + 1)
            retirados.append(e["name"])
        elif dec == "bye0":
            d = dict(e.get("byes_d") or {})
            d[str(cur + 1)] = "zero"
            db.update_entry(e["id"], byes=d)
            byes.append(e["name"])
    _auto_publicar(tid)
    partes = []
    if retirados:
        partes.append("Retirados: " + ", ".join(retirados))
    if byes:
        partes.append(f"Bye 0 en la ronda {cur + 1}: " + ", ".join(byes))
    return _ok(f"/admin/torneo/{tid}", "; ".join(partes) if partes else "Todos siguen en el torneo.")


@app.post("/admin/torneo/{tid}/partida/{pid}/resultado")
async def admin_partida_resultado(request: Request, tid: int, pid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    p = next((x for x in db.list_pairings(tid) if x["id"] == pid and not x.get("bye_type")), None)
    if not p:
        return _err(f"/admin/torneo/{tid}", "Partida no encontrada.")
    form = await request.form()
    val = str(form.get("result") or "").strip()
    if val not in VALID_RESULTS:
        return _err(f"/admin/torneo/{tid}/ronda/{p['round']}", "Resultado no válido.")
    db.set_result(pid, val)
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/ronda/{p['round']}", "Resultado actualizado.")


@app.post("/admin/torneo/{tid}/ronda/{n}/deshacer")
def admin_deshacer(tid: int, n: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    if int(t.get("current_round") or 0) != n:
        return _err(f"/admin/torneo/{tid}", "Solo se puede deshacer la última ronda emparejada.")
    try:
        swiss.undo_last_round(tid)
    except swiss.PairingError as exc:
        return _err(f"/admin/torneo/{tid}", str(exc))
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}", f"Ronda {n} deshecha.")


@app.get("/admin/torneo/{tid}/categorias", response_class=HTMLResponse)
def admin_categorias(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    cats = categories.load_custom(tid)
    enabled = categories.load_enabled(tid)
    grupos: dict[str, list[dict]] = {}
    for f in categories.FILTERS:
        if f["slug"] == "absoluto":
            continue
        grupos.setdefault(f["group"], []).append(
            {"slug": f["slug"], "label": f["label"], "on": f["slug"] in enabled})
    return templates.TemplateResponse(request, "admin/categorias.html", {
        "t": t, "cats": cats, "texto": categories.custom_to_text(cats),
        "kinds": categories.CUSTOM_KINDS, "flash": _flash(request), "app_name": APP_NAME,
        "super_podios": categories.load_super(tid),
        "grupos": [{"name": k, "opts": v} for k, v in grupos.items()],
        "ejemplos": "+50 | edad_min | 50\n+65 | edad_min | 65\nSub-2000 | elo_max | 2000\nSub-12 | edad_max | 11\nFemenino | femenino",
    })


@app.post("/admin/torneo/{tid}/categorias")
async def admin_categorias_post(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    form = await request.form()
    if form.get("activar"):
        slugs = [str(s) for s in form.getlist("cats")]
        categories.save_enabled(tid, slugs)
        categories.save_super(tid, bool(form.get("super")))
        _auto_publicar(tid)
        return _ok(f"/admin/torneo/{tid}/categorias",
                   f"Clasificaciones por categoría activadas: {len(slugs)}.")
    texto = str(form.get("texto") or "")
    try:
        cats = categories.parse_custom_text(texto)
    except ValueError as exc:
        return _err(f"/admin/torneo/{tid}/categorias", str(exc))
    categories.save_custom(tid, cats)
    _auto_publicar(tid)
    return _ok(f"/admin/torneo/{tid}/categorias", f"Guardadas {len(cats)} categorías propias.")


@app.get("/admin/torneo/{tid}/clasificacion", response_class=HTMLResponse)
def admin_clasificacion(request: Request, tid: int, cat: str = "todos", hasta: int = 0):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    pairings = db.list_pairings(tid)
    cur = int(t.get("current_round") or 0)
    if hasta and hasta > 0:
        pairings = [p for p in pairings if int(p["round"]) <= hasta]
    tbs = db.tournament_tiebreaks(t)
    custom = categories.load_custom(tid)
    rows = tiebreaks.compute_standings(t, entries, pairings, tbs, cat or "todos", custom=custom)
    t["links"] = _public_urls(t)
    return templates.TemplateResponse(request, "admin/clasificacion.html", {
        "t": t, "rows": rows, "tbs": tbs, "tb_labels": tiebreaks.TIEBREAK_LABELS,
        "filter_groups": tiebreaks.filter_groups(custom, categories.load_enabled(tid)), "cat": cat or "todos",
        "cat_label": categories.filter_label(cat or "todos", custom), "flash": _flash(request),
        "app_name": APP_NAME, "entries": entries, "hasta": hasta if hasta and hasta < cur else 0,
        "cur": cur,
    })


@app.get("/admin/torneo/{tid}/publicar", response_class=HTMLResponse)
def admin_publicar(request: Request, tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    urls = _public_urls(t)
    base = urls["base"]
    local = urls["local"]
    pub = urls["public"]
    cur = int(t.get("current_round") or 0)
    pages = [
        {"key": "home", "label": "Portada del torneo", "path": "", "desc": "Enlaces a todo"},
        {"key": "clasificacion", "label": "Clasificación general", "path": "/clasificacion", "desc": "Con desempates"},
        {"key": "proximas", "label": "Próxima ronda", "path": "/proximas", "desc": "Emparejamientos que vienen"},
        {"key": "ronda", "label": f"Ronda {cur or 1} (última)", "path": f"/ronda/{cur or 1}", "desc": "Mesas y resultados"},
        {"key": "jugadores", "label": "Jugadores inscritos", "path": "/jugadores", "desc": "Lista con Elo y club"},
    ]
    for pg in pages:
        pg["url_local"] = local + pg["path"]
        pg["url_public"] = (pub + pg["path"]) if pub else ""
        pg["qr_local"] = "/qr.svg?data=" + urllib.parse.quote(pg["url_local"], safe="")
        pg["qr_public"] = ("/qr.svg?data=" + urllib.parse.quote(pg["url_public"], safe="")) if pg["url_public"] else ""
        pg["pretty_local"] = pg["url_local"].replace("http://", "")
    cfg = estatico.config()
    url_perm = estatico.url_permanente(cfg["repo"], t["token"]) if (cfg["token"] and cfg["repo"]) else ""
    return templates.TemplateResponse(request, "admin/publicar.html", {
        "t": t, "urls": urls, "pages": pages, "qr_home_local": "/qr.svg?data=" + urllib.parse.quote(local, safe=""),
        "qr_home_public": ("/qr.svg?data=" + urllib.parse.quote(pub, safe="")) if pub else "",
        "flash": _flash(request), "app_name": APP_NAME, "tunnel": urls["tunnel"],
        "pub": {"repo": cfg["repo"], "token_set": bool(cfg["token"]), "auto": cfg["auto"],
                "url": url_perm,
                "qr": ("/qr.svg?data=" + urllib.parse.quote(url_perm, safe="")) if url_perm else ""},
    })


@app.post("/admin/torneo/{tid}/tunel")
def admin_tunel(tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    try:
        url = publish.start_tunnel(SERVER_PORT)
        db.update_tournament(tid, public_url=url)
    except Exception as exc:
        return _err(f"/admin/torneo/{tid}/publicar", f"No se pudo abrir el enlace público: {exc}")
    return _ok(f"/admin/torneo/{tid}/publicar", "Enlace público activo. Comparte el QR público.")


@app.post("/admin/torneo/{tid}/tunel/parar")
def admin_tunel_parar(tid: int):
    publish.stop_tunnel(SERVER_PORT)
    return _ok(f"/admin/torneo/{tid}/publicar", "Enlace público cerrado.")


@app.get("/admin/torneo/{tid}/trf")
def admin_trf(tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    text = trf.export_trf26(t, _load_entries(t), db.list_pairings(tid))
    fname = "".join(c for c in t["name"] if c.isalnum() or c in " _-").strip().replace(" ", "_") or "torneo"
    return Response(content=text, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{fname}.trf"'})


@app.get("/admin/torneo/{tid}/pdf")
def admin_pdf(tid: int):
    t = db.get_tournament(tid)
    if not t:
        return _err("/admin", "Torneo no encontrado.")
    entries = _load_entries(t)
    season = _season(t)
    for e in entries:
        e["labels"] = categories.labels(e, season)
    por_elo = sorted(entries, key=lambda e: (-(e.get("rating") or 0), db.normalize(e["name"])))
    pairings = db.list_pairings(tid)
    cur = int(t.get("current_round") or 0)
    tbs = db.tournament_tiebreaks(t)
    standings = tiebreaks.compute_standings(t, entries, pairings, tbs) if cur > 0 else []
    urls = _public_urls(t)
    cfg = estatico.config()
    perm = estatico.url_permanente(cfg["repo"], t["token"]) if (cfg["token"] and cfg["repo"]) else ""
    qr_url = perm or (urls.get("public") or "") or urls["local"]
    data = pdfdoc.generar_pdf(t, por_elo, pairings, qr_url, tbs, standings, tiebreaks.TIEBREAK_LABELS)
    fname = "".join(c for c in t["name"] if c.isalnum() or c in " _-").strip().replace(" ", "_") or "torneo"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})


# ====================================================================== PÚBLICO

def _pub_ctx(request: Request, token: str):
    t = db.get_tournament_by_token(token)
    if not t:
        return None, None
    entries = _load_entries(t)
    return t, entries


def _cat_tops(t: dict, entries: list[dict], pairings: list[dict],
              standings: list[dict] | None = None) -> list[dict]:
    """Podios (3 primeros) de cada categoría activada (se muestran en la página de Clasificación)."""
    cur = int(t.get("current_round") or 0)
    if standings is None:
        standings = tiebreaks.compute_standings(t, entries, pairings, db.tournament_tiebreaks(t))
    if cur <= 0 or not standings:
        return []
    season = _season(t)
    custom = categories.load_custom(t["id"])
    enabled = categories.load_enabled(t["id"])
    out = []
    for f in categories.filters_all(custom, enabled):
        if f["slug"] == "absoluto":
            continue
        filtradas = [r for r in standings if categories.matches(r["entry"], f["slug"], season, custom)]
        if filtradas:
            out.append({"slug": f["slug"], "label": f["label"], "group": f["group"],
                        "rows": [{"position": i + 1, "entry": r["entry"], "score": r["score"]}
                                 for i, r in enumerate(filtradas[:3])]})
    return out


@app.get("/p/{token}", response_class=HTMLResponse)
def pub_home(request: Request, token: str):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    pairings = db.list_pairings(t["id"])
    tbs = db.tournament_tiebreaks(t)
    standings = tiebreaks.compute_standings(t, entries, pairings, tbs)
    status, next_round = _status(t, entries)
    cur = int(t.get("current_round") or 0)
    # vista previa de la lista de jugadores (por Elo); la lista completa está en /jugadores
    season = _season(t)
    for e in entries:
        e["labels"] = categories.labels(e, season)
    jugadores_top = sorted(entries, key=lambda e: (-(e.get("rating") or 0), db.normalize(e["name"])))
    return templates.TemplateResponse(request, "public/home.html", {
        "t": t, "entries": entries, "top": standings[:5], "status": status, "cur": cur,
        "next_round": next_round, "total_entries": len(entries), "app_name": APP_NAME,
        "jugadores_top": jugadores_top[:10],
        "last_complete": (cur > 0 and db.round_complete(t["id"], cur)),
    })


@app.get("/p/{token}/clasificacion", response_class=HTMLResponse)
def pub_clasificacion(request: Request, token: str, cat: str = "todos", hasta: int = 0):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    pairings = db.list_pairings(t["id"])
    cur = int(t.get("current_round") or 0)
    if hasta and hasta > 0:
        pairings = [p for p in pairings if int(p["round"]) <= hasta]
    tbs = db.tournament_tiebreaks(t)
    custom = categories.load_custom(t["id"])
    rows = tiebreaks.compute_standings(t, entries, pairings, tbs, cat or "todos", custom=custom)
    cat_tops = []
    if (cat or "todos") == "todos":
        cat_tops = _cat_tops(t, entries, pairings, rows)
    return templates.TemplateResponse(request, "public/clasificacion.html", {
        "t": t, "rows": rows, "tbs": tbs, "tb_labels": tiebreaks.TIEBREAK_LABELS,
        "cat_tops": cat_tops,
        "filter_groups": tiebreaks.filter_groups(custom, categories.load_enabled(t["id"])), "cat": cat or "todos",
        "cat_label": categories.filter_label(cat or "todos", custom), "app_name": APP_NAME,
        "entries": entries, "cur": cur, "hasta": hasta if hasta and hasta < cur else 0,
    })


@app.get("/p/{token}/ronda/{n}", response_class=HTMLResponse)
def pub_ronda(request: Request, token: str, n: int):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    emap = {e["id"]: e for e in entries}
    rows = db.list_pairings(t["id"], n)
    cur = int(t.get("current_round") or 0)
    pts_map = _puntos_antes(t, entries, db.list_pairings(t["id"]), n)
    view = []
    for p in rows:
        if p["bye_type"]:
            view.append({"board": None, "white": emap.get(p["white_id"]), "black": None,
                         "w_pts": pts_map.get(p["white_id"], 0.0), "b_pts": None,
                         "result_txt": BYE_LABELS.get(p["bye_type"], p["bye_type"]), "bye": True, "p": p})
        else:
            res = p["result"] or ""
            view.append({"board": p["board"], "white": emap.get(p["white_id"]), "black": emap.get(p["black_id"]),
                         "w_pts": pts_map.get(p["white_id"], 0.0), "b_pts": pts_map.get(p["black_id"], 0.0),
                         "result_txt": RESULT_LABELS.get(res, "—") if res else "—", "bye": False, "p": p})
    return templates.TemplateResponse(request, "public/ronda.html", {
        "t": t, "n": n, "view": view, "entries": entries, "cur": cur, "emap": emap,
        "has_rows": bool(rows), "total_rounds": int(t.get("rounds") or 0),
        "complete": bool(rows) and db.round_complete(t["id"], n), "app_name": APP_NAME,
    })


@app.get("/p/{token}/proximas", response_class=HTMLResponse)
def pub_proximas(request: Request, token: str):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    emap = {e["id"]: e for e in entries}
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0)
    status, next_round = _status(t, entries)
    next_rows = []
    if status == "inscripcion":
        next_round = 1
    elif status == "en_curso" and cur > 0 and db.round_complete(t["id"], cur) and cur < total:
        next_round = cur + 1
    elif status == "en_curso":
        next_round = cur
    else:
        next_round = 0
    if next_round:
        pairings_all = db.list_pairings(t["id"])
        pts_map = _puntos_antes(t, entries, pairings_all, next_round)
        rows = db.list_pairings(t["id"], next_round)
        for p in rows:
            if p["bye_type"]:
                next_rows.append({"board": None, "white": emap.get(p["white_id"]), "black": None,
                                  "w_pts": pts_map.get(p["white_id"], 0.0), "b_pts": None,
                                  "bye_txt": BYE_LABELS.get(p["bye_type"], p["bye_type"]), "bye": True, "p": p})
            else:
                res = p["result"] or ""
                next_rows.append({"board": p["board"], "white": emap.get(p["white_id"]),
                                  "black": emap.get(p["black_id"]), "bye_txt": "", "bye": False,
                                  "w_pts": pts_map.get(p["white_id"], 0.0),
                                  "b_pts": pts_map.get(p["black_id"], 0.0),
                                  "result": res, "result_txt": RESULT_LABELS.get(res, "—") if res else "—",
                                  "p": p})
    rounds_info = [ln.strip() for ln in (t.get("rounds_info") or "").splitlines() if ln.strip()]
    return templates.TemplateResponse(request, "public/proximas.html", {
        "t": t, "next_round": next_round, "next_rows": next_rows, "status": status, "cur": cur,
        "total_rounds": total, "rounds_info": rounds_info, "entries": entries, "emap": emap,
        "app_name": APP_NAME, "has_next": bool(next_rows),
    })


@app.get("/p/{token}/jugadores", response_class=HTMLResponse)
def pub_jugadores(request: Request, token: str):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    season = _season(t)
    for e in entries:
        e["labels"] = categories.labels(e, season)
    entries.sort(key=lambda e: (-(e.get("rating") or 0), db.normalize(e["name"])))
    return templates.TemplateResponse(request, "public/jugadores.html", {
        "t": t, "entries": entries, "app_name": APP_NAME, "cur": int(t.get("current_round") or 0),
    })


@app.get("/p/{token}/jugador/{eid}", response_class=HTMLResponse)
def pub_jugador(request: Request, token: str, eid: int):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    emap = {e["id"]: e for e in entries}
    e = emap.get(eid)
    if not e:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    pairings = db.list_pairings(t["id"])
    recs, last_round = tiebreaks.build_records(t, entries, pairings)
    rec = recs[eid]
    tbs = db.tournament_tiebreaks(t)
    table = tiebreaks.compute_standings(t, entries, pairings, tbs)
    pos = next((r for r in table if r["entry_id"] == eid), None)
    history = []
    for r in range(1, last_round + 1):
        kind = rec["kind"].get(r)
        if kind is None:
            continue
        opp = emap.get(rec["opp"].get(r)) if rec["opp"].get(r) else None
        if kind == "game":
            res_txt = "1" if rec["pts"].get(r, 0) >= float(t.get("points_win", 1)) - 1e-9 else (
                "0" if rec["pts"].get(r, 0) <= float(t.get("points_loss", 0)) + 1e-9 else "½")
            color = "Blancas" if rec["color"].get(r) == "w" else "Negras"
        elif kind.startswith("forfeit"):
            res_txt = "+" if kind == "forfeit_win" else "−"
            color = "Blancas" if rec["color"].get(r) == "w" else "Negras"
        elif kind == "pab":
            res_txt, color = "PAB", "—"
        elif kind == "half":
            res_txt, color = "½ bye", "—"
        else:
            res_txt, color = "0 bye", "—"
        history.append({"round": r, "opp": opp, "color": color, "result": res_txt, "pts": rec["pts"].get(r, 0)})
    cur = int(t.get("current_round") or 0)
    total = int(t.get("rounds") or 0)
    next_game = None
    if cur > 0 and db.round_complete(t["id"], cur) and cur < total:
        nxt = cur + 1
    elif cur > 0 and not db.round_complete(t["id"], cur):
        nxt = cur
    elif cur == 0:
        nxt = 1
    else:
        nxt = 0
    if nxt:
        for p in pairings:
            if p["round"] == nxt and eid in (p["white_id"], p["black_id"]) and not p["bye_type"]:
                opp = emap.get(p["black_id"] if p["white_id"] == eid else p["white_id"])
                next_game = {"round": nxt, "board": p["board"], "opp": opp,
                             "color": "Blancas" if p["white_id"] == eid else "Negras",
                             "opp_color": "Negras" if p["white_id"] == eid else "Blancas"}
            elif p["round"] == nxt and p["bye_type"]:
                if eid in (p["white_id"], p["black_id"]):
                    next_game = {"round": nxt, "board": None, "opp": None,
                                 "color": BYE_LABELS.get(p["bye_type"], ""), "opp_color": ""}
    season = _season(t)
    return templates.TemplateResponse(request, "public/jugador.html", {
        "t": t, "e": e, "history": history, "pos": pos, "next_game": next_game,
        "labels": categories.labels(e, season), "app_name": APP_NAME, "cur": cur,
        "tbs": tbs, "tb_labels": tiebreaks.TIEBREAK_LABELS,
    })


@app.get("/p/{token}/cuadro", response_class=HTMLResponse)
def pub_cuadro(request: Request, token: str):
    t = db.get_tournament_by_token(token)
    if not t:
        return templates.TemplateResponse(request, "public/no_encontrado.html", {"app_name": APP_NAME}, status_code=404)
    entries = _load_entries(t)
    pairings = db.list_pairings(t["id"])
    recs, last_round = tiebreaks.build_records(t, entries, pairings)
    emap = {e["id"]: e for e in entries}
    tpn_of = {e["id"]: int(e.get("tpn") or 0) for e in entries}
    win = float(t.get("points_win", 1.0))
    loss = float(t.get("points_loss", 0.0))
    matrix = []
    for e in sorted(entries, key=lambda x: (int(x.get("tpn") or 0), x["id"])):
        rec = recs[e["id"]]
        cells = []
        for r in range(1, last_round + 1):
            kind = rec["kind"].get(r)
            if kind is None:
                cells.append({"txt": "", "cls": ""})
            elif kind == "game":
                opp_id = rec["opp"].get(r)
                opp_tpn = tpn_of.get(opp_id, 0)
                pts = rec["pts"].get(r, 0)
                res = "1" if pts >= win - 1e-9 else ("0" if pts <= loss + 1e-9 else "½")
                col = "B" if rec["color"].get(r) == "b" else "N"
                cells.append({"txt": f"{col} {res}", "cls": "win" if res == "1" else ("loss" if res == "0" else "draw"),
                              "opp": opp_id})
            elif kind.startswith("forfeit"):
                opp_id = rec["opp"].get(r)
                col = "B" if rec["color"].get(r) == "b" else "N"
                res = "+" if kind == "forfeit_win" else "−"
                cells.append({"txt": f"{col} {res}", "cls": "win" if kind == "forfeit_win" else "loss", "opp": opp_id})
            elif kind == "pab":
                cells.append({"txt": "PAB", "cls": "draw", "opp": None})
            elif kind == "half":
                cells.append({"txt": "½B", "cls": "draw", "opp": None})
            else:
                cells.append({"txt": "0B", "cls": "", "opp": None})
        matrix.append({"entry": e, "cells": cells, "score": rec["score"]})
    return templates.TemplateResponse(request, "public/cuadro.html", {
        "t": t, "matrix": matrix, "rounds": list(range(1, last_round + 1)),
        "emap": emap, "app_name": APP_NAME, "cur": int(t.get("current_round") or 0),
    })


# ====================================================================== API

@app.get("/api/fide")
def api_fide(q: str = ""):
    players, notice = fide.buscar(q)
    return JSONResponse({"players": players, "notice": notice})


@app.get("/qr.svg")
def qr_svg(data: str, scale: int = 4):
    svg = publish.qr_svg(data, scale=max(2, min(scale, 10)))
    return Response(content=svg, media_type="image/svg+xml",
                    headers={"Cache-Control": "public, max-age=3600"})


@app.get("/qr.png")
def qr_png(data: str, scale: int = 8):
    return Response(content=publish.qr_png(data, scale=max(4, min(scale, 16))), media_type="image/png")
