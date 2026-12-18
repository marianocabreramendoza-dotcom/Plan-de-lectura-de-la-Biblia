#!/usr/bin/env python3
"""
ampliar_plan.py — Completa el plan con los libros que faltaban (idempotente: aborta si ya se aplicó).
  1. Copia a data/biblia/ los textos de Vatican.va descargados (zip v3 descomprimido en --zip) y
     funde los suplementos griegos de Daniel en dn.json (caps 103 = Dn 3,24-90; 113 = Susana; 114 = Bel).
  2. Tiempo Ordinario: tras la Sabiduría 9 añade, en los 31 días que quedan libres en cualquier año
     (cap. 195 días del Ordinario menos 165 que ya usaba el plan = 30, más el jueves de la semana 24),
     Sab 10-19, Judit, 2 Macabeos, los Profetas Menores, Ezequiel y Daniel, repartidos por peso en versículos.
  3. Evangelios dominicales: Mateo en Adviento-Septuagésima-Cuaresma (+ pas-1-dom) y Juan en Pascua y Pentecostés.
Uso: python3 scripts/ampliar_plan.py /ruta/zip_descomprimido
"""
import json, os, sys
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda *p: os.path.join(RAIZ, 'data', *p)
zipdir = sys.argv[1]

def cargar(p): return json.load(open(p, encoding='utf-8'))
def guardar(p, o, **kw): json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, **kw)

plan = cargar(D('plan', '07-ordinario.json'))
if any(w['n'] >= 25 for w in plan['semanas']):
    sys.exit('Ya aplicado.')

# ---- 1. textos
for f in sorted(os.listdir(zipdir)):
    if f == 'dnsup.json': continue
    b = cargar(os.path.join(zipdir, f))
    if f == 'dn.json':
        s = cargar(os.path.join(zipdir, 'dnsup.json'))['caps']
        b['caps']['103'], b['caps']['113'], b['caps']['114'] = s['3'], s['13'], s['14']
    guardar(D('biblia', f), b, separators=(',', ':'))
print('textos copiados')

caps = lambda id: cargar(D('biblia', id + '.json'))['caps']

def unidad(libro, ref, t, versos):
    return dict(libro=libro, r=ref, t=t, w=versos)

def capitulos(libro, ids, cs, desde=1, hasta=None, nombre='Capítulo'):
    out = []
    for c in range(desde, (hasta or max(int(k) for k in cs if int(k) < 100)) + 1):
        v = cs[str(c)]
        out.append(unidad(libro, f'{c}:{v[0][0]}-{v[-1][0]}', f'{nombre} {c}', len(v)))
    return out

U = []
U += capitulos('sab', 'sab', caps('sab'), 10, 19)
for lib in ['jdt', '2mac', 'os', 'jl', 'am', 'abd', 'jon', 'miq', 'nah', 'hab', 'sof', 'ag', 'ez']:
    U += capitulos(lib, lib, caps(lib))
dn = caps('dn')
n3 = {v[0] for v in dn['3']}
U += capitulos('dn', 'dn', dn, 1, 2)
U.append(unidad('dn', '3:1-23', 'Capítulo 3: la estatua de oro y el horno', 23))
U.append(unidad('dn', '3:24s-90s', 'Oración de Azarías y cántico de los tres jóvenes (suplemento griego)', len(dn['103'])))
U.append(unidad('dn', '3:24-33', 'Capítulo 3: los jóvenes salvados', len(dn['3']) - 23))
U += capitulos('dn', 'dn', dn, 4, 12)
U.append(unidad('dn', '13:1-64', 'Susana (suplemento griego)', len(dn['113'])))
U.append(unidad('dn', '14:1-42', 'Bel y el dragón (suplemento griego)', len(dn['114'])))

def repartir(U, K):
    """Partición contigua de U en K grupos minimizando el máximo de versículos."""
    n = len(U); pre = [0]
    for u in U: pre.append(pre[-1] + u['w'])
    INF = 10**9
    f = [[INF] * (n + 1) for _ in range(K + 1)]; g = [[0] * (n + 1) for _ in range(K + 1)]
    f[0][0] = 0
    for k in range(1, K + 1):
        for i in range(k, n + 1):
            for j in range(k - 1, i):
                m = max(f[k - 1][j], pre[i] - pre[j])
                if m < f[k][i]: f[k][i], g[k][i] = m, j
    cortes, i = [], n
    for k in range(K, 0, -1): j = g[k][i]; cortes.append((j, i)); i = j
    return [U[a:b] for a, b in reversed(cortes)], f[K][n]

grupos, maximo = repartir(U, 31)
print('unidades', len(U), 'versículos', sum(u['w'] for u in U), 'máx/día', maximo)

def items(us, previos=()):
    out = list(previos); actual = None
    for u in us:
        if u['libro'] != actual:
            out.append({'libro': u['libro']}); actual = u['libro']
        out.append({'r': u['r'], 't': u['t']})
    return out

NOMB = [('DOM', 'dom'), ('LUN', 'lun'), ('MAR', 'mar'), ('MIÉ', 'mie'), ('JUE', 'jue'), ('VIE', 'vie'), ('SÁB', 'sab')]
w24 = plan['semanas'][-1]
assert [d['id'] for d in w24['dias']][-1] == 'ord-24-jue'
nota = w24['dias'][-1]['items'][0]           # «Comentario general a las Colecciones Proféticas»
assert 'nota' in nota
w24['dias'][-1]['items'] = items(grupos[0])
dias_nuevos = [('ord-24-vie', 'VIE'), ('ord-24-sab', 'SÁB')]
w24['dias'] += [{'id': i, 'dia': d, 'items': []} for i, d in dias_nuevos]
for n in range(25, 29):
    plan['semanas'].append({'n': n, 'nombre': f'Semana {n} del Tiempo Ordinario',
                            'dias': [{'id': f'ord-{n}-{c}', 'dia': d, 'items': []} for d, c in NOMB]})
libres = w24['dias'][-2:] + [d for w in plan['semanas'][-4:] for d in w['dias']]
assert len(libres) == 30
for i, (d, g) in enumerate(zip(libres, grupos[1:])):
    d['items'] = items(g, [nota] if i == 0 else [])
guardar(D('plan', '07-ordinario.json'), plan, separators=(',', ':'))

# ---- 3. Evangelios dominicales
def domingos(archivo, ids):
    p = cargar(D('plan', archivo)); mapa = {d['id']: d for w in p['semanas'] for d in w['dias']}
    return p, [mapa[i] for i in ids]

def asignar(libro, nombre, dias_, cs, extra=0):
    us = capitulos(libro, libro, cs, nombre='Capítulo')
    gs, m = repartir(us, len(dias_))
    for d, g in zip(dias_, gs):
        d['items'] += [{'libro': libro}, {'sec': f'Evangelio del domingo · {nombre}'}] + [{'r': u['r'], 't': u['t']} for u in g]
    print(nombre, 'máx versículos/domingo', m)

pa, da = domingos('01-adviento.json', [f'adv-{i}-dom' for i in range(1, 5)])
ps, ds = domingos('03-septuagesima.json', [f'sep-{i}-dom' for i in range(1, 4)])
pc, dc = domingos('04-cuaresma.json', [f'cua-{i}-dom' for i in range(1, 7)])
pp, dp = domingos('05-pascua.json', [f'pas-{i}-dom' for i in range(1, 8)])
pe, de = domingos('06-pentecostes.json', [f'pen-{i}-dom' for i in range(1, 3)])
asignar('mt', 'Mateo', da + ds + dc + dp[:1], caps('mt'))
asignar('jn', 'Juan', dp[1:] + de, caps('jn'))
for f, p in [('01-adviento.json', pa), ('03-septuagesima.json', ps), ('04-cuaresma.json', pc), ('05-pascua.json', pp), ('06-pentecostes.json', pe)]:
    guardar(D('plan', f), p, separators=(',', ':'))
print('plan escrito')

# ---- 4. Colosenses en la secuencia paulina (ya aplicado a mano antes de este bloque):
#   ord-4-vie: antes de Tito se inserta {libro: col} + 4 capítulos. Ver data/plan/07-ordinario.json.
