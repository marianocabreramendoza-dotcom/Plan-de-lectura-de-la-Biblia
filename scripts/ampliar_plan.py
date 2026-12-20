#!/usr/bin/env python3
"""
ampliar_plan.py — Completa el plan con los libros que faltaban. Parte del plan original de los PDF
(`git checkout 383c065 -- data/plan`) y es idempotente (aborta si ya se aplicó).

  1. Copia a data/biblia/ los textos descargados de Vatican.va (zip descomprimido en argv[1]) y funde los
     suplementos griegos de Daniel en dn.json (caps 103 = Dn 3,24-90; 113 = Susana; 114 = Bel).
  2. Tiempo Ordinario: tras Sab 9 añade, en los 31 días libres (jueves de la semana 24 → sábado de la 28; el
     Ordinario dispone de ≥195 días en cualquier año), Sab 10-19, 2 Macabeos, Profetas Menores,
     Ezequiel y Daniel, repartidos por PALABRAS (carga pareja por día; se puede cortar un capítulo en dos días).
  3. Relatos evangélicos que marca el plan original (no los Evangelios completos): infancia y Magos (Navidad/Epifanía),
     Pasión (Cuaresma 5-6) y Resurrección (Pascua 1), en los días más livianos.
  3a. Navidad: 8 días nuevos (nav-epi-1..8, 30 dic → 6 ene): Lc 2,21-52, Mt 1, Hch 6-7, Judit y, el 6 ene, Mt 2.
  3b. Se quitan adv-4-lun/mar (Rut, ya está en el Ordinario).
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

# ---- 3. Relatos evangélicos que marca el plan original (infancia, Pasión, Resurrección), sin el resto de los Evangelios
import palabras as PAL
base = dict(PAL.dias())
def semanas(archivo, rango):
    p = cargar(D('plan', archivo)); return p, [d for w in p['semanas'] if w['n'] in rango for d in w['dias']]
def mas_livianos(dias_, n):
    """Los n días con menos palabras, en orden cronológico."""
    elegidos = sorted(dias_, key=lambda d: base[d['id']])[:n]
    pos = {id(d): i for i, d in enumerate(dias_)}
    return sorted(elegidos, key=lambda d: pos[id(d)])

def rango(libro, cs, c1, v1, c2, v2, titulo):
    """Flujo de versículos desde c1:v1 hasta c2:v2 con un título fijo."""
    out = []
    for c in range(c1, c2 + 1):
        for n, t in cs[str(c)]:
            k = int(''.join(ch for ch in n if ch.isdigit()))
            if (c == c1 and k < v1) or (c == c2 and k > v2): continue
            out.append((libro, str(c), n, pal(t), titulo, str(c)))
    return out

def con_secciones(its, nombres):
    out = []
    for i in its:
        out.append(i)
        if 'libro' in i and i['libro'] in nombres: out.append({'sec': nombres[i['libro']]})
    return out

# 3a. Navidad y Epifanía: tras nav-ester-4 quedan entre 8 y 14 días sin lectura; los 8 primeros (30 dic → 6 ene) son seguros.
mt, lc, hch, jdt = caps('mt'), caps('lc'), caps('hch'), caps('jdt')
Fn = (rango('lc', lc, 2, 21, 2, 52, 'Circuncisión, presentación en el Templo y niñez de Jesús')
      + rango('mt', mt, 1, 1, 1, 25, 'Genealogía y nacimiento de Jesús, según Mateo')
      + rango('hch', hch, 6, 1, 6, 15, 'Los siete diáconos; Esteban es arrestado')
      + rango('hch', hch, 7, 1, 7, 60, 'Discurso y martirio de san Esteban')
      + flujo_cap('jdt', jdt, 1, 16))
F_magos = rango('mt', mt, 2, 1, 2, 12, 'La visita de los Magos (Epifanía)') + rango('mt', mt, 2, 13, 2, 23, 'Huida a Egipto y regreso a Nazaret')
w_magos = sum(x[3] for x in F_magos)
dias_n, Mn = armar_dias(Fn, [0] * 7 + [w_magos])
magos, _ = armar_dias(F_magos, [0])
dias_n[7] = magos[0] + dias_n[7]
pn = cargar(D('plan', '02-navidad.json'))
pn['semanas'].append({'n': 2, 'nombre': 'Octava de Navidad y Epifanía', 'dias': [
    {'id': f'nav-epi-{i + 1}', 'dia': '', 'etiqueta': 'Epifanía del Señor' if i == 7 else f'Navidad ({i + 1}/8)', 'items': its}
    for i, its in enumerate(dias_n)]})
guardar(D('plan', '02-navidad.json'), pn)
print('Navidad/Epifanía: máx palabras/día', Mn)

# 3b. Rut ya se lee en el Ordinario (semana 7): se quitan los dos días duplicados de la 4.ª semana de Adviento.
pa = cargar(D('plan', '01-adviento.json'))
for w in pa['semanas']:
    w['dias'] = [d for d in w['dias'] if d['id'] not in ('adv-4-lun', 'adv-4-mar')]
guardar(D('plan', '01-adviento.json'), pa)

# 3c. Pasión (días livianos de las dos últimas semanas de Cuaresma) y Resurrección (días livianos de la semana 1 de Pascua)
mc, jn = caps('mc'), caps('jn')
NOMBRES = {'mt': 'Mateo', 'mc': 'Marcos', 'lc': 'Lucas', 'jn': 'Juan'}
def relato(par, dias_, etiqueta):
    F = []
    for lib, cs, c1, c2 in par: F += flujo_cap(lib, cs, c1, c2)
    its, M = armar_dias(F, [base[d['id']] for d in dias_])
    for d, i in zip(dias_, its):
        if i: d['items'] += con_secciones(i, {k: f'{etiqueta} · según {v}' for k, v in NOMBRES.items()})
    print(etiqueta, 'días', len(dias_), 'máx palabras', M)
pc, dc = semanas('04-cuaresma.json', {5, 6})
relato([('mt', mt, 26, 27), ('mc', mc, 14, 15), ('lc', lc, 22, 23), ('jn', jn, 18, 19)], mas_livianos(dc, 10), 'Relato de la Pasión')
pp, dp = semanas('05-pascua.json', {1})
relato([('mt', mt, 28, 28), ('mc', mc, 16, 16), ('lc', lc, 24, 24), ('jn', jn, 20, 21)], mas_livianos(dp, 5), 'Relato de la Resurrección')
guardar(D('plan', '04-cuaresma.json'), pc); guardar(D('plan', '05-pascua.json'), pp)

# ---- 4. Colosenses antes de Tito
c = caps('col')
d = [d for w in plan['semanas'] for d in w['dias'] if d['id'] == 'ord-4-vie'][0]
d['items'] = [{'libro': 'col'}] + [{'r': f'{k}:{c[str(k)][0][0]}-{c[str(k)][-1][0]}', 't': f'Capítulo {k}'} for k in range(1, 5)] + d['items']
guardar(D('plan', '07-ordinario.json'), plan)
print('plan escrito')
