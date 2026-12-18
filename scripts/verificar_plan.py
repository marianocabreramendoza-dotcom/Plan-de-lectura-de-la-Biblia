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


SUP = {'1:1a-1l': '101:1-11', '1:1m-1r': '101:12-17', '1:1s-9': '1:1-9', '3:13b-15': '103:1-7;3:14-15', '4:17b-17m': '104:1-11',
       '4:17n-17gg': '104:12-30', '8:12b-12x': '108:1-21', '10:3b-3l': '110:1-10', '10:3m': '110:11'}   # igual que app.js
SUP_DN = {'3:24s-90s': '103:24-90', '13:1-64': '113:1-64', '14:1-42': '114:1-42'}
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
                for rg in [y for x in it['r'].split(';') for y in (SUP.get(x, x) if lib == 'est' else SUP_DN.get(x, x) if lib == 'dn' else x).split(';')]:
                    total += 1
                    c1, v1, c2, v2 = partir(rg)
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
