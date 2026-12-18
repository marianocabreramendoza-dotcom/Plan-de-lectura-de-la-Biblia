#!/usr/bin/env python3
"""
ampliar_plan.py — Completa el plan con los libros que faltaban. Parte del plan original de los PDF
(`git checkout 383c065 -- data/plan`) y es idempotente (aborta si ya se aplicó).

  1. Copia a data/biblia/ los textos descargados de Vatican.va (zip descomprimido en argv[1]) y funde los
     suplementos griegos de Daniel en dn.json (caps 103 = Dn 3,24-90; 113 = Susana; 114 = Bel).
  2. Tiempo Ordinario: tras Sab 9 añade, en los 31 días libres (jueves de la semana 24 → sábado de la 28; el
     Ordinario dispone de ≥195 días en cualquier año), Sab 10-19, 2 Macabeos, Profetas Menores,
     Ezequiel y Daniel, repartidos por PALABRAS (carga pareja por día; se puede cortar un capítulo en dos días).
  3b. Judit: 6 días de las semanas 14-23 del Ordinario (los más livianos), por palabras.
  3. Evangelios: Mateo (13 días de Adviento 1-3, Septuagésima y Cuaresma + 1 de Semana Santa) y Juan (12 días
     de Pascua 2-7 y Pentecostés), en los días MÁS livianos del plan y repartidos por palabras.
  4. Colosenses: viernes de la semana 4, antes de Tito.
Uso: python3 scripts/ampliar_plan.py /ruta/zip_descomprimido
"""
import json, os, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda *p: os.path.join(RAIZ, 'data', *p)
def cargar(p): return json.load(open(p, encoding='utf-8'))
def guardar(p, o): json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

plan = cargar(D('plan', '07-ordinario.json'))
if any(w['n'] >= 25 for w in plan['semanas']):
    sys.exit('Ya aplicado.')

# ---- 1. textos
if not os.path.exists(D('biblia', 'ez.json')):
    for f in sorted(os.listdir(sys.argv[1])):
        if f == 'dnsup.json': continue
        b = cargar(os.path.join(sys.argv[1], f))
        if f == 'dn.json':
            s = cargar(os.path.join(sys.argv[1], 'dnsup.json'))['caps']
            b['caps']['103'], b['caps']['113'], b['caps']['114'] = s['3'], s['13'], s['14']
        guardar(D('biblia', f), b)
caps = lambda id: cargar(D('biblia', id + '.json'))['caps']
pal = lambda t: len(t.split())

# ---- flujo de versos: (libro, capítulo_ref, etiqueta, palabras, título_cap)
def flujo_cap(libro, cs, c1, c2, nombre=None):
    out = []
    for c in range(c1, c2 + 1):
        for n, t in cs[str(c)]: out.append((libro, str(c), n, pal(t), nombre or f'Capítulo {c}', str(c)))
    return out

def flujo_dn():
    dn = caps('dn'); out = flujo_cap('dn', dn, 1, 2)
    v3 = dn['3']
    out += [('dn', '3', n, pal(t), 'Capítulo 3: la estatua de oro y el horno', '3') for n, t in v3 if int(n) <= 23]
    out.append(('dn', '3s', '24', sum(pal(t) for n, t in dn['103']), 'Oración de Azarías y cántico de los tres jóvenes (suplemento griego)', '3:24s-90s'))
    out += [('dn', '3', n, pal(t), 'Capítulo 3: los jóvenes salvados', '3') for n, t in v3 if int(n) > 23]
    out += flujo_cap('dn', dn, 4, 12)
    out.append(('dn', '13s', '1', sum(pal(t) for n, t in dn['113']), 'Susana (suplemento griego)', '13:1-64'))
    out.append(('dn', '14s', '1', sum(pal(t) for n, t in dn['114']), 'Bel y el dragón (suplemento griego)', '14:1-42'))
    return out

def repartir(F, bases, tol=0.18):
    """Reparte el flujo F en len(bases) días minimizando el máximo de (base + palabras); prefiere cortar en fin de capítulo."""
    K = len(bases)
    def cortar(M):
        dias, i = [], 0
        for k in range(K):
            cap_ = M - bases[k]; j, acum = i, 0
            while j < len(F) and acum + F[j][3] <= cap_: acum += F[j][3]; j += 1
            if j < len(F) and k < K - 1:                      # preferir fin de capítulo si está cerca
                m = j
                while m > i and F[m - 1][1] == F[m][1] and F[m - 1][0] == F[m][0]: m -= 1
                if m > i and sum(x[3] for x in F[m:j]) <= tol * cap_: j = m
            dias.append((i, j)); i = j
        return dias if i == len(F) else None
    lo, hi = max(bases), sum(x[3] for x in F) + max(bases)
    while lo < hi:
        mid = (lo + hi) // 2
        if cortar(mid): hi = mid
        else: lo = mid + 1
    return [F[a:b] for a, b in cortar(lo)], lo

def items(seg, partes_prev):
    """seg: versos consecutivos → items del plan ({libro}, {r,t})."""
    out, actual, i = [], None, 0
    while i < len(seg):
        j = i
        while j + 1 < len(seg) and seg[j + 1][1] == seg[i][1] and seg[j + 1][0] == seg[i][0]: j += 1
        lib, cap_, a, b, tit, ref = seg[i][0], seg[i][1], seg[i][2], seg[j][2], seg[i][4], seg[i][5]
        if lib != actual: out.append({'libro': lib}); actual = lib
        completo = None
        out.append({'r': ref if ':' in ref else f'{ref}:{a}-{b}', 't': tit, '_c': (lib, cap_, a, b)})
        i = j + 1
    return out

def armar_dias(F, bases):
    grupos, M = repartir(F, bases)
    # nº de versos por capítulo (para marcar partes)
    tot = {}
    for x in F: tot[(x[0], x[1])] = tot.get((x[0], x[1]), 0) + 1
    res = []
    for g in grupos:
        its = []
        for it in items(g, None):
            if '_c' not in it: its.append(it); continue
            lib, cap_, a, b = it.pop('_c')
            n = sum(1 for x in g if x[0] == lib and x[1] == cap_)
            if n < tot[(lib, cap_)] and not it['t'].startswith(('Oración', 'Susana', 'Bel')):
                it['t'] += ' (parte)' if not it['t'].endswith(')') else ''
            its.append(it)
        res.append(its)
    return res, M

# ---- 2. cola del Ordinario
F = flujo_cap('sab', caps('sab'), 10, 19)
for lib in ['2mac', 'os', 'jl', 'am', 'abd', 'jon', 'miq', 'nah', 'hab', 'sof', 'ag', 'ez']:
    cs = caps(lib); F += flujo_cap(lib, cs, 1, max(int(k) for k in cs))
F += flujo_dn()
NOMB = [('DOM', 'dom'), ('LUN', 'lun'), ('MAR', 'mar'), ('MIÉ', 'mie'), ('JUE', 'jue'), ('VIE', 'vie'), ('SÁB', 'sab')]
w24 = plan['semanas'][-1]
assert w24['dias'][-1]['id'] == 'ord-24-jue'
nota = w24['dias'][-1]['items'][0]; assert 'nota' in nota
w24['dias'] += [{'id': 'ord-24-vie', 'dia': 'VIE', 'items': []}, {'id': 'ord-24-sab', 'dia': 'SÁB', 'items': []}]
for n in range(25, 29):
    plan['semanas'].append({'n': n, 'nombre': f'Semana {n} del Tiempo Ordinario',
                            'dias': [{'id': f'ord-{n}-{c}', 'dia': d, 'items': []} for d, c in NOMB]})
libres = [w24['dias'][-3]] + w24['dias'][-2:] + [d for w in plan['semanas'][-4:] for d in w['dias']]
assert len(libres) == 31
res, M = armar_dias(F, [0] * 31)
for i, (d, its) in enumerate(zip(libres, res)):
    d['items'] = its if i == 0 else ([nota] + its if i == 1 else its)
print('cola: palabras totales', sum(x[3] for x in F), 'máx/día', M)

# ---- 3. Evangelios dominicales (sobre los domingos menos cargados)
import palabras as PAL
base = dict(PAL.dias())
def semanas(archivo, rango):
    p = cargar(D('plan', archivo)); return p, [d for w in p['semanas'] if w['n'] in rango for d in w['dias']]
def mas_livianos(dias_, n, ultimo=None):
    """Los n días con menos palabras (orden cronológico); si se pide 'ultimo', el último es el más liviano de esa lista."""
    elegidos = sorted(dias_, key=lambda d: base[d['id']])[:n]
    if ultimo:
        elegidos = elegidos[:-1] + [min(ultimo, key=lambda d: base[d['id']])]
    pos = {id(d): i for i, d in enumerate(dias_ + (ultimo or []))}
    return sorted(elegidos, key=lambda d: pos[id(d)])
# Solo días que existen en TODOS los años (la 4.ª semana de Adviento a veces la tapa el 24 de dic.)
pa, da = semanas('01-adviento.json', {1, 2, 3})
ps, ds = semanas('03-septuagesima.json', {1, 2, 3})
pc, dc = semanas('04-cuaresma.json', {1, 2, 3, 4, 5, 6})
pp, dp = semanas('05-pascua.json', {2, 3, 4, 5, 6, 7})
pe, de = semanas('06-pentecostes.json', {1, 2})
def asignar(libro, nombre, dias_, sec=True):
    cs = caps(libro); Fv = flujo_cap(libro, cs, 1, max(int(k) for k in cs))
    its_dias, M = armar_dias(Fv, [base[d['id']] for d in dias_])
    for d, its in zip(dias_, its_dias):
        if its: d['items'] += [{'libro': libro}] + ([{'sec': f'Evangelio · {nombre}'}] if sec else []) + [i for i in its if 'r' in i]
    print(nombre, 'días', len(dias_), 'máx palabras', M)
semana_santa = [d for d in dc if d['id'].startswith('cua-6-')]
asignar('mt', 'Mateo', mas_livianos(da + ds + [d for d in dc if not d['id'].startswith('cua-6-')], 13, semana_santa))
asignar('jn', 'Juan', mas_livianos(dp + de, 12))
for f, p in [('01-adviento.json', pa), ('03-septuagesima.json', ps), ('04-cuaresma.json', pc), ('05-pascua.json', pp), ('06-pentecostes.json', pe)]:
    guardar(D('plan', f), p)

# ---- 3b. Judit en los días más livianos de las semanas 14-23 del Ordinario (junto a Tobías, Esdras y Macabeos)
asignar('jdt', 'Judit', mas_livianos([d for w in plan['semanas'] if 14 <= w['n'] <= 23 for d in w['dias']], 6), sec=False)

# ---- 4. Colosenses antes de Tito
c = caps('col')
d = [d for w in plan['semanas'] for d in w['dias'] if d['id'] == 'ord-4-vie'][0]
d['items'] = [{'libro': 'col'}] + [{'r': f'{k}:{c[str(k)][0][0]}-{c[str(k)][-1][0]}', 't': f'Capítulo {k}'} for k in range(1, 5)] + d['items']
guardar(D('plan', '07-ordinario.json'), plan)
print('plan escrito')
