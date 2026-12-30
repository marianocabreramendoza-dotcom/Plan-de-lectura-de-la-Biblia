/* Biblia en un año — guía de lectura diaria según el año litúrgico católico.
 * Vanilla JS, sin dependencias. Dos partes:
 *   1) Calendario: funciones puras (se pueden probar con Node: `node tests/calendario.test.js`).
 *   2) Interfaz: solo se ejecuta si existe `document`.
 */
'use strict';

/* ======================================================================
 * 1) CALENDARIO LITÚRGICO
 * Las fechas se manejan como "número de día" (días desde 1970-01-01 UTC),
 * así no hay problemas de zona horaria ni de horario de verano.
 * ==================================================================== */
const Calendario = (() => {
  const DIAS = ['dom', 'lun', 'mar', 'mie', 'jue', 'vie', 'sab'];
  const dn = (y, m, d) => Math.floor(Date.UTC(y, m - 1, d) / 864e5);
  const aFecha = n => new Date(n * 864e5);                 // Date en UTC
  const anio = n => aFecha(n).getUTCFullYear();
  const dow = n => (n + 4) % 7;                              // 0 = domingo

  // Pascua gregoriana (algoritmo de Meeus/Jones/Butcher)
  function pascua(y) {
    const a = y % 19, b = Math.floor(y / 100), c = y % 100;
    const d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25);
    const g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7;
    const m = Math.floor((a + 11 * h + 22 * l) / 451);
    const mes = Math.floor((h + l - 7 * m + 114) / 31), dia = ((h + l - 7 * m + 114) % 31) + 1;
    return dn(y, mes, dia);
  }

  // 1.er domingo de Adviento: el domingo más cercano al 30 de noviembre = 4.º domingo antes de Navidad
  function adviento(y) {
    const nav = dn(y, 12, 25), w = dow(nav);
    return nav - (w === 0 ? 28 : w + 21);
  }

  // Primer lunes estrictamente posterior al 6 de enero: arranque del Tiempo Ordinario en este plan
  function inicioOrdinario(y) {
    const e = dn(y, 1, 6);
    return e + (((8 - dow(e)) % 7) || 7);
  }

  /**
   * Localiza una fecha en el plan.
   * ctx.ord: lista ordenada de ids de los días del Tiempo Ordinario del plan.
   * Devuelve { id, tiempo? } o { id: null, motivo } si el plan no prevé lectura.
   */
  function localizar(D, ctx) {
    const y = anio(D), A1 = adviento(y), nav = dn(y, 12, 25);
    const E = pascua(y), SEP = E - 63, PEN = E + 49, ORD = inicioOrdinario(y);

    if (D >= A1) {                                           // Adviento y Navidad (año civil y)
      if (D < nav - 1) {
        const k = D - A1, w = Math.floor(k / 7) + 1;
        // el plan solo trae DOM y MIÉ en la 4.ª semana (Rut se lee en el Ordinario; pensado para años en que el 24 cae en jueves)
        if (w === 4 && k % 7 > 3) return { id: null, motivo: 'adviento' };
        return { id: `adv-${w}-${DIAS[k % 7]}` };
      }
      if (D === nav - 1) return { id: 'adv-24dic' };
      if (D === nav) return { id: 'nav-25dic' };
      if (D <= nav + 4) return { id: `nav-ester-${D - nav}` };
      return { id: `nav-epi-${D - nav - 4}` };                // 30 y 31 de diciembre (nav-epi-1 y 2)
    }
    if (D < ORD) {                                           // 1 enero … primer lunes tras la Epifanía
      const k = D - dn(y - 1, 12, 25) - 4;                   // 1 ene = nav-epi-3 … 6 ene (Epifanía) = nav-epi-8
      return k <= 8 ? { id: `nav-epi-${k}` } : { id: null, motivo: 'navidad' };
    }
    if (D < SEP) return { id: ctx.ord[D - ORD] || null, motivo: 'fin' };
    if (D < E) {                                             // Septuagésima → Sábado Santo (9 semanas)
      const k = D - SEP, w = Math.floor(k / 7);
      return { id: w < 3 ? `sep-${w + 1}-${DIAS[k % 7]}` : `cua-${w - 2}-${DIAS[k % 7]}` };
    }
    if (D < PEN) {                                           // Pascua: 7 semanas desde el Domingo de Resurrección
      const k = D - E;
      return { id: `pas-${Math.floor(k / 7) + 1}-${DIAS[k % 7]}` };
    }
    if (D < PEN + 14) {                                      // Octava de Pentecostés y Trinidad
      const k = D - PEN;
      return { id: `pen-${Math.floor(k / 7) + 1}-${DIAS[k % 7]}` };
    }
    // Tiempo Ordinario tras Pentecostés: continúa donde se interrumpió antes de la Septuagésima
    const idx = (SEP - ORD) + (D - (PEN + 14));
    return { id: ctx.ord[idx] || null, motivo: 'fin' };
  }

  // Mapa id → número de día para el año litúrgico que contiene a D (de Adviento a Adviento)
  function mapaAnio(D, ctx) {
    const y = anio(D);
    const ini = D >= adviento(y) ? adviento(y) : adviento(y - 1);
    const fin = D >= adviento(y) ? adviento(y + 1) : adviento(y);
    const mapa = {};
    for (let n = ini; n < fin; n++) {
      const r = localizar(n, ctx);
      if (r.id && !(r.id in mapa)) mapa[r.id] = n;
    }
    return mapa;
  }

  return { DIAS, dn, aFecha, anio, dow, pascua, adviento, inicioOrdinario, localizar, mapaAnio };
})();

/* ----------------------------------------------------------------------
 * Resolución de referencias ("5:22-6:1", "8:18b-23", "4:1-5:*") sobre el texto
 * ------------------------------------------------------------------- */
const Refs = (() => {
  const RE = /^(\d+):(\d+[a-z]*)(?:-(?:(\d+):)?(\d+[a-z]*|\*))?$/;
  const base = s => parseInt(s, 10);
  const conLetra = s => /[a-z]$/.test(s);

  function parse(rg) {
    const m = RE.exec(rg.trim());
    if (!m) return null;
    const c1 = +m[1], v1 = m[2];
    if (m[4] === undefined) return { c1, v1, c2: c1, v2: v1 };
    return { c1, v1, c2: m[3] ? +m[3] : c1, v2: m[4] };
  }

  /** Devuelve { versos: [{c, n, t, parcial}], completo } */
  function versos(caps, rg) {
    const r = parse(rg);
    if (!r || !caps) return { versos: [], completo: false };
    // Sufijos de letra mayores que «c» (1:1a-1l, 4:17b-17m…) son los suplementos griegos de Ester: no existen con esa numeración
    if (/[d-z]/.test(r.v1.replace(/^\d+/, '')) || /[d-z]/.test(r.v2.replace(/^\d+/, ''))) return { versos: [], completo: false, suplemento: true };
    const out = [];
    let completo = true;
    for (let c = r.c1; c <= r.c2; c++) {
      const arr = caps[String(c)];
      if (!arr || !arr.length) { completo = false; continue; }
      let lo = 0, hi = arr.length - 1, parcLo = false, parcHi = false;
      if (c === r.c1) {
        let i = arr.findIndex(x => x[0] === r.v1);
        if (i < 0) { i = arr.findIndex(x => base(x[0]) >= base(r.v1)); parcLo = conLetra(r.v1); }
        lo = i < 0 ? arr.length : i;
      }
      if (c === r.c2 && r.v2 !== '*') {
        let j = -1;
        for (let k = arr.length - 1; k >= 0; k--) if (arr[k][0] === r.v2) { j = k; break; }
        if (j < 0) {
          for (let k = arr.length - 1; k >= 0; k--) if (base(arr[k][0]) <= base(r.v2)) { j = k; break; }
          parcHi = conLetra(r.v2);
        }
        hi = j;
      }
      for (let i = lo; i <= hi; i++) {
        out.push({ c, n: arr[i][0], t: arr[i][1], parcial: (i === lo && parcLo) || (i === hi && parcHi) });
      }
    }
    return { versos: out, completo };
  }

  /* Suplementos griegos de Ester: el plan usa la numeración con letras (1:1a-1l…); en Vatican.va son capítulos
   * aparte. Se guardan en est.json como capítulos 101, 103, 104, 105, 108 y 110 y se enlazan aquí. */
  const SUPLEMENTOS = {
    est: {
      '1:1a-1l': '101:1-11', '1:1m-1r': '101:12-17', '1:1s-9': '1:1-9', '3:13b-15': '103:1-7;3:14-15',
      '4:17b-17m': '104:1-11', '4:17n-17gg': '104:12-30', '8:12b-12x': '108:1-21', '10:3b-3l': '110:1-10', '10:3m': '110:11'
    },
    // Daniel: en dn.json los suplementos griegos son los capítulos 103 (3,24-90), 113 (Susana) y 114 (Bel y el dragón)
    dn: { '3:24s-90s': '103:24-90', '13:1-64': '113:1-64', '14:1-42': '114:1-42' }
  };
  const equivalencias = (libro, rg) => ((SUPLEMENTOS[libro] || {})[rg] || rg).split(';');

  const inicio = rg => { const p = parse(rg.split(';')[0]); return p ? `${p.c1}:${p.v1}` : ''; };
  const fin = rg => {
    const partes = rg.split(';'); const p = parse(partes[partes.length - 1]);
    return p ? `${p.c2}:${p.v2}` : '';
  };
  return { parse, versos, inicio, fin, equivalencias, SUPLEMENTOS };
})();

if (typeof module !== 'undefined' && module.exports) module.exports = { Calendario, Refs };

/* ======================================================================
 * 2) INTERFAZ
 * ==================================================================== */
if (typeof document !== 'undefined') (function () {
  const KEY = 'bpa:v1';
  const VATICAN = 'https://www.vatican.va/archive/ESL0506/_INDEX.HTM';
  const FUENTES = [14, 16, 18, 20, 23];     // px del texto; la lectura larga agradece tamaños generosos

  /* ---------- estado ---------- */
  const S = { planes: [], plan: null, tiempos: [], libros: {}, dias: {}, orden: [], ordenes: {}, ctx: { ord: [] }, mapa: {}, textos: {} };
  let P = { hechos: {}, grupos: {}, ultimo: null, tema: 'auto', fs: 2, solo: false, plan: 'oficio' };

  /* ---------- almacenamiento seguro ---------- */
  const mem = {};
  const store = {
    get() { try { return localStorage.getItem(KEY); } catch (e) { return mem[KEY] || null; } },
    set(v) { try { localStorage.setItem(KEY, v); } catch (e) { mem[KEY] = v; } }
  };
  function cargarProgreso() {
    try { const o = JSON.parse(store.get() || 'null'); if (o && typeof o === 'object') P = Object.assign(P, o); } catch (e) { /* ignorar */ }
  }
  const guardar = () => store.set(JSON.stringify(P));

  /* ---------- utilidades DOM ---------- */
  const $ = (s, r = document) => r.querySelector(s);
  function h(tag, attrs, ...hijos) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const x of hijos.flat(Infinity)) if (x != null && x !== false) el.append(x.nodeType ? x : document.createTextNode(x));
    return el;
  }
  const NOMBRE_DIA = { dom: 'Domingo', lun: 'Lunes', mar: 'Martes', mie: 'Miércoles', jue: 'Jueves', vie: 'Viernes', sab: 'Sábado' };
  const fmtLargo = new Intl.DateTimeFormat('es', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
  const fmtCorto = new Intl.DateTimeFormat('es', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const cap1 = s => s.charAt(0).toUpperCase() + s.slice(1);
  const iso = n => Calendario.aFecha(n).toISOString().slice(0, 10);

  function hoyDn() {
    const q = new URLSearchParams(location.search).get('hoy');      // ?hoy=2026-12-18 (pruebas)
    if (q && /^\d{4}-\d{2}-\d{2}$/.test(q)) { const [y, m, d] = q.split('-').map(Number); return Calendario.dn(y, m, d); }
    const t = new Date();
    return Calendario.dn(t.getFullYear(), t.getMonth() + 1, t.getDate());
  }

  /* ---------- carga de datos ---------- */
  async function json(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    return r.json();
  }

  function indexar(t) {
    for (const w of t.semanas) {
      for (const d of w.dias) {
        const grupos = []; let g = { libro: null, items: [] };
        for (const it of d.items) {
          if (it.libro) { if (g.libro || g.items.length) grupos.push(g); g = { libro: it.libro, opt: !!it.opt, items: [] }; }
          else g.items.push(it);
        }
        if (g.libro || g.items.length) grupos.push(g);
        d.grupos = grupos;
        d.leibles = grupos.filter(x => x.libro && !x.opt && x.items.some(i => i.r || i.p)).length;
        d.tiempo = t; d.semana = w; d.plan = t.plan;
        S.dias[d.id] = d; S.orden.push(d.id); (S.ordenes[t.plan] = S.ordenes[t.plan] || []).push(d.id);
        if (t.id === 'ordinario') S.ctx.ord.push(d.id);
      }
    }
  }

  async function iniciar() {
    const [idx, libs, pl] = await Promise.all([json('data/indice.json'), json('data/libros.json'), json('data/planes.json')]);
    for (const l of libs.libros) S.libros[l.id] = l;
    S.planes = pl.planes;
    const oficio = await Promise.all(idx.tiempos.map(t => json(`data/plan/${t.archivo.replace(/^.*\//, '')}`)));
    oficio.forEach(t => { t.plan = 'oficio'; });
    const otros = await Promise.all(S.planes.filter(p => p.archivo && p.id !== 'oficio').map(async p => {
      const ts = (await json(`data/${p.archivo}`)).tiempos; ts.forEach(t => { t.plan = p.id; }); return ts;
    }));
    S.tiempos = [...otros.flat(), ...oficio];
    S.planes.filter(p => p.archivo).forEach(p => { S.ordenes[p.id] = S.ordenes[p.id] || []; });
    S.tiempos.forEach(indexar);
    S.mapa = Calendario.mapaAnio(hoyDn(), S.ctx);
  }

  function textoLibro(id) {
    if (!S.textos[id]) {
      S.textos[id] = fetch(`data/biblia/${id}.json`).then(r => (r.ok ? r.json() : null)).then(j => (j && j.caps) || null).catch(() => null);
    }
    return S.textos[id];
  }

  /* ---------- progreso ---------- */
  const contable = d => d.leibles > 0;
  const hecho = id => !!P.hechos[id];
  function marcarDia(id, v) {
    const d = S.dias[id];
    if (v) { P.hechos[id] = 1; P.grupos[id] = d.grupos.map((g, i) => (g.libro ? i : -1)).filter(i => i >= 0); }
    else { delete P.hechos[id]; delete P.grupos[id]; }
    P.ultimo = id; guardar();
  }
  function marcarGrupo(id, i, v) {
    const d = S.dias[id];
    const set = new Set(P.grupos[id] || []);
    v ? set.add(i) : set.delete(i);
    const todos = d.grupos.every((g, k) => !g.libro || g.opt || set.has(k));
    if (set.size) P.grupos[id] = [...set]; else delete P.grupos[id];
    todos && set.size ? (P.hechos[id] = 1) : delete P.hechos[id];
    P.ultimo = id; guardar();
  }
  function contar(dias) {
    let t = 0, c = 0;
    for (const d of dias) if (contable(d)) { t++; if (hecho(d.id)) c++; }
    return { t, c, pct: t ? Math.round((100 * c) / t) : 0 };
  }
  const diasDe = t => t.semanas.flatMap(w => w.dias);
  const barra = (pct, cls) => h('span', { class: 'barra ' + (cls || ''), role: 'presentation' }, h('i', { style: `width:${pct}%` }));

  /* ---------- presentación de referencias ---------- */
  const nombreLibro = id => (S.libros[id] ? S.libros[id].nombre : id);
  const abrev = id => (S.libros[id] ? S.libros[id].abrev : id);
  const fmtRef = (id, r) => `${abrev(id)} ${r.split(';').join('; ')}`;

  function resumenDia(d) {
    if (d.resumen) return d.resumen;
    return d.grupos.filter(g => g.libro && !g.opt && g.libro !== 'cuento').map(g => {
      const rs = g.items.filter(i => i.r);
      if (!rs.length) return nombreLibro(g.libro);
      const a = Refs.inicio(rs[0].r), b = Refs.fin(rs[rs.length - 1].r);
      return `${nombreLibro(g.libro)} ${a}${a === b ? '' : '–' + b}`;
    }).join(' · ');
  }
  function etiquetaDia(d) {
    if (d.etiqueta) return d.etiqueta;
    const n = NOMBRE_DIA[d.id.split('-').pop()];
    if (n) return n;
    if (d.id === 'adv-24dic') return '24 de diciembre';
    if (d.id === 'nav-25dic') return 'Natividad del Señor';
    return d.dia || d.id;
  }
  const fechaDe = id => {
    const m = /^cro-(\d\d)(\d\d)$/.exec(id);
    if (m) return Calendario.dn(Calendario.anio(hoyDn()), +m[1], +m[2]);     // plan cronológico: día del calendario, del año en curso
    return S.mapa[id] != null ? S.mapa[id] : null;
  };
  const tituloDia = d => `${cap1(etiquetaDia(d))} · ${d.plan === 'oficio' ? d.semana.nombre : d.tiempo.nombre}`;
  const uni = plan => (plan === 'ninos' ? ['relatos', 'relato', 'Relato'] : ['días', 'día', 'Día']);
  const planDe = id => S.planes.find(p => p.id === id) || {};
  const colorDe = t => COLOR[t.id] || '';
  const raiz = id => [['Planes', '#/'], [planDe(id).nombre, `#/plan/${id}`]];

  /* ---------- plantilla común ---------- */
  const COLOR = { adviento: 'morado', navidad: 'dorado', septuagesima: 'morado', cuaresma: 'morado', pascua: 'dorado', pentecostes: 'rojo', ordinario: 'verde' };
  let litActual = 'ordinario';
  const main = $('#contenido');
  function pintar(titulo, nodos, lit) {
    litActual = lit || litActual;
    document.title = titulo ? `${titulo} · Ad Fontes` : 'Planes de lectura de la Biblia del Movimiento de Renovación Cultural Ad Fontes';
    main.replaceChildren(...nodos.filter(Boolean));
    window.scrollTo(0, 0);
    main.focus({ preventScroll: true });
    actualizarChrome();
  }

  function actualizarChrome() {
    const plan = S.plan || P.plan || 'oficio';
    const g = contar((S.ordenes[plan] || []).map(id => S.dias[id]));
    $('#menu-titulo').textContent = planDe(plan).nombre || 'Plan de lectura';
    $('#ir-fecha').hidden = !planDe(plan).fechas;
    $('#prog-global i').style.width = g.pct + '%';
    $('#prog-global').setAttribute('aria-valuenow', g.pct);
    $('#prog-texto').textContent = `${g.c} de ${g.t} ${uni(plan)[0]} · ${g.pct} %`;
    const ul = $('#lista-tiempos');
    ul.replaceChildren(...S.tiempos.filter(t => t.plan === plan).map(t => {
      const c = contar(diasDe(t));
      return h('li', { class: colorDe(t) }, h('a', { href: `#/tiempo/${t.id}` }, h('span', {}, h('span', { class: 'punto ' + colorDe(t) }), t.nombre), h('small', {}, `${c.pct} %`), barra(c.pct)));
    }));
    document.documentElement.dataset.tema = P.tema;
    document.documentElement.dataset.lit = litActual;
    document.documentElement.style.setProperty('--fs', FUENTES[P.fs] + 'px');
    $('#btn-tema').setAttribute('aria-pressed', temaEfectivo() === 'dark');
    $('#chk-solo').checked = !!P.solo;
  }
  const temaEfectivo = () => (P.tema === 'auto' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : P.tema);

  /* ---------- vistas ---------- */
  /* Portada: las tarjetas de los cinco planes de lectura */
  function vistaInicio() {
    S.plan = null;
    const tarjeta = p => {
      const listo = !!p.archivo, c = listo ? contar((S.ordenes[p.id] || []).map(id => S.dias[id])) : null;
      const cuerpo = [h('span', { class: 'sub-plan' }, p.sub), h('span', { class: 'nom' }, p.nombre), h('span', { class: 'meta' }, p.desc),
        listo ? h('span', { class: 'meta' }, `${c.c}/${c.t} ${uni(p.id)[0]} · ${c.pct} %`) : h('span', { class: 'insignia' }, 'Próximamente'),
        listo ? barra(c.pct) : null];
      return h('li', { class: listo ? '' : 'proximamente' }, listo ? h('a', { href: `#/plan/${p.id}` }, cuerpo) : h('div', { class: 'tarjeta-off', 'aria-disabled': 'true' }, cuerpo));
    };
    pintar('', [h('header', { class: 'portada' },
      h('span', { class: 'logo', role: 'img', 'aria-label': 'Logo de Ad Fontes' }),
      h('h1', { class: 'titulo' }, 'Planes de lectura de la Biblia'),
      h('p', { class: 'movimiento' }, 'Movimiento de Renovación Cultural Ad Fontes'),
      h('p', { class: 'lead' }, 'Cinco caminos para leer la Biblia: elige el que mejor se adapte a ti. Cada plan guarda su propio progreso.')),
      h('h2', { class: 'sub' }, 'Planes de lectura'),
      h('ol', { class: 'lista tiempos planes' }, S.planes.map(tarjeta))], 'ordinario');
  }

  /* «Hoy» de cada plan: liturgia (plan 5), día del calendario (plan 4) o primer día pendiente (plan 3) */
  function hoyDe(plan) {
    if (plan === 'oficio') { const r = Calendario.localizar(hoyDn(), S.ctx); return r.id && S.dias[r.id] ? r.id : null; }
    if (plan === 'cronologico') {
      const [y, m, d] = iso(hoyDn()).split('-').map(Number);
      const id = `cro-${String(m).padStart(2, '0')}${String(m === 2 && d === 29 ? 28 : d).padStart(2, '0')}`;
      return S.dias[id] ? id : null;
    }
    const orden = S.ordenes[plan] || [];
    return orden.find(id => contable(S.dias[id]) && !hecho(id)) || null;
  }

  function vistaPlan(id) {
    const p = S.planes.find(x => x.id === id);
    if (!p) return vistaNoEncontrada();
    S.plan = id; P.plan = id; guardar();
    if (!p.archivo) {
      return pintar(p.nombre, [migas([['Planes', '#/'], [p.nombre]]), h('h1', { class: 'titulo' }, p.nombre),
        h('p', { class: 'lead' }, p.desc), h('p', {}, 'Este plan estará disponible próximamente. ', h('a', { href: '#/' }, 'Volver a los planes'), '.')], 'ordinario');
    }
    const hoy = id === 'oficio' ? Calendario.localizar(hoyDn(), S.ctx) : null;
    const tHoy = hoy && hoy.id && S.dias[hoy.id] ? S.dias[hoy.id].tiempo : null;
    const nodos = [migas([['Planes', '#/'], [p.nombre]]), h('header', { class: 'portada' },
      h('span', { class: 'logo', role: 'img', 'aria-label': 'Logo de Ad Fontes' }),
      h('h1', { class: 'titulo' }, p.nombre),
      h('p', { class: 'movimiento' }, 'Movimiento Ad Fontes'),
      h('p', { class: 'lead' }, p.lead || p.desc),
      tHoy ? h('p', { class: 'tiempo-actual' }, h('span', { class: 'punto' }), `Estamos en ${tHoy.nombre} · color litúrgico: ${COLOR[tHoy.id]}`) : null)];
    const acc = h('div', { class: 'acciones' });
    const hid = hoyDe(id);
    if (hid) acc.append(h('a', { class: 'btn primario', href: id === 'iniciacion' || id === 'ninos' ? `#/dia/${hid}` : '#/hoy' }, id === 'iniciacion' || id === 'ninos' ? (id === 'ninos' ? 'Seguir con el siguiente relato' : 'Seguir con el siguiente día') : 'Leer hoy', h('small', {}, resumenDia(S.dias[hid]))));
    if (P.ultimo && S.dias[P.ultimo] && S.dias[P.ultimo].plan === id) acc.append(h('a', { class: 'btn', href: `#/dia/${P.ultimo}` }, 'Continuar donde lo dejé', h('small', {}, tituloDia(S.dias[P.ultimo]))));
    nodos.push(acc, h('h2', { class: 'sub' }, id === 'oficio' ? 'Tiempos litúrgicos' : id === 'cronologico' ? 'Meses' : id === 'ninos' ? 'Testamentos' : 'Alianzas'), listaTiempos(id));
    pintar(p.nombre, nodos, tHoy ? tHoy.id : 'ordinario');
  }

  function listaTiempos(plan) {
    return h('ol', { class: 'lista tiempos' }, S.tiempos.filter(t => t.plan === plan).map(t => {
      const c = contar(diasDe(t));
      return h('li', { class: colorDe(t) }, h('a', { href: `#/tiempo/${t.id}` },
        h('span', { class: 'nom' }, h('span', { class: 'punto ' + colorDe(t) }), t.nombre), h('span', { class: 'meta' }, `${t.semanas.length} ${t.plan === 'ninos' ? (t.semanas.length === 1 ? 'apartado' : 'apartados') : (t.semanas.length === 1 ? 'semana' : 'semanas')} · ${c.c}/${c.t} ${uni(t.plan)[0]}`), barra(c.pct)));
    }));
  }

  function vistaTiempo(id) {
    const t = S.tiempos.find(x => x.id === id);
    if (!t) return vistaNoEncontrada();
    S.plan = t.plan; P.plan = t.plan;
    pintar(t.nombre, [
      migas([...raiz(t.plan), [t.nombre]]),
      h('h1', { class: 'titulo' }, t.nombre),
      h('ol', { class: 'lista semanas' }, t.semanas.map(w => {
        const c = contar(w.dias);
        return h('li', {}, h('a', { href: `#/semana/${t.id}/${w.n}` },
          h('span', { class: 'nom' }, w.nombre), h('span', { class: 'meta' }, `${c.c}/${c.t} ${uni(t.plan)[0]}`), barra(c.pct)));
      }))
    ], t.id);
  }

  function vistaSemana(tid, n) {
    const t = S.tiempos.find(x => x.id === tid), w = t && t.semanas.find(x => x.n === +n);
    if (!w) return vistaNoEncontrada();
    S.plan = t.plan; P.plan = t.plan;
    pintar(w.nombre, [
      migas([...raiz(t.plan), [t.nombre, `#/tiempo/${t.id}`], [w.nombre]]),
      h('h1', { class: 'titulo' }, w.nombre),
      h('ol', { class: 'lista dias' }, w.dias.map(d => {
        const f = fechaDe(d.id);
        return h('li', { class: hecho(d.id) ? 'hecho' : '' }, h('a', { href: `#/dia/${d.id}` },
          h('span', { class: 'chk', 'aria-hidden': 'true' }, hecho(d.id) ? '✓' : ''),
          h('span', { class: 'nom' }, cap1(etiquetaDia(d)), f != null ? h('small', {}, ' · ' + fmtCorto.format(Calendario.aFecha(f))) : null),
          h('span', { class: 'meta' }, resumenDia(d) || 'Sin lectura (nota)')));
      }))
    ], t.id);
  }

  function migas(partes) {
    return h('nav', { class: 'migas', 'aria-label': 'Ruta' }, partes.map(([txt, href], i) =>
      [i ? h('span', { 'aria-hidden': 'true' }, ' / ') : null, href ? h('a', { href }, txt) : h('span', { 'aria-current': 'page' }, txt)]));
  }

  function vistaNoEncontrada() {
    pintar('No encontrado', [h('h1', { class: 'titulo' }, 'No encontrado'), h('p', {}, 'Esa página no existe. ', h('a', { href: '#/' }, 'Volver al inicio'), '.')]);
  }

  function vistaFecha(dnum) {
    S.plan = 'oficio'; P.plan = 'oficio';
    const r = Calendario.localizar(dnum, S.ctx);
    if (r.id && S.dias[r.id]) return vistaDia(r.id, dnum);
    const msg = r.motivo === 'adviento'
      ? 'La 4.ª semana de Adviento del plan llega hasta el miércoles, y el 24 de diciembre tiene su propia lectura; en este año ese día no tiene lectura asignada.'
      : r.motivo === 'navidad'
      ? 'Entre el 7 de enero y el comienzo del Tiempo Ordinario (el lunes posterior a la Epifanía) el plan no asigna lecturas.'
      : 'Esta fecha queda fuera de las lecturas del plan (el documento termina antes de Adviento).';
    let sig = null;
    for (let k = 1; k < 120 && !sig; k++) { const q = Calendario.localizar(dnum + k, S.ctx); if (q.id && S.dias[q.id]) sig = { id: q.id, n: dnum + k }; }
    litActual = r.motivo === 'navidad' ? 'navidad' : litActual;
    pintar('Sin lectura', [
      h('h1', { class: 'titulo' }, cap1(fmtLargo.format(Calendario.aFecha(dnum)))),
      h('p', { class: 'lead' }, 'Hoy no hay lectura asignada.'), h('p', {}, msg),
      h('div', { class: 'acciones' },
        sig ? h('a', { class: 'btn primario', href: `#/fecha/${iso(sig.n)}` }, 'Siguiente día con lectura', h('small', {}, fmtLargo.format(Calendario.aFecha(sig.n)))) : null,
        P.ultimo && S.dias[P.ultimo] ? h('a', { class: 'btn', href: `#/dia/${P.ultimo}` }, 'Último día leído', h('small', {}, tituloDia(S.dias[P.ultimo]))) : null)
    ]);
  }

  function vecino(id, paso) { const o = S.ordenes[(S.dias[id] || {}).plan] || []; const i = o.indexOf(id); return o[i + paso] || null; }

  async function vistaDia(id, fechaForzada) {
    const d = S.dias[id];
    if (!d) return vistaNoEncontrada();
    S.plan = d.plan; P.plan = d.plan;
    const f = fechaForzada != null ? fechaForzada : fechaDe(id);
    const ant = vecino(id, -1), sig = vecino(id, 1);
    const cabecera = h('header', { class: 'cab-dia' },
      migas([...raiz(d.plan), [d.tiempo.nombre, `#/tiempo/${d.tiempo.id}`], [d.semana.nombre, `#/semana/${d.tiempo.id}/${d.semana.n}`]]),
      d.plan === 'ninos' ? null : h('p', { class: 'fecha' }, f != null ? cap1(fmtLargo.format(Calendario.aFecha(f))) : cap1(etiquetaDia(d))),
      h('h1', { class: 'titulo' }, d.plan === 'ninos' ? etiquetaDia(d) : resumenDia(d) || cap1(etiquetaDia(d))),
      h('p', { class: 'sup' }, d.plan === 'oficio' ? `${d.semana.nombre}${f != null ? ' · ' + cap1(etiquetaDia(d)) : ''}` : `${d.tiempo.nombre} · ${d.semana.nombre}${d.plan === 'ninos' && d.resumen ? ' · ' + d.resumen : ''}`));
    const cuerpo = h('div', { class: 'cuerpo' });
    const marca = h('div', { class: 'pie-dia' });
    const salmo = f != null && d.plan === 'oficio' && S.libros.sal ? salmoDelDia(f) : null;
    pintar(tituloDia(d), [cabecera, cuerpo, salmo, marca, navDias(ant, sig)], d.plan === 'oficio' ? d.tiempo.id : 'ordinario');
    P.ultimo = id; guardar();

    d.grupos.forEach((g, gi) => cuerpo.append(grupoNodo(d, g, gi)));
    const redib = () => {
      const bt = h('button', { class: 'btn grande' + (hecho(id) ? ' hecho' : ''), type: 'button', 'aria-pressed': hecho(id),
        onclick: () => { marcarDia(id, !hecho(id)); vistaDia(id, fechaForzada); } },
      hecho(id) ? `✓ ${uni(d.plan)[2]} leído (deshacer)` : `Marcar el ${uni(d.plan)[1]} como leído`);
      marca.replaceChildren(contable(d) ? bt : h('p', { class: 'nota' }, d.plan === 'ninos' ? 'Este relato aún no está incluido.' : 'Este día contiene solo notas explicativas.'));
    };
    redib();
  }

  /* Salmo del día (opcional, no cuenta en el progreso): los 150 salmos se reparten a lo largo del año litúrgico
   * (de un Adviento al siguiente), cada uno durante 2 o 3 días consecutivos. */
  function salmoDelDia(f) {
    const y = Calendario.anio(f);
    const ini = f >= Calendario.adviento(y) ? Calendario.adviento(y) : Calendario.adviento(y - 1);
    const fin = f >= Calendario.adviento(y) ? Calendario.adviento(y + 1) : Calendario.adviento(y);
    const n = Math.min(150, Math.floor(((f - ini) * 150) / (fin - ini)) + 1);
    const det = h('details', { class: 'salmo' }, h('summary', {}, `Salmo del día (opcional) · Sal ${n}`));
    let cargado = false;
    det.addEventListener('toggle', () => {
      if (!det.open || cargado) return;
      cargado = true;
      textoLibro('sal').then(caps => {
        if (!caps || !caps[n]) { det.append(h('p', { class: 'aviso' }, 'Texto no disponible.')); return; }
        det.append(h('p', { class: 'versos' }, caps[n].flatMap(([num, t]) => [h('sup', { class: 'n' }, num), ' ', h('span', { class: 'v' }, t), ' '])));
      });
    });
    return det;
  }

  function navDias(ant, sig) {
    const enl = (id, txt, cls) => id ? h('a', { class: 'btn ' + cls, href: `#/dia/${id}`, rel: cls === 'prev' ? 'prev' : 'next' }, h('small', {}, txt), tituloDia(S.dias[id])) : h('span');
    return h('nav', { class: 'nav-dias', 'aria-label': 'Día anterior y siguiente' }, enl(ant, '← Anterior', 'prev'), enl(sig, 'Siguiente →', 'next'));
  }

  function grupoNodo(d, g, gi) {
    const sec = h('section', { class: 'libro' });
    if (g.libro && g.libro !== 'cuento') {
      const marcado = (P.grupos[d.id] || []).includes(gi);
      sec.append(h('div', { class: 'libro-cab' },
        h('h2', {}, g.opt ? `Oración bíblica · ${nombreLibro(g.libro)}` : g.libro === 'cuento' ? 'Relato' : nombreLibro(g.libro)),
        contable(d) ? h('label', { class: 'check' },
          h('input', { type: 'checkbox', checked: marcado, onchange: e => { marcarGrupo(d.id, gi, e.target.checked); actualizarChrome(); refrescarBoton(d.id); } }),
          h('span', {}, 'Leído')) : null));
    }
    const cont = h('div', { class: 'texto-cont' });
    sec.append(cont);
    const cargar = P.solo || !g.libro || g.libro === 'cuento' ? Promise.resolve(null) : textoLibro(g.libro);
    cargar.then(caps => {
      for (const it of g.items) cont.append(itemNodo(g, it, caps));
      if (g.libro && g.libro !== 'cuento' && !P.solo && !caps) cont.append(sinTexto(g.libro));
    });
    return sec;
  }

  function refrescarBoton(id) {
    const b = $('.pie-dia .btn');
    if (!b) return;
    b.classList.toggle('hecho', hecho(id));
    b.setAttribute('aria-pressed', hecho(id));
    const u = uni((S.dias[id] || {}).plan); b.textContent = hecho(id) ? `✓ ${u[2]} leído (deshacer)` : `Marcar el ${u[1]} como leído`;
  }

  function sinTexto(libro) {
    return h('aside', { class: 'aviso' }, 'El texto de ', h('strong', {}, nombreLibro(libro)), ' aún no está incluido en este sitio. Genera los archivos con ',
      h('code', {}, 'scripts/descargar_biblia.py'), ' o lee el pasaje en ', h('a', { href: VATICAN, target: '_blank', rel: 'noopener' }, 'Vatican.va'), '.');
  }

  function itemNodo(g, it, caps) {
    if (it.sec) return h('p', { class: 'sec' }, it.sec);
    if (it.p) return h('p', { class: 'cuento' }, it.p);
    if (it.falta) return h('aside', { class: 'falta' }, h('strong', {}, 'Falta agregar: '), it.falta);
    if (it.nota) return h('p', { class: it.nota === 'Comentario' ? 'comentario' : 'nota' }, it.nota);
    const cab = h('header', { class: 'pericopa-cab' }, h('span', { class: 'ref' }, fmtRef(g.libro, it.r)), it.t && it.t !== 'Título' ? h('h3', {}, it.t) : null);
    const art = h('article', { class: 'pericopa' }, cab);
    if (P.solo || !caps) return art;
    for (const rg of it.r.split(';').flatMap(x => Refs.equivalencias(g.libro, x))) {
      const { versos, completo, suplemento } = Refs.versos(caps, rg);
      if (!versos.length) { art.append(h('p', { class: 'aviso' }, suplemento ? `${rg}: suplemento griego; léelo en Vatican.va («Suplementos griegos»).` : `No encontré ${rg} en el texto descargado.`)); continue; }
      const p = h('p', { class: 'versos' });
      versos.forEach((v, i) => {
        if (i && v.c !== versos[i - 1].c && v.c < 100 && versos[i - 1].c < 100) p.append(h('span', { class: 'cap-n' }, `${v.c}`));
        p.append(h('sup', { class: 'n' + (v.parcial ? ' parcial' : ''), title: v.parcial ? 'Versículo compartido con otra lectura del plan' : null }, v.n), ' ', h('span', { class: 'v' }, v.t), ' ');
      });
      art.append(p);
      if (!completo) art.append(h('p', { class: 'aviso' }, 'Faltan capítulos de este pasaje en el texto descargado.'));
    }
    return art;
  }

  /* ---------- rutas ---------- */
  function ruta() {
    const p = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
    cerrarMenu();
    switch (p[0]) {
      case undefined: return vistaInicio();
      case 'plan': return vistaPlan(p[1]);
      case 'hoy': {
        const plan = P.plan || 'oficio';
        if (plan === 'oficio') { const r = Calendario.localizar(hoyDn(), S.ctx); return r.id && S.dias[r.id] ? vistaDia(r.id, hoyDn()) : vistaFecha(hoyDn()); }
        const id = hoyDe(plan);
        return id ? vistaDia(id, plan === 'cronologico' ? hoyDn() : null) : vistaPlan(plan);
      }
      case 'dia': return vistaDia(p[1]);
      case 'semana': return vistaSemana(p[1], p[2]);
      case 'tiempo': return vistaTiempo(p[1]);
      case 'fecha': {
        if (!/^\d{4}-\d{2}-\d{2}$/.test(p[1] || '')) return vistaNoEncontrada();
        const [y, m, d] = p[1].split('-').map(Number);
        if ((P.plan || 'oficio') === 'cronologico') {
          const id = `cro-${String(m).padStart(2, '0')}${String(m === 2 && d === 29 ? 28 : d).padStart(2, '0')}`;
          return S.dias[id] ? vistaDia(id, Calendario.dn(y, m, d)) : vistaNoEncontrada();
        }
        return vistaFecha(Calendario.dn(y, m, d));
      }
      default: return vistaNoEncontrada();
    }
  }

  /* ---------- menú y ajustes ---------- */
  const menu = $('#menu');
  function abrirMenu() { menu.hidden = false; document.body.classList.add('menu-abierto'); $('#btn-menu').setAttribute('aria-expanded', 'true'); $('#cerrar-menu').focus(); }
  function cerrarMenu() { if (menu.hidden) return; menu.hidden = true; document.body.classList.remove('menu-abierto'); $('#btn-menu').setAttribute('aria-expanded', 'false'); }

  function enlazarControles() {
    $('#btn-menu').addEventListener('click', () => (menu.hidden ? abrirMenu() : cerrarMenu()));
    $('#cerrar-menu').addEventListener('click', () => { cerrarMenu(); $('#btn-menu').focus(); });
    $('#velo').addEventListener('click', cerrarMenu);
    $('#btn-tema').addEventListener('click', () => { P.tema = temaEfectivo() === 'dark' ? 'light' : 'dark'; guardar(); actualizarChrome(); });
    $('#fs-menos').addEventListener('click', () => { P.fs = Math.max(0, P.fs - 1); guardar(); actualizarChrome(); });
    $('#fs-mas').addEventListener('click', () => { P.fs = Math.min(FUENTES.length - 1, P.fs + 1); guardar(); actualizarChrome(); });
    $('#chk-solo').addEventListener('change', e => { P.solo = e.target.checked; guardar(); ruta(); });
    $('#ir-fecha').addEventListener('submit', e => { e.preventDefault(); const v = $('#campo-fecha').value; if (v) location.hash = `#/fecha/${v}`; });
    $('#btn-exportar').addEventListener('click', () => {
      const blob = new Blob([JSON.stringify(P, null, 1)], { type: 'application/json' });
      const a = h('a', { href: URL.createObjectURL(blob), download: `biblia-progreso-${iso(hoyDn())}.json` });
      document.body.append(a); a.click(); a.remove();
    });
    $('#archivo-importar').addEventListener('change', async e => {
      const f = e.target.files[0]; if (!f) return;
      try {
        const o = JSON.parse(await f.text());
        if (!o || typeof o.hechos !== 'object') throw new Error('formato');
        P = Object.assign(P, o); guardar(); ruta();
        $('#estado-import').textContent = 'Progreso importado.';
      } catch (err) { $('#estado-import').textContent = 'Archivo no válido.'; }
      e.target.value = '';
    });
    /* ---- app instalable y lectura sin conexión ---- */
    let instalador = null;
    window.addEventListener('beforeinstallprompt', ev => { ev.preventDefault(); instalador = ev; $('#btn-instalar').hidden = false; });
    $('#btn-instalar').addEventListener('click', async () => { if (!instalador) return; instalador.prompt(); await instalador.userChoice; instalador = null; $('#btn-instalar').hidden = true; });
    window.addEventListener('appinstalled', () => { $('#btn-instalar').hidden = true; });
    if ('serviceWorker' in navigator && location.protocol !== 'file:') {
      navigator.serviceWorker.register('sw.js').catch(() => {});
      navigator.serviceWorker.addEventListener('message', ev => {
        const m = ev.data || {}, e = $('#estado-offline');
        if (m.tipo === 'progreso') e.textContent = `Guardando… ${m.hechos}/${m.total} libros`;
        if (m.tipo === 'listo') { e.textContent = 'Listo: ya puedes leer sin conexión.'; $('#btn-offline').disabled = false; }
      });
      $('#btn-offline').addEventListener('click', async () => {
        const reg = await navigator.serviceWorker.ready;
        $('#btn-offline').disabled = true; $('#estado-offline').textContent = 'Guardando…';
        reg.active.postMessage({ tipo: 'cachear-todo' });
      });
    } else $('#btn-offline').hidden = true;
    $('#btn-borrar').addEventListener('click', () => {
      if (confirm('¿Borrar todo el progreso guardado en este navegador?')) { P.hechos = {}; P.grupos = {}; P.ultimo = null; guardar(); ruta(); }
    });
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') { cerrarMenu(); return; }
      if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) || e.altKey || e.ctrlKey || e.metaKey) return;
      const m = /^#\/dia\/([^/]+)/.exec(location.hash);
      if (!m) return;
      const t = e.key === 'ArrowLeft' ? vecino(m[1], -1) : e.key === 'ArrowRight' ? vecino(m[1], 1) : null;
      if (t) location.hash = `#/dia/${t}`;
    });
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', actualizarChrome);
    window.addEventListener('hashchange', ruta);
  }

  /* ---------- arranque ---------- */
  cargarProgreso();
  enlazarControles();
  document.documentElement.dataset.tema = P.tema;
  iniciar().then(ruta).catch(err => {
    main.replaceChildren(h('h1', { class: 'titulo' }, 'No se pudo cargar el plan'),
      h('p', {}, 'Los datos se cargan con fetch(), así que abre el sitio desde un servidor (GitHub Pages o ', h('code', {}, 'python3 -m http.server'), '), no con doble clic.'),
      h('pre', {}, String(err)));
  });
})();
