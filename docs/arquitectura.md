# Arquitectura

**Datos en tres niveles, todo estático**
1. `data/plan/*.json` (7 archivos, ~200 KB): cargados al inicio; permiten menús, progreso y calendario sin esperar.
2. `data/biblia/<libro>.json` (55 libros usados): cargados solo cuando el día los necesita y cacheados por el navegador.
   Un libro por archivo (no uno por tiempo) porque un mismo libro se lee en tiempos distintos y así se descarga una sola vez.
3. `localStorage` (`bpa:v1`): `hechos`, `grupos` (libros leídos por día), `ultimo`, `tema`, `fs`, `solo`.

**Calendario** (`app.js`, funciones puras con pruebas): Pascua (Meeus), Adviento, Septuagésima = Pascua−63, Pentecostés = Pascua+49,
Tiempo Ordinario tras la Epifanía y reanudación tras Trinidad. Fecha → id de día (`adv-3-vie`).

**Esquema de un día** (`data/plan/01-adviento.json`)

    {"id":"adv-1-dom","dia":"DOM","items":[
      {"nota":"Explicación de la selección de lecturas…"},
      {"libro":"is"},
      {"sec":"Primera Parte del Libro I – ORÁCULOS SOBRE JUDÁ Y JERUSALÉN"},
      {"r":"1:1","t":"Título"},
      {"r":"1:2-3","t":"La infidelidad de Israel"}]}

Referencias: `c:v`, `c:v-v`, `c:v-c:v`, `c:v-c:*`, varias separadas por `;`, sufijos de letra (`8:18b-23`).

**Texto**: `{"caps":{"56":[["1","…"],["2","…"]]}}`; la app recorta cada perícopa según su referencia.
Versículos partidos entre dos lecturas se muestran completos con una marca punteada en el número.

## Ampliación del plan (dic. 2026)
`scripts/ampliar_plan.py` parte del plan original de los PDF y lo completa siguiendo el esquema del documento «Plan litúrgico tradicional de lectura anual de la Biblia» (ver `docs/correspondencia-plan-original.md`). El reparto es por **palabras** (`scripts/palabras.py` mide la carga diaria).
- **Cola del Ordinario:** los 31 días finales (jueves de la semana 24 → sábado de la 28; el Ordinario dispone de ≥195 días en cualquier año) llevan Sab 10-19, 2 Macabeos, Profetas Menores, Ezequiel y Daniel (≤ 3 044 palabras/día; un capítulo largo puede partirse en dos días). Las referencias de la Liturgia de las Horas para esas semanas están en `docs/oficio-lectura-semanas-22-34.md`.
- **Navidad y Epifanía:** 8 días nuevos (`nav-epi-1..8`, del 30 de dic. al 6 de ene., siempre disponibles): Lc 2,21-52, Mt 1, Hch 6-7 (san Esteban), Judit y, el 6 de enero, Mt 2 (los Magos).
- **Pasión y Resurrección:** solo los relatos evangélicos que prevé el original (Mt 26-27, Mc 14-15, Lc 22-23, Jn 18-19 en Cuaresma 5-6; Mt 28, Mc 16, Lc 24, Jn 20-21 en Pascua 1), en los días más livianos. No se leen los Evangelios completos (el original los excluye).
- **Colosenses:** viernes de la semana 4, antes de Tito. **Rut:** se conserva en la 4.ª semana de Adviento (lunes y martes), aunque también se lee en el Ordinario, porque así corresponde.
- **Salmo del día** (opcional, no cuenta en el progreso): los 150 salmos repartidos a lo largo del año litúrgico, 2-3 días cada uno.
- Carga del plan completo: media ≈2 000 palabras/día (≈10 min a 200 pal/min, ≈13 a 150); máx. 4 277 (días originales de los PDF).

## Varios planes
`data/planes.json` define los planes. `app.js` carga el plan litúrgico (`data/plan/*.json`, descrito arriba) y los planes `data/plan-*.json` (misma estructura tiempos → semanas → días → items). Cada tiempo recibe `t.plan`, cada día `d.plan`; `S.ordenes[plan]` da el orden de lectura de cada plan (flechas, progreso global y menú son por plan). Rutas nuevas: `#/plan/<id>`; `#/hoy` y `#/fecha/…` usan el último plan visitado (`P.plan`). Un grupo `{libro, opt:true}` es opcional: no cuenta para marcar el día. Ver `docs/planes.md`.

## App instalable (PWA)
`manifest.webmanifest` + `sw.js` + iconos en `assets/` (192, 512, maskable, apple-touch). El service worker precachea la app y los planes; los textos bíblicos se guardan al leerlos o con el botón «Guardar todo para leer sin conexión» del menú. Los archivos de la app van «red primero» (las novedades llegan solas); los datos «copia primero». Al cambiar la estructura de archivos de la app, subir `VERSION` en `sw.js`. Android/Chrome: menú ⋮ → «Instalar app» (o el botón del menú de la página). iPhone/iPad: Safari → Compartir → «Añadir a pantalla de inicio».
