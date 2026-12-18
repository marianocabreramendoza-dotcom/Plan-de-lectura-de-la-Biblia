# Texto bíblico (`data/biblia/`)

Aquí va un archivo por libro: `is.json`, `gn.json`, … Se generan con:

    python3 scripts/descargar_biblia.py --sondeo        # prueba: interpreta el índice y una página
    python3 scripts/descargar_biblia.py                 # descarga los 55 libros que usa el plan
    python3 scripts/verificar_plan.py                   # comprueba que cada referencia del plan existe

Formato: `{"id":"is","nombre":"Isaías","fuente":"…","caps":{"1":[["1","texto…"],["2","texto…"]]}}`.
La app los carga bajo demanda (solo el libro del día). Sin ellos, la app muestra títulos y referencias.

Nota: el texto es © Libreria Editrice Vaticana. Revisa las condiciones de uso antes de publicarlo.
