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
`scripts/ampliar_plan.py` (parte del plan original de los PDF) completa el plan para leer toda la Biblia, repartiendo por **palabras** (`scripts/palabras.py` mide la carga diaria):
- **Cola del Ordinario:** los 31 días finales (jueves de la semana 24 → sábado de la 28; el Ordinario dispone de ≥195 días en cualquier año) llevan Sab 10-19, 2 Macabeos, Profetas Menores, Ezequiel y Daniel (≈2 900 palabras/día, máx. 3 044; un capítulo largo puede partirse en dos días). Son los libros que la Liturgia de las Horas reparte entre las semanas XXII-XXXIV (Año I y II); sus referencias están en `docs/oficio-lectura-semanas-22-34.md`.
- **Judit:** 6 días livianos de las semanas 14-23 del Ordinario.
- **Colosenses:** viernes de la semana 4, antes de Tito.
- **Mateo** (13 días livianos de Adviento 1-3, Septuagésima y Cuaresma, y uno de Semana Santa) y **Juan** (12 días livianos de Pascua 2-7 y Pentecostés), ≈2 400 palabras añadidas por día. Solo se usan días que existen en todos los años.
- **Salmo del día** (opcional, no cuenta en el progreso): los 150 salmos repartidos a lo largo del año litúrgico, 2-3 días cada uno.
- Carga del plan completo: media ≈2 100 palabras/día (≈10 min a 200 pal/min, ≈14 a 150), máx. 4 277 (días originales de los PDF).
- Pendientes: Marcos y Lucas (casi ausentes del plan) y los pasajes 1 Pe 2,18-20 y Hch 6-7.
