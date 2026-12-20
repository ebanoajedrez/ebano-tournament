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
  });

  // barra de estado: modo ventana
  setTimeout(function () {
    var sb = document.getElementById('sb-modo');
    if (sb) sb.textContent = window.pywebview ? 'Ventana de escritorio' : 'Navegador';
  }, 500);
})();
