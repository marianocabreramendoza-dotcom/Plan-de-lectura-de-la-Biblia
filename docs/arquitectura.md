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
