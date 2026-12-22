// Ejecutar: node tests/calendario.test.js
const assert = require('assert');
const fs = require('fs'), path = require('path');
const { Calendario: C, Refs } = require('../app.js');

// plan real
const dir = path.join(__dirname, '..', 'data', 'plan');
const dias = {}, orden = [], ord = [];
for (const f of fs.readdirSync(dir).sort()) {
  const t = JSON.parse(fs.readFileSync(path.join(dir, f)));
  for (const w of t.semanas) for (const d of w.dias) { dias[d.id] = d; orden.push(d.id); if (t.id === 'ordinario') ord.push(d.id); }
}
const ctx = { ord };
const loc = (y, m, d) => C.localizar(C.dn(y, m, d), ctx);
const dow = (y, m, d) => C.dow(C.dn(y, m, d));

// Pascua / Adviento conocidos
const f = n => C.aFecha(n).toISOString().slice(0, 10);
assert.strictEqual(f(C.pascua(2026)), '2026-04-05');
assert.strictEqual(f(C.pascua(2027)), '2027-03-28');
assert.strictEqual(f(C.pascua(2024)), '2024-03-31');
assert.strictEqual(f(C.adviento(2026)), '2026-11-29');
assert.strictEqual(f(C.adviento(2022)), '2022-11-27');   // Navidad en domingo
assert.strictEqual(f(C.adviento(2023)), '2023-12-03');   // Navidad en lunes
assert.strictEqual(f(C.inicioOrdinario(2027)), '2027-01-11');

// caso de referencia
assert.strictEqual(loc(2026, 12, 18).id, 'adv-3-vie');
assert.strictEqual(loc(2026, 11, 29).id, 'adv-1-dom');
assert.strictEqual(loc(2026, 12, 24).id, 'adv-24dic');
assert.strictEqual(loc(2026, 12, 25).id, 'nav-25dic');
assert.strictEqual(loc(2026, 12, 26).id, 'nav-ester-1');
assert.strictEqual(loc(2026, 12, 29).id, 'nav-ester-4');
assert.strictEqual(loc(2026, 12, 30).id, 'nav-epi-1');
assert.strictEqual(loc(2027, 1, 1).id, 'nav-epi-3');
assert.strictEqual(loc(2027, 1, 6).id, 'nav-epi-8');   // Epifanía
assert.strictEqual(loc(2027, 1, 7).id, null);
assert.strictEqual(loc(2027, 1, 11).id, 'ord-1-lun');
assert.strictEqual(loc(2027, 1, 16).id, 'ord-1-sab');
assert.strictEqual(loc(2027, 1, 17).id, 'ord-2-dom');
// Septuagésima 2027 = Pascua(28 mar) − 63 = 24 ene
assert.strictEqual(loc(2027, 1, 24).id, 'sep-1-dom');
assert.strictEqual(loc(2027, 2, 7).id, 'sep-3-dom');
assert.strictEqual(loc(2027, 2, 14).id, 'cua-1-dom');
assert.strictEqual(loc(2027, 3, 27).id, 'cua-6-sab');   // Sábado Santo
assert.strictEqual(loc(2027, 3, 28).id, 'pas-1-dom');
assert.strictEqual(loc(2027, 5, 15).id, 'pas-7-sab');
assert.strictEqual(loc(2027, 5, 16).id, 'pen-1-dom');   // Pentecostés
assert.strictEqual(loc(2027, 5, 29).id, 'pen-2-sab');
// reanudación del Tiempo Ordinario: primer domingo tras Trinidad continúa tras el último día antes de Septuagésima
const nAntes = C.dn(2027, 1, 24) - C.inicioOrdinario(2027);
assert.strictEqual(loc(2027, 5, 30).id, ord[nAntes]);
assert.strictEqual(dow(2027, 5, 30), 0);
assert.ok(ord[nAntes].endsWith('-dom'));

// Barrido de años: ids válidos, sin duplicados dentro del año litúrgico, continuidad semanal
for (let y = 2024; y <= 2060; y++) {
  const ini = C.adviento(y), fin = C.adviento(y + 1);
  const vistos = new Set(); let nulos = 0;
  for (let n = ini; n < fin; n++) {
    const r = C.localizar(n, ctx);
    if (r.id === null) { nulos++; continue; }
    assert.ok(dias[r.id], `id inexistente ${r.id} (${f(n)})`);
    assert.ok(!vistos.has(r.id), `duplicado ${r.id} (${f(n)})`);
    vistos.add(r.id);
    const sufijo = r.id.split('-').pop();
    if (/^(dom|lun|mar|mie|jue|vie|sab)$/.test(sufijo) && !/^nav-/.test(r.id)) {
      assert.strictEqual(C.DIAS[C.dow(n)], sufijo, `día de la semana no coincide: ${r.id} ${f(n)}`);
    }
  }
  assert.ok(vistos.size > 250, `año ${y}: pocos días con lectura (${vistos.size})`);
}

// Referencias
const caps = { 1: [['1', 'a'], ['2', 'b'], ['3', 'c']], 2: [['1', 'd'], ['2', 'e']] };
assert.deepStrictEqual(Refs.versos(caps, '1:2-3').versos.map(v => v.t), ['b', 'c']);
assert.deepStrictEqual(Refs.versos(caps, '1:3-2:1').versos.map(v => v.t), ['c', 'd']);
assert.deepStrictEqual(Refs.versos(caps, '1:2-2:*').versos.map(v => v.t), ['b', 'c', 'd', 'e']);
assert.deepStrictEqual(Refs.versos(caps, '1:2').versos.map(v => v.t), ['b']);
const p = Refs.versos(caps, '1:2b-3a').versos; assert.ok(p[0].parcial && p[1].parcial);
assert.strictEqual(Refs.versos(caps, '3:1-4').completo, false);
assert.strictEqual(Refs.inicio('1:1-3;5:2-9'), '1:1'); assert.strictEqual(Refs.fin('1:1-3;5:2-9'), '5:9');

// todas las referencias del plan se pueden interpretar
let n = 0;
for (const d of Object.values(dias)) for (const it of d.items) if (it.r) for (const rg of it.r.split(';')) { assert.ok(Refs.parse(rg), `ref no válida: ${d.id} ${rg}`); n++; }

// planes 3 (iniciación) y 4 (cronológico): todas las referencias son válidas, existen en el texto y los ids son únicos
const ids = new Set(Object.keys(dias)); const sinTexto = [];
for (const [archivo, cuantos] of [['plan-iniciacion.json', 360], ['plan-cronologico.json', 365]]) {
  const plan = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', archivo)));
  let nd = 0, lib = null;
  for (const t of plan.tiempos) for (const w of t.semanas) for (const d of w.dias) {
    assert.ok(!ids.has(d.id), `id repetido: ${d.id}`); ids.add(d.id); nd++; lib = null;
    for (const it of d.items) {
      if (it.libro) { lib = it.libro; continue; }
      if (!it.r) continue;
      const caps = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'biblia', lib + '.json'))).caps;
      for (const rg of it.r.split(';')) {
        assert.ok(Refs.parse(rg), `ref no válida: ${d.id} ${lib} ${rg}`);
        for (const e of Refs.equivalencias(lib, rg)) if (!Refs.versos(caps, e).versos.length) sinTexto.push(`${d.id} ${lib} ${e}`);
        n++;
      }
    }
  }
  assert.strictEqual(nd, cuantos, `${archivo}: días`);
}
assert.deepStrictEqual(sinTexto, [], 'pasajes sin texto en los planes 3 y 4');
{ const nn = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'plan-ninos.json')));
  for (const t of nn.tiempos) for (const w of t.semanas) for (const d of w.dias) { assert.ok(!ids.has(d.id), `id repetido: ${d.id}`); ids.add(d.id); } }
assert.ok(ids.has('cro-0101') && ids.has('cro-1231') && ids.has('ini-001') && ids.has('ini-356'));
console.log(`OK — calendario (2024–2060) y ${n} referencias del plan.`);
