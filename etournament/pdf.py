"""PDF para imprimir desde la app: portada con QR grande, inscritos, clasificación y rondas.

Se genera en A4 con las fuentes estándar (Helvetica, latin-1): no necesita fuentes externas
ni Internet, así que funciona igual en Linux y Windows empaquetados.
"""
from __future__ import annotations

import io

from fpdf import FPDF

from . import tiebreaks

RESULT_TXT = {
    "1-0": "1-0",
    "0-1": "0-1",
    "1/2-1/2": "½-½",
    "1-0F": "+ -",   # incomparecencia: + se lleva el punto, - el que no comparece
    "0-1F": "- +",
    "0-0": "- -",
}
BYE_TXT = {
    "PAB": "Descanso (1 punto)",
    "LBYE": "Descansa",
    "HALF": "Bye ½ punto",
    "ZERO": "Bye 0 puntos",
    "FULL": "Bye 1 punto",
}
ANCHO_UTIL = 182.0  # mm útiles en A4 con márgenes de 14 mm


def _s(x) -> str:
    """Texto seguro para las fuentes estándar (latin-1)."""
    return str(x if x is not None else "").encode("latin-1", "replace").decode("latin-1")


def _qr_png(url: str) -> bytes:
    import segno

    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=16, border=1)
    return buf.getvalue()


class _PDF(FPDF):
    pie = ""

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120)
        self.cell(0, 4, _s(f"{self.pie} · página {self.page_no()}"), align="C")
        self.set_text_color(0)


def _titulo(pdf: _PDF, texto: str, size: float = 15) -> None:
    pdf.set_font("Helvetica", "B", size)
    pdf.cell(0, 8, _s(texto), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)


def _tabla(pdf: _PDF, cab: list[str], anchos: list[float], filas: list[list],
           aligns: list[str], size: float = 9, alto: float = 6.2) -> None:
    def cabecera() -> None:
        pdf.set_font("Helvetica", "B", size)
        pdf.set_fill_color(232, 232, 228)
        for h, w, a in zip(cab, anchos, aligns):
            pdf.cell(w, alto, _s(h), border=1, align=a, fill=True)
        pdf.cell(0, alto, "", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", size)

    def fila_celdas(fila: list) -> None:
        for val, w, a in zip(fila, anchos, aligns):
            txt = _s(val)
            maxc = max(4, int(w / (size * 0.185)))
            if len(txt) > maxc:
                txt = txt[: maxc - 1] + "."
            pdf.cell(w, alto, txt, border=1, align=a)
        pdf.cell(0, alto, "", new_x="LMARGIN", new_y="NEXT")

    cabecera()
    for fila in filas:
        if pdf.will_page_break(alto + 2):
            pdf.add_page()
            cabecera()
        fila_celdas(fila)


def generar_pdf(t: dict, entries: list[dict], pairings: list[dict], qr_url: str,
                tbs: list[str] | None = None, standings: list[dict] | None = None,
                tb_labels: dict | None = None) -> bytes:
    """Devuelve el PDF (bytes) con: portada QR + nombre, inscritos, clasificación y cada ronda."""
    tbs = tbs or []
    tb_labels = tb_labels or {}
    standings = standings or []
    nombre = t.get("name") or "Torneo"
    emap = {e["id"]: e for e in entries}
    try:
        recs, _ = tiebreaks.build_records(t, entries, pairings)
    except Exception:
        recs = {}

    def _pts_antes(eid, rnda) -> str:
        """Puntos del jugador antes de la ronda indicada (para revisar los emparejamientos)."""
        rec = recs.get(eid)
        if not rec:
            return ""
        v = sum(float(x or 0) for r, x in (rec.get("pts") or {}).items() if r < rnda)
        return f"{v:.1f}"

    pdf = _PDF(orientation="P", unit="mm", format="A4")
    pdf.pie = nombre
    pdf.set_margins(14, 14, 14)
    pdf.set_auto_page_break(True, margin=18)

    # ---------------- portada: nombre grande, QR enorme, nombre en grande debajo
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 26)
    pdf.multi_cell(0, 12, _s(nombre), align="C", new_x="LMARGIN", new_y="NEXT")
    meta = []
    if t.get("start_date"):
        rango = t["start_date"] + ((" - " + t["end_date"]) if t.get("end_date") and t["end_date"] != t["start_date"] else "")
        meta.append(rango)
    lugar = ", ".join(x for x in (t.get("venue"), t.get("city")) if x)
    if lugar:
        meta.append(lugar)
    if t.get("rounds"):
        meta.append(f"{t['rounds']} rondas")
    if meta:
        pdf.set_font("Helvetica", "", 12)
        pdf.multi_cell(0, 7, _s(" · ".join(meta)), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    qr = _qr_png(qr_url)
    qw = 140.0
    pdf.image(io.BytesIO(qr), x=(210 - qw) / 2, y=pdf.get_y(), w=qw, h=qw)
    pdf.set_y(pdf.get_y() + qw + 5)
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, _s("Escanea con el móvil para ver jugadores, rondas, resultados y clasificación"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 5, _s(qr_url), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 22)
    pdf.multi_cell(0, 11, _s(nombre), align="C", new_x="LMARGIN", new_y="NEXT")

    # ---------------- jugadores inscritos (en el orden recibido: por Elo)
    pdf.add_page()
    _titulo(pdf, f"Jugadores inscritos ({len(entries)})")
    filas = []
    for e in entries:
        nom = (f"{e.get('title')} " if e.get("title") else "") + (e.get("name") or "")
        filas.append([e.get("tpn") or "", nom, e.get("rating") or "—",
                      e.get("birth_year") or "—", e.get("club") or ""])
    _tabla(pdf, ["Nº", "Jugador", "Elo", "Año", "Club"], [10, 92, 14, 12, 54], filas,
           ["C", "L", "C", "C", "L"])

    # ---------------- clasificación (si hay rondas)
    if standings:
        pdf.add_page()
        _titulo(pdf, "Clasificación")
        cols_tb = tbs[:4]
        anchos = [10, 74, 12] + [round((ANCHO_UTIL - 96) / max(1, len(cols_tb)), 1)] * len(cols_tb)
        cab = ["#", "Jugador", "Pts"] + [_s(tb_labels.get(k, k)) for k in cols_tb]
        filas = []
        for r in standings:
            e = r["entry"]
            nom = (f"{e.get('title')} " if e.get("title") else "") + (e.get("name") or "")
            fila = [r["position"], nom, f"{r['score']:.1f}"]
            for k in cols_tb:
                v = r["tbs"].get(k)
                fila.append("" if v is None else f"{v:.1f}")
            filas.append(fila)
        _tabla(pdf, cab, anchos, filas, ["C", "L", "C"] + ["C"] * len(cols_tb), size=8.5)

    # ---------------- rondas emparejadas
    max_r = max([int(p["round"]) for p in pairings] or [0])
    for n in range(1, max_r + 1):
        prows = [p for p in pairings if int(p["round"]) == n]
        if not prows:
            continue
        pdf.add_page()
        _titulo(pdf, f"Ronda {n} · emparejamientos")
        games = sorted([p for p in prows if not p.get("bye_type")], key=lambda p: p.get("board") or 0)
        byes = [p for p in prows if p.get("bye_type")]
        filas = []
        for p in games:
            w_id, b_id = p.get("white_id"), p.get("black_id")
            w = emap.get(w_id) or {}
            b = emap.get(b_id) or {}
            res = (p.get("result") or "").strip()
            filas.append([p.get("board") or "", w.get("name", "") or "—", _pts_antes(w_id, n),
                          b.get("name", "") or "—", _pts_antes(b_id, n),
                          RESULT_TXT.get(res, res) if res else "—"])
        _tabla(pdf, ["Mesa", "Blancas", "Pts", "Negras", "Pts", "Resultado"],
               [12, 61, 11, 61, 11, 26], filas, ["C", "L", "C", "L", "C", "C"])
        if byes:
            pdf.ln(4)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 6, "Byes y descansos", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9.5)
            for p in byes:
                w = emap.get(p.get("white_id")) or {}
                pdf.cell(0, 5.5, _s(f"  {w.get('name', '')} — {BYE_TXT.get(p.get('bye_type'), p.get('bye_type'))}"),
                         new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
