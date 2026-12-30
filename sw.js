/* Service worker: permite instalar la página como app y leer sin conexión.
   Subir VERSION cuando cambien los archivos de la app (los datos se refrescan solos). */
const VERSION = 'v1';
const CACHE = 'bpa-' + VERSION;
const BASE = ['./', 'index.html', 'styles.css', 'app.js', 'manifest.webmanifest', 'assets/favicon.png', 'assets/logo.png', 'assets/logo-color.png',
  'assets/icon-192.png', 'data/indice.json', 'data/libros.json', 'data/planes.json'];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    await c.addAll(BASE.map(u => new Request(u, { cache: 'reload' })));
    try {                                   // los planes también quedan disponibles sin conexión
      const idx = await (await fetch('data/indice.json')).json();
      const pl = await (await fetch('data/planes.json')).json();
      const arch = [...idx.tiempos.map(t => 'data/plan/' + t.archivo.replace(/^.*\//, '')), ...pl.planes.filter(p => p.archivo && p.id !== 'oficio').map(p => 'data/' + p.archivo)];
      await Promise.all(arch.map(u => c.add(new Request(u, { cache: 'reload' })).catch(() => {})));
    } catch (_) {}
    self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith('bpa-') && k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

/* Archivos de la app: red primero (para recibir las novedades) y, sin conexión, la copia guardada.
   Textos de la Biblia y planes: copia guardada primero y se actualiza en segundo plano. */
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  const datos = u.pathname.includes('/data/');
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const hit = await c.match(r, { ignoreSearch: !datos });
    const red = fetch(r).then(resp => { if (resp.ok) c.put(r, resp.clone()); return resp; });
    if (datos && hit) { red.catch(() => {}); return hit; }
    try { return await red; } catch (_) { return hit || (r.mode === 'navigate' ? c.match('index.html') : Response.error()); }
  })());
});

/* Botón «Guardar todo para leer sin conexión» */
self.addEventListener('message', async e => {
  if (!e.data || e.data.tipo !== 'cachear-todo') return;
  const c = await caches.open(CACHE);
  const libros = (await (await fetch('data/libros.json')).json()).libros.map(l => 'data/biblia/' + l.id + '.json');
  let hechos = 0;
  for (let i = 0; i < libros.length; i += 6) {
    await Promise.all(libros.slice(i, i + 6).map(async u => { try { if (!(await c.match(u))) await c.add(u); } catch (_) {} hechos++; }));
    e.source && e.source.postMessage({ tipo: 'progreso', hechos: Math.min(hechos, libros.length), total: libros.length });
  }
  e.source && e.source.postMessage({ tipo: 'listo' });
});
