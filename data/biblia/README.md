# Texto bíblico (`data/biblia/`)

Aquí va un archivo por libro: `is.json`, `gn.json`, … Se generan con:

    python3 scripts/descargar_biblia.py --sondeo        # prueba: interpreta el índice y una página
    python3 scripts/descargar_biblia.py                 # descarga los 55 libros que usa el plan
    python3 scripts/verificar_plan.py                   # comprueba que cada referencia del plan existe

Formato: `{"id":"is","nombre":"Isaías","fuente":"…","caps":{"1":[["1","texto…"],["2","texto…"]]}}`.
La app los carga bajo demanda (solo el libro del día). Sin ellos, la app muestra títulos y referencias.

Nota: el texto es © Libreria Editrice Vaticana. Revisa las condiciones de uso antes de publicarlo.

Tras descargar, `python3 scripts/corregir_texto.py` aplica tres correcciones puntuales (una referencia cruzada colada
en 2 Re 24 y dos versículos pegados en Hch 28:1 y Esd 1:10). Es idempotente.
Los textos de Vatican.va traen algunos versículos en orden distinto al numérico (p. ej. Is 33:23 antes del 22): es el original.

**Ester:** los suplementos griegos (en Vatican.va, «Ester, suplementos griegos») están dentro de `est.json` como capítulos
101, 103, 104, 105, 108 y 110. `app.js` (`Refs.SUPLEMENTOS`) y `scripts/verificar_plan.py` traducen las referencias del plan
con letras (1:1a-1l, 4:17b-17m…) a esos capítulos. La correspondencia se hizo por el contenido de cada pasaje.

## Libros añadidos (diciembre 2026)
Salmos, Ezequiel, Daniel, Oseas, Joel, Amós, Abdías, Jonás, Miqueas, Nahúm, Habacuc, Sofonías, Ageo, Judit, 2 Macabeos,
Mateo, Juan y Colosenses, de Vatican.va («El libro del Pueblo de Dios»). En `dn.json`, los suplementos griegos van como
capítulos 103 (Dn 3,24-90), 113 (Susana) y 114 (Bel y el dragón); el plan los cita como `3:24s-90s`, `13:1-64` y `14:1-42`.
