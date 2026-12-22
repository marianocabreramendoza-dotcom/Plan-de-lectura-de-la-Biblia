# Los cinco planes de lectura

La portada (`#/`) muestra cinco tarjetas. Cada plan guarda su propio progreso (los ids de día son únicos: `ini-NNN`, `cro-MMDD` y los del plan litúrgico).

| # | Plan | Estado | Fuente | Datos |
|---|------|--------|--------|-------|
| 1 | La Biblia para niños | En construcción (70 relatos, con partes marcadas «Falta agregar») | DOCX «Antiguo y Nuevo Testamento» | `data/plan-ninos.json` |
| 2 | La gran aventura | Próximamente | — | — |
| 3 | Lectura de iniciación | Listo (351 días de lectura + 9 de reserva) | PDF «Plan inicial de lectura de la Biblia en un año» | `data/plan-iniciacion.json` |
| 4 | Lectura cronológica | Listo (365 días, uno por fecha) | PDF «Plan anual de lectura cronológica de la Biblia» | `data/plan-cronologico.json` |
| 5 | Desde el corazón de la Iglesia (Oficio de lecturas) | Listo | «Plan de Lectura Integral…» (7 PDF) | `data/plan/*.json` |

`data/planes.json` lista los planes; un plan sin `archivo` se muestra como «Próximamente».

## Cómo se generaron (reproducible)

```
python3 scripts/parse_iniciacion.py  <Plan_de_iniciacion.pdf> --json     # → data/plan-iniciacion.json
python3 scripts/parse_cronologico.py <Plan_de_lectura_cronologica.pdf>   # → data/plan-cronologico.json
python3 scripts/palabras_planes.py                                        # carga de lectura (palabras/minutos)
node tests/calendario.test.js                                             # todas las referencias existen en el texto
```

## Plan 1 · La Biblia para niños
`python3 scripts/parse_ninos.py <Antiguo_y_Nuevo_Testamento.docx>` → `data/plan-ninos.json`. Un tiempo por Testamento, una semana por apartado del libro y un «día» por relato (28 del AT + «Continuación de la historia» y 42 del NT). El texto es el del documento, sin cambios (salvo quitar tres párrafos repetidos en el relato 4).
Lo que falta se muestra en un recuadro **«Falta agregar»**: final del relato 4 (diluvio: lluvia, paloma, arco iris), final del 34, relatos 35 y 36 (del 36 solo hay el final), final del 42 y todo lo que sigue (queda un fragmento de Hch 2, «Pedro habla en Pentecostés»). Al pasar el documento completo, basta volver a correr el script. Errata corregida: «Lc 21» → Lc 2 (relato NT 5).

## Plan 3 · Iniciación
* Un tiempo por **alianza** (matrimonio, familia, tribu, nación, reino nacional, reino mundial/Iglesia) + «Días de reserva»; semanas de 7 días.
* Cada día: pasaje + **oración bíblica** (salmo u otro texto), que es opcional y no cuenta para marcar el día como leído.
* Salmos: se usa la **numeración hebrea** (la que va entre paréntesis en el PDF; ej. «103 (104)» → Sal 104). Casos especiales: «113 A (114)» → 114, «113 B (115)» → 115, «114-115 (116)» → 116, «146 (147 A)» → 147,1-11, «147 (147 B)» → 147,12-20, «51 (50)» (invertido en el PDF) → 51.
* Los hitos históricos y las secciones del PDF aparecen como notas al comienzo del día correspondiente.
* Los días 145-149 están en blanco en el PDF original y se omiten; 357-365 son días de reserva.
* Pasajes ambiguos resueltos a mano (ver `OVERRIDE` en `parse_iniciacion.py`): día 116 (1 Sm 19,1-10 y 20), 196 (2 Re 21,1–22,2), 294 (Mt 26,3-5 y 14-16), 352 (Hb 4,12-16; 11; 12,1-4), y 203-206 (Jeremías, que el PDF numera después de Daniel).

## Plan 4 · Cronológico
* Un tiempo por mes; el número de día del PDF manda sobre la fecha impresa (día 1 = 1 de enero … día 365 = 31 de diciembre). El 29 de febrero se muestra el día del 28.
* Erratas del PDF corregidas en `FIX` de `parse_cronologico.py` (p. ej. «Job 32-24» → 32-34, «Apocalipsis 6:1-10-11» → 6:1–10:11, «2 Crónicas 16:1-21» → 26:1-23).
* Numeración protestante → Vatican.va: Joel 1–3 / 4, Malaquías 1–3, Nehemías 7,73–11.

## Carga de lectura (palabras por día, sin la oración bíblica)
| Plan | Media | Mediana | Máx. | Min/día (150 ppm) |
|------|------:|--------:|-----:|------------------:|
| 3 Iniciación | 753 | 454 | 15 375 (Job 2,11–42,16) | ≈ 5 |
| 4 Cronológico | 1 942 | 1 957 | 3 506 | ≈ 13 |
| 5 Oficio de lecturas | ≈ 2 000 | 1 994 | 4 277 | ≈ 13–14 |
