# Biblia en un año — guía de lectura según el año litúrgico

Sitio estático (HTML + CSS + JS, sin dependencias ni backend) listo para GitHub Pages.
Basado en el «Plan de Lectura Integral de la Biblia en un Año» (Comunidades Sacerdotales de San Juan).

## Estructura
    index.html  styles.css  app.js
    data/indice.json  data/libros.json  data/correcciones.json
    data/plan/01-adviento.json … 07-ordinario.json     (plan de lectura, ~200 KB en total)
    data/biblia/<libro>.json                            (texto; se genera con el script)
    scripts/parse_plan.py          PDF → data/plan  (ya ejecutado)
    scripts/descargar_biblia.py    Vatican.va → data/biblia
    scripts/verificar_plan.py      cobertura de referencias
    tests/calendario.test.js       node tests/calendario.test.js
    docs/                          análisis, arquitectura y esquema JSON

## Puesta en marcha
1. `python3 scripts/descargar_biblia.py` (desde un equipo con acceso a vatican.va) y `python3 scripts/verificar_plan.py`.
2. Prueba local: `python3 -m http.server` y abre http://localhost:8000 (hace falta servidor por `fetch`).
3. Súbelo a GitHub → Settings → Pages → rama `main`, carpeta `/ (root)`.

## Uso
Rutas: `#/hoy`, `#/dia/<id>`, `#/semana/<tiempo>/<n>`, `#/tiempo/<id>`, `#/fecha/AAAA-MM-DD`. Teclas ←/→ cambian de día.
El progreso (día y libro leído) y los ajustes se guardan en `localStorage`; se pueden exportar e importar desde el menú.

## Derechos
El plan es obra de sus autores y el texto bíblico es © Libreria Editrice Vaticana. Si el repositorio es público,
conviene no incluir `data/biblia/` sin permiso (la app funciona igual, mostrando títulos y referencias).
