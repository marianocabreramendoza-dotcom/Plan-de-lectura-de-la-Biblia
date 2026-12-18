#!/usr/bin/env python3
"""
verificar_plan.py — Comprueba que cada referencia del plan (data/plan/*.json) existe en el texto
descargado (data/biblia/<libro>.json) y muestra un resumen de cobertura.

    python3 scripts/verificar_plan.py [carpeta_data]

Útil para detectar (a) libros aún sin descargar, (b) referencias del PDF que no existen en la
numeración de Vatican.va (erratas del PDF o diferencias de versificación).
"""
import glob, json, os, re, sys

data = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')


def base(v):
    return int(re.match(r'\d+', v).group())


def partir(rango):
    a, _, b = rango.partition('-')
    ca, va = a.split(':')
    if not b:
        return int(ca), va, int(ca), va
    if ':' in b:
        cb, vb = b.split(':')
        return int(ca), va, int(cb), vb
    return int(ca), va, int(ca), b


libros = {}
faltan, errores, total = set(), [], 0
for f in sorted(glob.glob(os.path.join(data, 'plan', '*.json'))):
    t = json.load(open(f, encoding='utf-8'))
    for w in t['semanas']:
        for d in w['dias']:
            lib = None
            for it in d['items']:
                lib = it.get('libro', lib)
                if 'r' not in it:
                    continue
                if lib not in libros:
                    ruta = os.path.join(data, 'biblia', f'{lib}.json')
                    libros[lib] = json.load(open(ruta, encoding='utf-8'))['caps'] if os.path.exists(ruta) else None
                caps = libros[lib]
                if caps is None:
                    faltan.add(lib)
                    continue
                for rg in it['r'].split(';'):
                    total += 1
                    c1, v1, c2, v2 = partir(rg)
                    if re.search(r'[d-z]$', v1) or re.search(r'[d-z]$', v2):
                        continue          # suplementos griegos de Ester (ver app.js)
                    for c, v in ((c1, v1), (c2, v2)):
                        if str(c) not in caps:
                            errores.append(f'{d["id"]} {lib} {rg}: no existe el capítulo {c}')
                        elif v != '*' and not any(x[0] == v or base(x[0]) == base(v) for x in caps[str(c)]):
                            errores.append(f'{d["id"]} {lib} {rg}: no existe el versículo {c}:{v} (el capítulo tiene {len(caps[str(c)])})')
print(f'Referencias comprobadas: {total}')
if faltan:
    print('Libros sin descargar:', ', '.join(sorted(faltan)))
print(f'Referencias con problemas: {len(errores)}')
for e in errores[:200]:
    print('  -', e)
