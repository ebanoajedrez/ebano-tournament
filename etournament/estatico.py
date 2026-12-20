"""Enlace permanente: copia estática del torneo publicada en GitHub Pages.

El árbitro configura una vez un repositorio de GitHub (público) y un token; la app
genera una copia estática de las páginas públicas del torneo y la sube con la API
de GitHub. La dirección resultante es permanente:

    https://<usuario>.github.io/<repositorio>/<token-del-torneo>/index.html

Se puede publicar desde el primer día (inscripción) y se actualiza cada vez que
cambian jugadores, emparejamientos o resultados (botón o publicación automática).
"""
from __future__ import annotations

import base64
import json
import re
import threading
import urllib.error
import urllib.request
from datetime import datetime

from . import db


# Serializa las publicaciones: dos subidas a la vez (automática + manual) se pisan y GitHub da 409.
_PUB_LOCK = threading.RLock()


def config() -> dict:
    return {
        "repo": db.get_setting("gh_repo"),
        "token": db.get_setting("gh_token"),
        "auto": db.get_setting("gh_auto", "") != "0",  # activada salvo que se desmarque
    }


def url_permanente(repo: str, token: str) -> str:
    if not repo or "/" not in repo or not token:
        return ""
    owner, name = repo.split("/", 1)
    return f"https://{owner.strip().lower()}.github.io/{name.strip()}/{token}/"


_JS_TEMA = r"""<script>
(function () {
  var root = document.documentElement;
  var sel = document.getElementById('color-sel');
  var btn = document.getElementById('modo-btn');
  function pinta() {
    var m = root.getAttribute('data-modo') || 'claro';
    var c = root.getAttribute('data-color') || 'verde';
    if (sel) sel.value = c;
    if (btn) {
      btn.textContent = (m === 'oscuro' ? String.fromCodePoint(0x1F319) : String.fromCodePoint(0x2600, 0xFE0F));
      btn.title = (m === 'oscuro' ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro');
    }
  }
  if (sel) sel.addEventListener('change', function () {
    root.setAttribute('data-color', sel.value);
    try { localStorage.setItem('et_color', sel.value); } catch (e) {}
  });
  if (btn) btn.addEventListener('click', function () {
    var m = (root.getAttribute('data-modo') || 'claro') === 'oscuro' ? 'claro' : 'oscuro';
    root.setAttribute('data-modo', m);
    try { localStorage.setItem('et_modo', m); } catch (e) {}
    pinta();
  });
  pinta();
  // desplegable de clasificación (copia estática): navega a la página de esa categoría
  document.querySelectorAll('select[name="cat"]').forEach(function (sel) {
    sel.addEventListener('change', function () {
      var v = sel.value;
      location.href = (v === 'todos' || !v) ? 'clasificacion.html'
        : 'clasificacion-' + v.replace(/[^A-Za-z0-9_-]/g, '_') + '.html';
    });
  });
  // lupa: filtrar filas
  function norm(s) { return (s || '').toString().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(); }
  document.querySelectorAll('input[data-filtra]').forEach(function (inp) {
    var tabla = document.querySelector(inp.getAttribute('data-filtra'));
    if (!tabla) return;
    var filas = Array.prototype.slice.call(tabla.querySelectorAll('tbody tr'));
    filas.forEach(function (tr) { tr.setAttribute('data-busq', norm(tr.getAttribute('data-buscar') || tr.textContent)); });
    var cont = document.getElementById(inp.getAttribute('data-contador') || '');
    function filtrar() {
      var toks = norm(inp.value).split(/\s+/).filter(Boolean);
      var vis = 0;
      filas.forEach(function (tr) {
        var ok = toks.every(function (t) { return (tr.getAttribute('data-busq') || '').indexOf(t) >= 0; });
        tr.style.display = ok ? '' : 'none';
        if (ok) vis++;
      });
      if (cont) cont.textContent = toks.length ? (vis + ' de ' + filas.length + ' jugadores') : '';
    }
    inp.addEventListener('input', filtrar);
  });
  // columnas configurables y orden al pulsar cabecera
  document.querySelectorAll('table[data-configurable]').forEach(function (tabla) {
    var id = tabla.getAttribute('data-configurable');
    var clave = 'et_cols_' + id;
    var cfg = {};
    try { cfg = JSON.parse(localStorage.getItem(clave) || '{}') || {}; } catch (e) { cfg = {}; }
    function casillas() { return document.querySelectorAll('input[data-col-toggle][data-tabla="' + id + '"]'); }
    function aplica() {
      tabla.querySelectorAll('[data-col]').forEach(function (el) {
        el.style.display = (cfg[el.getAttribute('data-col')] === false) ? 'none' : '';
      });
      casillas().forEach(function (ch) { ch.checked = (cfg[ch.getAttribute('data-col-toggle')] !== false); });
    }
    casillas().forEach(function (ch) {
      ch.addEventListener('change', function () {
        cfg[ch.getAttribute('data-col-toggle')] = ch.checked;
        try { localStorage.setItem(clave, JSON.stringify(cfg)); } catch (e) {}
        aplica();
      });
    });
    aplica();
    var tbody = tabla.querySelector('tbody');
    tabla.querySelectorAll('th[data-sort-click]').forEach(function (th) {
      var col = th.getAttribute('data-sort-click');
      th.style.cursor = 'pointer';
      th.addEventListener('click', function () {
        var dir = th.getAttribute('data-dir') === 'asc' ? -1 : 1;
        var filas = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
        filas.sort(function (a, b) {
          var ca = a.querySelector('[data-col="' + col + '"]');
          var cb = b.querySelector('[data-col="' + col + '"]');
          var va = ca ? (ca.getAttribute('data-sort') || ca.textContent) : '';
          var vb = cb ? (cb.getAttribute('data-sort') || cb.textContent) : '';
          var na = parseFloat(String(va).replace(',', '.'));
          var nb = parseFloat(String(vb).replace(',', '.'));
          if (!isNaN(na) && !isNaN(nb) && String(va).trim() !== '' && String(vb).trim() !== '') return (na - nb) * dir;
          return norm(va).localeCompare(norm(vb)) * dir;
        });
        filas.forEach(function (tr) { tbody.appendChild(tr); });
      });
    });
  });
})();
</script>"""


def slug_file(slug: str) -> str:
    """Nombre de fichero seguro para una categoría (cat:0 → cat_0)."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", slug or "")


def _reescribir(html: str, token: str, cuando: str, version: str = "") -> str:
    """Convierte los enlaces /p/<token>/... en ficheros relativos para la copia estática."""
    tk = re.escape(token)
    html = re.sub(rf'href="/p/{tk}/ronda/(\d+)"', r'href="ronda-\1.html"', html)
    html = re.sub(rf'href="/p/{tk}/jugador/(\d+)"', r'href="jugador-\1.html"', html)
    # clasificación de una categoría → clasificacion-<slug>.html (slug saneado)
    def _map_cat(m):
        s = m.group(1)
        return 'href="clasificacion.html"' if s in ("todos", "") else 'href="clasificacion-' + slug_file(s) + '.html"'

    html = re.sub(rf'href="/p/{tk}/clasificacion\?cat=([^"&]+)(?:&amp;hasta=(\d+))?"', _map_cat, html)
    for suf, fn in (("/clasificacion", "clasificacion.html"), ("/proximas", "proximas.html"),
                    ("/jugadores", "jugadores.html"), ("/cuadro", "cuadro.html")):
        html = html.replace(f'href="/p/{token}{suf}', f'href="{fn}')
    html = html.replace(f'href="/p/{token}"', 'href="index.html"')
    q = f"?v={version}" if version else ""  # rompe la caché del CDN de Pages en cada publicación
    html = re.sub(r"/static/app\.css(\?v=[^\"]*)?", f"estilo.css{q}", html)
    html = re.sub(r"/static/icono\.png(\?v=[^\"]*)?", f"icono.png{q}", html)
    html = re.sub(r"/static/bandera-fide\.svg(\?v=[^\"]*)?", f"bandera-fide.svg{q}", html)
    html = re.sub(r'<script src="/static/app\.js\?v=[^"]*"></script>', "", html)
    html = html.replace("</head>", '<meta http-equiv="refresh" content="30"></head>', 1)
    corto = ""
    partes = cuando.split()
    if len(partes) == 2:
        corto = f"{partes[0][:5]} {partes[1][:5]}".strip()
    marca = ('<span class="actualizado" style="font-size:.72rem;font-weight:400;opacity:.75;margin-left:10px">'
             f"Actualizado a {corto}</span>")
    html = re.sub(r'(<a class="brand"[^>]*>.*?</a>)', lambda m: m.group(1) + marca, html, count=1, flags=re.S)
    html = html.replace("</body>", _JS_TEMA + "\n</body>", 1)
    return html


def exportar_estatico(t: dict, entries: list[dict], base_url: str) -> dict[str, bytes]:
    """Descarga las páginas públicas del torneo desde el servidor local y las deja listas
    como ficheros estáticos (index.html, clasificacion.html, ronda-N.html, jugador-ID.html…)."""
    import httpx

    token = t["token"]
    cur = int(t.get("current_round") or 0)
    pages: dict[str, str] = {
        "index.html": "",
        "clasificacion.html": "/clasificacion",
        "proximas.html": "/proximas",
        "jugadores.html": "/jugadores",
        "cuadro.html": "/cuadro",
    }
    for n in range(1, cur + 1):
        pages[f"ronda-{n}.html"] = f"/ronda/{n}"
    for e in entries:
        pages[f"jugador-{e['id']}.html"] = f"/jugador/{e['id']}"
    # una página de clasificación por cada categoría activada (enlaces «Ver completa» de los podios)
    from . import categories
    from urllib.parse import quote

    for f in categories.filters_all(categories.load_custom(t.get("id")), categories.load_enabled(t.get("id"))):
        if f["slug"] == "absoluto":
            continue
        pages[f"clasificacion-{slug_file(f['slug'])}.html"] = f"/clasificacion?cat={quote(f['slug'], safe=':')}"
    ahora = datetime.now()
    cuando = ahora.strftime("%d/%m/%Y %H:%M")
    version = ahora.strftime("%Y%m%d%H%M")
    files: dict[str, bytes] = {}
    with httpx.Client(base_url=base_url, timeout=40, follow_redirects=True) as c:
        css = c.get("/static/app.css").content
        icono = c.get("/static/icono.png").content
        bandera_fide = c.get("/static/bandera-fide.svg").content
        for name, path in pages.items():
            r = c.get(f"/p/{token}{path}")
            if r.status_code != 200:
                continue
            files[name] = _reescribir(r.text, token, cuando, version).encode("utf-8")
    files["estilo.css"] = css
    files["icono.png"] = icono
    files["bandera-fide.svg"] = bandera_fide
    files["version.json"] = json.dumps(
        {"token": token, "torneo": t["name"], "actualizado": cuando}, ensure_ascii=False
    ).encode("utf-8")
    return files


def _api(method: str, path: str, headers: dict, data: dict | None = None):
    req = urllib.request.Request(
        "https://api.github.com" + path, method=method, headers=headers,
        data=json.dumps(data).encode("utf-8") if data is not None else None,
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8") or "{}"
            return json.loads(body)
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("message", "")
        except Exception:
            msg = ""
        raise RuntimeError(f"GitHub ({e.code}): {msg or e.reason}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Sin conexión con GitHub: {e.reason}") from None


def _cabeceras(gh_token: str) -> dict:
    tok = (gh_token or "").strip()
    esquema = "token" if tok.startswith("ghp_") else "Bearer"
    return {
        "Authorization": f"{esquema} {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "EbanoTournament",
    }


def _asegurar_repo(repo: str, headers: dict) -> dict:
    """Devuelve la info del repositorio; si no existe y es del usuario del token, lo crea."""
    try:
        return _api("GET", f"/repos/{repo}", headers)
    except RuntimeError as e:
        msg = str(e)
        if "401" in msg:
            raise RuntimeError("El token de GitHub no es válido o ha caducado. Genera uno nuevo.") from None
        if "404" not in msg:
            raise
        owner, nombre = repo.split("/", 1)
        try:
            login = str(_api("GET", "/user", headers).get("login") or "")
        except RuntimeError:
            login = ""
        if login and login.lower() == owner.lower():
            try:
                _api("POST", "/user/repos", headers, {
                    "name": nombre, "private": False, "auto_init": True,
                    "description": "Torneos publicados por ÉbanoTournament",
                })
            except RuntimeError as e2:
                raise RuntimeError(f"No pude crear el repositorio {repo}: {e2}") from None
            import time as _time
            _time.sleep(2.0)
            return _api("GET", f"/repos/{repo}", headers)
        raise RuntimeError(
            f"El repositorio {repo} no existe (o el token no tiene acceso). "
            "Créalo público en github.com/new o corrige el nombre.") from None


def _publicar_arbol(files: dict[str, bytes], repo: str, headers: dict, token: str, branch: str) -> bool:
    """Sube todos los ficheros en UN solo commit con la API de árboles de Git (~5 llamadas).
    Devuelve False si GitHub no lo acepta, para caer al método fichero a fichero."""
    try:
        ref = _api("GET", f"/repos/{repo}/git/ref/heads/{branch}", headers)
        head_sha = ref["object"]["sha"]
        commit = _api("GET", f"/repos/{repo}/git/commits/{head_sha}", headers)
        base_tree = commit["tree"]["sha"]
        binarias = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".pdf", ".zip")
        tree = []
        for name, content in files.items():
            entry = {"path": f"docs/{token}/{name}", "mode": "100644", "type": "blob"}
            texto = not name.lower().endswith(binarias)
            if texto:
                try:
                    entry["content"] = content.decode("utf-8")
                except UnicodeDecodeError:
                    texto = False
            if not texto:
                # el árbol sólo admite content en utf-8: los binarios van como blob base64
                blob = _api("POST", f"/repos/{repo}/git/blobs", headers,
                            {"content": base64.b64encode(content).decode("ascii"), "encoding": "base64"})
                entry["sha"] = blob["sha"]
            tree.append(entry)
        nueva = _api("POST", f"/repos/{repo}/git/trees", headers,
                     {"base_tree": base_tree, "tree": tree})
        nuevo = _api("POST", f"/repos/{repo}/git/commits", headers,
                     {"message": f"EbanoTournament: publicar torneo {token}",
                      "tree": nueva["sha"], "parents": [head_sha]})
        _api("PATCH", f"/repos/{repo}/git/refs/heads/{branch}", headers,
             {"sha": nuevo["sha"], "force": False})
        return True
    except Exception:
        return False


def publicar_github(files: dict[str, bytes], repo: str, gh_token: str, token: str, branch: str | None = None) -> str:
    """Sube los ficheros a docs/<token>/ del repositorio y activa GitHub Pages si hace falta."""
    headers = _cabeceras(gh_token)
    repo = repo.strip().rstrip("/")
    if repo.startswith("http"):
        repo = repo.split("github.com/")[-1].strip("/")
    if repo.endswith(".git"):
        repo = repo[:-4]
    info = _asegurar_repo(repo, headers)
    branch = branch or info.get("default_branch") or "main"
    if _publicar_arbol(files, repo, headers, token, branch):
        files = {}  # ya subido en un único commit
    for name, content in files.items():
        path = f"docs/{token}/{name}"
        b64 = base64.b64encode(content).decode("ascii")
        body = {
            "message": f"EbanoTournament: {token}/{name}",
            "content": b64,
            "branch": branch,
        }
        for intento in range(3):
            try:
                cur = _api("GET", f"/repos/{repo}/contents/{path}?ref={branch}", headers)
                if cur.get("sha"):
                    body["sha"] = cur["sha"]
                if (cur.get("content") or "").replace("\n", "") == b64:
                    break  # el archivo ya es idéntico: no hace falta subirlo
            except RuntimeError as e:
                if "404" not in str(e):
                    raise
            try:
                _api("PUT", f"/repos/{repo}/contents/{path}", headers, body)
                break
            except RuntimeError as e:
                if "409" in str(e) and intento < 2:
                    continue  # lo cambiaron a la vez: reintentar con el sha nuevo
                raise
    # activar Pages (rama principal, carpeta /docs) si no lo está
    try:
        _api("GET", f"/repos/{repo}/pages", headers)
    except RuntimeError as e:
        if "404" in str(e):
            try:
                _api("POST", f"/repos/{repo}/pages", headers,
                     {"source": {"branch": branch, "path": "/docs"}})
            except RuntimeError as e2:
                if "409" not in str(e2):  # 409 = ya existe
                    raise
        else:
            raise
    return url_permanente(repo, token)


def publicar_torneo(tid: int, base_url: str) -> tuple[bool, str]:
    """Exporta y publica el torneo con la configuración guardada. (ok, url o error)."""
    with _PUB_LOCK:
        return _publicar_torneo(tid, base_url)


def _publicar_torneo(tid: int, base_url: str) -> tuple[bool, str]:
    t = db.get_tournament(tid)
    if not t:
        return False, "Torneo no encontrado."
    cfg = config()
    if not cfg["repo"] or "/" not in cfg["repo"]:
        return False, "Configura primero el repositorio de GitHub (por ejemplo ebanoajedrez/torneos)."
    if not cfg["token"]:
        return False, "Falta el token de GitHub."
    files = exportar_estatico(t, db.list_entries(tid), base_url)
    url = publicar_github(files, cfg["repo"], cfg["token"], t["token"])
    return True, url


def auto_publicar(tid: int, base_url: str, callback=None) -> None:
    """Publicación en segundo plano si está configurada y activada."""
    cfg = config()
    if not (cfg["repo"] and cfg["token"] and cfg["auto"]):
        return

    def _trabajo():
        try:
            ok, res = publicar_torneo(tid, base_url)
        except Exception as exc:  # noqa: BLE001
            ok, res = False, str(exc)
        if callback:
            try:
                callback(ok, res)
            except Exception:
                pass

    threading.Thread(target=_trabajo, daemon=True).start()
