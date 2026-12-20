/* ÉbanoTournament — interacciones de la interfaz */
(function () {
  'use strict';

  // ---------- Aspecto: modo claro/oscuro y color ----------
  (function () {
    var root = document.documentElement;
    var sel = document.getElementById('color-sel');
    var btn = document.getElementById('modo-btn');
    function pinta() {
      var m = root.getAttribute('data-modo') || 'claro';
      var c = root.getAttribute('data-color') || 'verde';
      if (sel) sel.value = c;
      if (btn) {
        btn.textContent = m === 'oscuro' ? '🌙' : '☀️';
        btn.title = m === 'oscuro' ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro';
      }
    }
    if (sel) {
      sel.addEventListener('change', function () {
        root.setAttribute('data-color', sel.value);
        try { localStorage.setItem('et_color', sel.value); } catch (e) {}
      });
    }
    if (btn) {
      btn.addEventListener('click', function () {
        var m = (root.getAttribute('data-modo') || 'claro') === 'oscuro' ? 'claro' : 'oscuro';
        root.setAttribute('data-modo', m);
        try { localStorage.setItem('et_modo', m); } catch (e) {}
        pinta();
      });
    }
    pinta();
  })();

  // ---------- Autocompletado FIDE (apellidos y nombre) ----------
  const input = document.getElementById('fide-q');
  const list = document.getElementById('fide-res');
  const status = document.getElementById('fide-status');
  if (input && list) {
    let timer = null, lastQuery = '', current = [];

    function setField(id, value) {
      const el = document.getElementById(id);
      if (el) el.value = value === 0 || value ? value : '';
    }

    function fill(p) {
      setField('f-name', p.name);
      setField('f-fide_id', p.fide_id);
      setField('f-fed', p.fed);
      setField('f-title', p.title);
      setField('f-rating', p.rating_std || '');
      setField('f-rating_rapid', p.rating_rapid || '');
      setField('f-rating_blitz', p.rating_blitz || '');
      setField('f-birth_year', p.birth_year || '');
      list.innerHTML = '';
      list.style.display = 'none';
      if (status) {
        status.textContent = 'Datos FIDE cargados: ' + p.name + ' (' + (p.fed || '—') + ', Elo ' +
          (p.rating_std || '—') + '). Revisa club y pulsa «Añadir jugador».';
        status.className = 'flash ok';
      }
      const club = document.getElementById('f-club');
      if (club) club.focus();
    }

    function draw(players, notice) {
      current = players || [];
      list.innerHTML = '';
      if (notice) {
        const d = document.createElement('div');
        d.className = 'ac-empty';
        d.textContent = notice;
        list.appendChild(d);
      }
      current.forEach(function (p) {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'ac-item';
        const left = document.createElement('span');
        left.className = 'ac-name';
        left.textContent = p.name + (p.title ? ' · ' + p.title : '');
        const right = document.createElement('span');
        right.className = 'ac-meta';
        right.textContent = [p.fed, p.rating_std || 'sin Elo', p.birth_year || ''].filter(Boolean).join(' · ');
        b.appendChild(left);
        b.appendChild(right);
        b.addEventListener('click', function () { fill(p); });
        list.appendChild(b);
      });
      if (!current.length && !notice) {
        const d = document.createElement('div');
        d.className = 'ac-empty';
        d.textContent = 'Sin coincidencias en la FIDE. Prueba con apellidos y nombre o añádelo a mano.';
        list.appendChild(d);
      }
      list.style.display = 'block';
    }

    function search(q) {
      if (q.trim().length < 3) { list.style.display = 'none'; return; }
      if (status) { status.textContent = 'Buscando en la FIDE…'; status.className = 'flash'; }
      fetch('/api/fide?q=' + encodeURIComponent(q))
        .then(function (r) { return r.json(); })
        .then(function (data) { draw(data.players, data.notice); if (status) status.textContent = ''; status.className = ''; })
        .catch(function () {
          if (status) { status.textContent = 'No se pudo buscar. ¿Sin conexión?'; status.className = 'flash err'; }
        });
    }

    input.addEventListener('input', function () {
      const q = input.value;
      if (q === lastQuery) return;
      lastQuery = q;
      clearTimeout(timer);
      timer = setTimeout(function () { search(q); }, 350);
    });
    input.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') { list.style.display = 'none'; }
    });
    document.addEventListener('click', function (ev) {
      if (!list.contains(ev.target) && ev.target !== input) list.style.display = 'none';
    });
  }

  // ---------- Botones de copiar ----------
  document.querySelectorAll('[data-copy]').forEach(function (el) {
    el.addEventListener('click', function () {
      const text = el.getAttribute('data-copy');
      if (navigator.clipboard) {
        navigator.clipboard.writeText(text).then(function () {
          const old = el.textContent;
          el.textContent = '¡Copiado!';
          setTimeout(function () { el.textContent = old; }, 1500);
        });
      }
    });
  });

  // ---------- Confirmaciones ----------
  document.querySelectorAll('form[data-confirm]').forEach(function (f) {
    f.addEventListener('submit', function (ev) {
      if (!window.confirm(f.getAttribute('data-confirm'))) ev.preventDefault();
    });
  });

  // ---------- Autoenvío de filtros ----------
  document.querySelectorAll('select[data-autosubmit]').forEach(function (s) {
    s.addEventListener('change', function () { s.form.submit(); });
  });

  // ---------- Barra de menú de escritorio ----------
  document.querySelectorAll('.menu-btn').forEach(function (btn) {
    btn.addEventListener('click', function (ev) {
      ev.stopPropagation();
      var m = btn.closest('.menu');
      var estaba = m.classList.contains('open');
      document.querySelectorAll('.menu.open').forEach(function (x) { x.classList.remove('open'); });
      if (!estaba) m.classList.add('open');
    });
  });
  document.addEventListener('click', function () {
    document.querySelectorAll('.menu.open').forEach(function (x) { x.classList.remove('open'); });
  });
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') document.querySelectorAll('.menu.open').forEach(function (x) { x.classList.remove('open'); });
  });

  // color desde el menú Ver
  document.querySelectorAll('[data-color-item]').forEach(function (b) {
    b.addEventListener('click', function () {
      var c = b.getAttribute('data-color-item');
      document.documentElement.setAttribute('data-color', c);
      try { localStorage.setItem('et_color', c); } catch (e) {}
      var sel = document.getElementById('color-sel');
      if (sel) sel.value = c;
      document.querySelectorAll('.menu.open').forEach(function (x) { x.classList.remove('open'); });
    });
  });
  var mm = document.getElementById('menu-modo');
  if (mm) mm.addEventListener('click', function (ev) {
    ev.preventDefault();
    var b = document.getElementById('modo-btn');
    if (b) b.click();
  });
  var mp = document.getElementById('menu-pantalla');
  if (mp) mp.addEventListener('click', function (ev) {
    ev.preventDefault();
    if (document.fullscreenElement) { document.exitFullscreen(); }
    else if (document.documentElement.requestFullscreen) { document.documentElement.requestFullscreen(); }
  });
  var mr = document.getElementById('menu-recargar');
  if (mr) mr.addEventListener('click', function (ev) { ev.preventDefault(); location.reload(); });

  // acciones de menú/barra que hacen POST (emparejar, cerrar aplicación…)
  document.querySelectorAll('[data-post]').forEach(function (el) {
    el.addEventListener('click', function (ev) {
      ev.preventDefault();
      var msg = el.getAttribute('data-confirm');
      if (msg && !window.confirm(msg)) return;
      var url = el.getAttribute('data-post');
      fetch(url, { method: 'POST' })
        .then(function (r) {
          if (r.redirected) { location.href = r.url; return; }
          if (url.indexOf('/api/salir') === 0) { window.close(); return; }
          location.reload();
        })
        .catch(function () { location.reload(); });
    });
  });

  // ---------- Lupa: buscar/filtrar filas de una tabla ----------
  function norm(s) {
    return (s || '').toString().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  }
  document.querySelectorAll('input[data-filtra]').forEach(function (inp) {
    var tabla = document.querySelector(inp.getAttribute('data-filtra'));
    if (!tabla) return;
    var filas = Array.prototype.slice.call(tabla.querySelectorAll('tbody tr')).filter(function (tr) {
      return !tr.hasAttribute('data-sin-filtro');
    });
    filas.forEach(function (tr) {
      tr.setAttribute('data-busq', norm(tr.getAttribute('data-buscar') || tr.textContent));
    });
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
    inp.addEventListener('search', filtrar);
    inp.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') ev.preventDefault(); });
  });

  // ---------- Columnas configurables y orden al pulsar la cabecera ----------
  (function () {
    function normTxt(s) {
      return (s || '').toString().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    }
    document.querySelectorAll('table[data-configurable]').forEach(function (tabla) {
      var id = tabla.getAttribute('data-configurable');
      var clave = 'et_cols_' + id;
      var cfg = {};
      try { cfg = JSON.parse(localStorage.getItem(clave) || '{}') || {}; } catch (e) { cfg = {}; }
      function casillas() {
        return document.querySelectorAll('input[data-col-toggle][data-tabla="' + id + '"]');
      }
      function aplica() {
        tabla.querySelectorAll('[data-col]').forEach(function (el) {
          var c = el.getAttribute('data-col');
          el.style.display = (cfg[c] === false) ? 'none' : '';
        });
        casillas().forEach(function (ch) {
          ch.checked = (cfg[ch.getAttribute('data-col-toggle')] !== false);
        });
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
          tabla.querySelectorAll('th[data-sort-click]').forEach(function (o) {
            o.removeAttribute('data-dir');
            o.textContent = o.textContent.replace(/ [\u25b2\u25bc]$/, '');
          });
          th.setAttribute('data-dir', dir === 1 ? 'asc' : 'desc');
          th.textContent = th.textContent.replace(/ [\u25b2\u25bc]$/, '') + (dir === 1 ? ' \u25b2' : ' \u25bc');
          var filas = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
          filas.sort(function (a, b) {
            var ca = a.querySelector('[data-col="' + col + '"]');
            var cb = b.querySelector('[data-col="' + col + '"]');
            var va = ca ? (ca.getAttribute('data-sort') || ca.textContent) : '';
            var vb = cb ? (cb.getAttribute('data-sort') || cb.textContent) : '';
            var na = parseFloat(String(va).replace(',', '.'));
            var nb = parseFloat(String(vb).replace(',', '.'));
            var num = !isNaN(na) && !isNaN(nb) && String(va).trim() !== '' && String(vb).trim() !== '';
            if (num) return (na - nb) * dir;
            return normTxt(va).localeCompare(normTxt(vb)) * dir;
          });
          filas.forEach(function (tr) { tbody.appendChild(tr); });
        });
      });
    });
  })();

  // ---------- Ronda: teclas rápidas 1-6 (resultado + salta a la siguiente mesa) ----------
  (function () {
    var TECLAS = {"1": "1-0", "2": "0-1", "3": "1/2-1/2", "4": "1-0F", "5": "0-1F", "6": "0-0"};
    var sels = Array.prototype.slice.call(document.querySelectorAll('select[name^="res_"]'));
    if (!sels.length) return;
    function irA(sel) {
      if (!sel) return;
      try { sel.focus({ preventScroll: true }); } catch (e) { sel.focus(); }
      if (sel.scrollIntoView) sel.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
    irA(sels.find(function (s) { return !s.value; }) || sels[0]);
    document.addEventListener('keydown', function (ev) {
      if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
      var t = ev.target, tag = t && t.tagName ? t.tagName : '';
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      var val = TECLAS[ev.key];
      if (!val) return;
      var activo = document.activeElement;
      var sel = null;
      if (tag === 'SELECT' && t.name && t.name.indexOf('res_') === 0) sel = t;
      else if (activo && activo.tagName === 'SELECT' && activo.name && activo.name.indexOf('res_') === 0) sel = activo;
      if (!sel) sel = sels.find(function (s) { return !s.value; }) || sels[0];
      ev.preventDefault();
      sel.value = val;
      sel.dispatchEvent(new Event('change', { bubbles: true }));
      var i = sels.indexOf(sel);
      if (i >= 0 && i + 1 < sels.length) irA(sels[i + 1]);
      else { var b = document.querySelector('form button[type="submit"]'); if (b) b.focus(); }
    });
  })();

  // ---------- Pulsar el nombre en la ronda: ver sus emparejamientos y cambiar resultados ----------
  document.addEventListener('click', function (ev) {
    var el = ev.target.closest ? ev.target.closest('[data-ficha-click]') : null;
    if (!el) return;
    var dlg = document.getElementById(el.getAttribute('data-ficha-click'));
    if (dlg && dlg.showModal) { try { dlg.showModal(); } catch (e) {} }
  });

  // ---------- Doble clic en el nombre del jugador: abrir ficha para editar ----------
  document.addEventListener('dblclick', function (ev) {
    var el = ev.target.closest ? ev.target.closest('[data-ficha]') : null;
    if (!el) return;
    ev.preventDefault();
    var dlg = document.getElementById(el.getAttribute('data-ficha'));
    if (dlg && dlg.showModal) { try { dlg.showModal(); } catch (e) {} }
  });
  document.addEventListener('click', function (ev) {
    var t = ev.target;
    if (t && t.matches && t.matches('[data-cerrar-dialog]')) {
      var d = t.closest('dialog'); if (d) d.close();
    }
    if (t && t.tagName === 'DIALOG' && t.classList.contains('modal')) t.close();  // clic en el fondo
  });

  // barra de estado: modo ventana
  setTimeout(function () {
    var sb = document.getElementById('sb-modo');
    if (sb) sb.textContent = window.pywebview ? 'Ventana de escritorio' : 'Navegador';
  }, 500);
})();
