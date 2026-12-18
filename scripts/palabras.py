#!/usr/bin/env python3
"""Palabras de lectura por día del plan (para calcular minutos). Uso: python3 scripts/palabras.py"""
import json, glob, os, statistics
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
cache = {}
def caps(l):
    if l not in cache: cache[l] = json.load(open(f'{R}/biblia/{l}.json', encoding='utf-8'))['caps']
    return cache[l]
SUP = {'est': {'1:1a-1l': '101:1-11', '1:1m-1r': '101:12-17', '1:1s-9': '1:1-9', '3:13b-15': '103:1-7;3:14-15', '4:17b-17m': '104:1-11', '4:17n-17gg': '104:12-30', '8:12b-12x': '108:1-21', '10:3b-3l': '110:1-10', '10:3m': '110:11'},
       'dn': {'3:24s-90s': '103:24-90', '13:1-64': '113:1-64', '14:1-42': '114:1-42'}}
def b(s): 
    import re; return int(re.match(r'\d+', s).group())
def palabras(lib, rg):
    c = caps(lib); tot = 0
    for r in SUP.get(lib, {}).get(rg, rg).split(';'):
        a, _, z = r.partition('-'); c1, v1 = a.split(':')
        if not z: c2, v2 = c1, v1
        elif ':' in z: c2, v2 = z.split(':')
        else: c2, v2 = c1, z
        for k in sorted((int(x) for x in c if int(x) >= int(c1) and int(x) <= int(c2)), key=int):
            for n, t in c[str(k)]:
                if k == int(c1) and b(n) < b(v1): continue
                if k == int(c2) and v2 != '*' and b(n) > b(v2): continue
                tot += len(t.split())
    return tot
def dias():
    for f in sorted(glob.glob(f'{R}/plan/*.json')):
        for w in json.load(open(f, encoding='utf-8'))['semanas']:
            for d in w['dias']:
                lib = None; n = 0
                for it in d['items']:
                    lib = it.get('libro', lib)
                    if 'r' in it:
                        try: n += palabras(lib, it['r'])
                        except Exception: pass
                yield d['id'], n
if __name__ == '__main__':
    v = [(i, n) for i, n in dias()]
    ns = sorted(n for _, n in v if n)
    print('días con lectura', len(ns), 'mediana', statistics.median(ns), 'p90', ns[int(.9 * len(ns))], 'máx', ns[-1], 'total', sum(ns))
    for lim in (3000, 3600, 4000, 5000): print('>', lim, sum(1 for n in ns if n > lim))
