#!/usr/bin/env python3
"""PDF «Plan inicial de lectura de la Biblia en un año» → data/plan-iniciacion.json (ids ini-NNN) y volcado de revisión."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pdfplumber, comun_planes as C
pdf = pdfplumber.open(sys.argv[1])
VOL = '--volcar' in sys.argv

def lineas(pg):
    ws = pg.extract_words(extra_attrs=['fontname', 'size'], keep_blank_chars=False, x_tolerance=1.5)
    ws.sort(key=lambda w: (round(w['top'] / 3), w['x0']))
    out, cur, ct = [], [], None
    for w in sorted(ws, key=lambda w: w['top']):
        if ct is None or abs(w['top'] - ct) > 3.5:
            if cur: out.append(cur)
            cur, ct = [w], w['top']
        else: cur.append(w)
    if cur: out.append(cur)
    res = []
    for l in out:
        l.sort(key=lambda w: w['x0']); m = []
        for w in l:                      # une trozos de versalitas partidos ("L"+"OS")
            if m and w['x0'] - m[-1]['x1'] < 1.2 and 'Italic' not in w['fontname']: m[-1] = dict(m[-1], text=m[-1]['text'] + w['text'], x1=w['x1'])
            else: m.append(dict(w))
        res.append(m)
    return res

filas = []     # eventos: ('dia', dict) | ('enc', texto, x0) | ('hito', texto)
cur = None; visto_it = False
for pg in pdf.pages[1:]:
    for l in lineas(pg):
        txt = ' '.join(w['text'] for w in l)
        if re.search(r'\bDÍA\b.*PASAJE', txt) or txt.strip() in ('', '3') or (re.fullmatch(r'\d{1,2}', txt) and l[0]['x0'] < 100): continue
        it = [w for w in l if 'Italic' in w['fontname']]
        rg = [w for w in l if 'Italic' not in w['fontname']]
        num = [w for w in rg if 118 <= w['x0'] < 150 and re.fullmatch(r'\d{1,3}', w['text'])]
        if num and rg[0] is num[0]:
            cur = dict(n=int(num[0]['text']), p=[], o=[], tp=[], to=[]); visto_it = False
            filas.append(('dia', cur)); rg = rg[1:]
        elif not it and rg and (rg[0]['x0'] < 118 or re.match(r'^(c\. ?\d+|\d+ [AD]C)', txt)):
            filas.append(('hito', txt)); cur = None; visto_it = False; continue
        elif not it and (cur is None or visto_it):
            if filas and filas[-1][0] == 'hito' and not txt.isupper(): filas[-1] = ('hito', filas[-1][1] + ' ' + txt)
            else:
                # una línea de encabezado puede traer dos columnas (p. ej. «GÉNESIS … SALMOS»)
                if re.fullmatch(r'\d{1,2}', txt.strip()): continue
                izq = [w for w in rg if w['x0'] < 365]; der = [w for w in rg if w['x0'] >= 365]
                if izq: filas.append(('enc', ' '.join(w['text'] for w in izq), 'p'))
                if der: filas.append(('enc', ' '.join(w['text'] for w in der), 'o'))
            continue
        if cur is None: continue
        for w in rg: (cur['p'] if w['x0'] < 300 else cur['o']).append(w)
        if it:
            visto_it = True
            izq = [w for w in it if w['x0'] < 311]; der = [w for w in it if w['x0'] >= 311]
            cur['tp'].append(' '.join(w['text'] for w in izq)); cur['to'].append(' '.join(w['text'] for w in der))
txt_w = lambda ws: re.sub(r'\s+', ' ', ' '.join(w['text'] for w in ws if not (w['size'] < 8 and w['text'].isdigit()))).strip()

DASH = lambda t: re.sub(r'\s*[–—]\s*', '-', t)
def limpia(t): return re.sub(r'\s+', ' ', DASH(t)).strip()

# ---------- pasada 2: contexto de libro, encabezados, hitos ----------
libro_act = None; pend = []             # encabezados pendientes de asignar al próximo día
alianza = None; dias = {}
ALIANZAS = []                           # (nombre, mediador, signo)
for f in filas:
    if f[0] == 'enc':
        t = f[1]
        if re.fullmatch(r'\d{1,2}', t) or f[2] == 'o' and t in ('SALMOS',): continue
        if f[2] == 'p' and re.fullmatch(r'[A-ZÁÉÍÓÚÑ0-9 ]+', t):
            try: libro_act = C.libro_id(t.title().replace(' Y ', ' y ')); continue
            except KeyError: pass
        if t == 'EVANGELIOS': libro_act = None; continue
        if t == 'HECHOS': libro_act = 'hch'; continue
        pend.append(('enc', t, f[2]))
    elif f[0] == 'hito':
        pend.append(('hito', re.sub(r'(?<=[a-záéíóúñ]) \d{1,2}$', '', f[1]).strip(), 'p'))
    else:
        d = f[1]; n = d['n']
        dias[n] = dict(n=n, libro=libro_act, p=limpia(txt_w(d['p'])), o=limpia(txt_w(d['o'])),
                       tp=re.sub(r'\s+', ' ', ' '.join(d['tp'])).strip(), to=re.sub(r'\s+', ' ', ' '.join(d['to'])).strip(), pend=pend)
        pend = []

# ---------- pasada 3: pasajes → refs ----------
BOOKRX = re.compile(r'^((?:[123] )?[A-Za-zÁÉÍÓÚáéíóúñ]+)\s+(\d.*)$')
OVERRIDE = {   # casos ambiguos o erratas del PDF resueltos a mano (libro, refs)
    116: [('1sm', '19:1-10;20:1-*')],              # «19:1–10, 20»: el capítulo 20 es la «advertencia de Jonatán»
    196: [('2re', '21:1-22:2')],                    # «21:1 – 22, 2» = 21:1–22:2
    294: [('mt', '26:3-5;26:14-16')],               # «26:3–5; 14:16»: la conspiración incluye el pacto de Judas (26,14-16)
    352: [('heb', '4:12-16;11:1-*;12:1-4')],        # «4:12–16, 11; 12:1–4»: el capítulo 11 completo
    203: [('jer', '24:1-*')], 204: [('jer', '37:1-38:5')], 205: [('jer', '38:6-13')], 206: [('jer', '38:14-40:6')],
}
PARALELOS = {}
def refs_pasaje(n, libro, txt):
    """→ lista [(libro, ref)] y nota de paralelos"""
    if n in OVERRIDE: return OVERRIDE[n], None
    par = None
    m = re.search(r'\[([^\]]+)\]', txt)
    if m:
        txt = txt.replace(m.group(0), '').strip(); b = BOOKRX.match(m.group(1).title().replace('Crónicas', '2 Crónicas') if False else m.group(1))
        if b:
            pl = C.libro_id('2 Crónicas' if b.group(1).upper() == 'CRÓNICAS' else b.group(1))
            par = (pl, C.a_ref(pl, b.group(2)))
    out = []; last_c = None
    for tok in [t.strip() for t in re.split(r'(?<=[\d])\s*([;,])\s*', txt) if t.strip()]:
        pass
    toks = re.findall(r'[^;,]+|[;,]', txt)
    sep = ';'; cur = libro
    for tk in toks:
        tk = tk.strip()
        if tk in (';', ','): sep = tk; continue
        if not tk: continue
        m = BOOKRX.match(tk)
        if m:
            try: cur = C.libro_id(m.group(1)); tk = m.group(2); last_c = None
            except KeyError: pass
        tk = re.sub(r':\s+', ':', tk)
        if sep == ',' and last_c and re.fullmatch(r'\d+(-\d+)?', tk):
            a, _, z = tk.partition('-'); ref = f'{last_c}:{a}-{z or a}'
        else:
            ref = C.a_ref(cur, tk)
        mm = re.search(r'(\d+):\d+[a-z]?(?:-(?:(\d+):)?\d+[a-z]?)?$', ref.split(';')[-1])
        last_c = (mm.group(2) or mm.group(1)) if mm and ':' in tk else None
        out.append((cur, ref))
    return out, par

def refs_oracion(n, txt):
    """Oración bíblica → (libro, ref) o None"""
    t = txt.strip()
    if not t: return None
    if n == 121: return ('2sm', '1:17-27')
    if n == 138: return ('prov', '8:1-*')
    if re.match(r'^[A-Za-zÁÉÍÓÚ]', t) and not t.startswith('Salmo'):
        m = BOOKRX.match(t.title() if t.isupper() or ' ' not in t else t)
        mm = re.match(r'^(PROVERBIOS)\s+(.*)$', t)
        if mm:
            return ('prov', ';'.join(C.a_ref('prov', x) if ':' in x else x for x in (limpia(mm.group(2)).split(', '))))
        m = re.match(r'^([A-ZÁÉÍÓÚ]+)\s+(\d.*)$', t)
        lib = C.libro_id(m.group(1)); return (lib, C.a_ref(lib, limpia(m.group(2))))
    if re.match(r'^\d+:\d', t):          # lista de Proverbios sin título
        return ('prov', ';'.join(C.a_ref('prov', x) for x in limpia(t).replace(', ', ',').split(',')))
    t = re.sub(r'^Salmo\s+', '', t)
    m = re.fullmatch(r'(\d+)(?:-\d+)?\s*([AB])?\s*(?:\(\s*(\d+)(?:-(\d+))?\s*([AB])?\s*\))?\s*(?::\s*(.*))?', limpia(t))
    if not m: raise ValueError(f'oración no válida día {n}: {txt!r}')
    num, letra, par, par2, parl, vs = m.groups()
    if n == 233: return ('sal', '147:1-*')
    if par and int(par) == int(num) - 1 and not letra: par = num        # «51 (50)»: el PDF invirtió el orden
    s = int(par) if par else int(num)
    if letra in ('A', 'B') and not par: s = int(num)
    if par2: s = int(par2)                                         # «114-115 (116)» ya viene como 116
    if parl == 'A' and s == 147: return ('sal', '147:1-11')
    if parl == 'B' and s == 147: return ('sal', '147:12-*')
    if not vs: return ('sal', f'{s}:1-*')
    parts = []
    for p in vs.split(','):
        a, _, z = limpia(p).partition('-'); parts.append(f'{s}:{a.strip()}-{(z or a).strip()}')
    return ('sal', ';'.join(parts))

def fecha_hito(t):
    m = re.match(r'^(c\. ?\d+|\d+ ?[–-] ?\d+|\d+)(?: ([AD])C)?\s+(.*)$', t)
    if not m: return t
    f, era, r = m.groups()
    era = {'A': ' a. C.', 'D': ' d. C.'}.get(era, ' a. C.' if re.fullmatch(r'\d+', f) and False else '')
    return f'{f}{era} · {r}'

problemas = []
def verif(n, lib, ref, tipo):
    e = C.verificar(lib, ref)
    if e: problemas.append((n, tipo, lib, ref, e))
resultado = {}
for n in sorted(dias):
    d = dias[n]
    if not d['p'] and not d['o'] and not d['tp']:
        resultado[n] = dict(n=n, vacio=True, pend=d['pend']); continue
    try: psg, par = refs_pasaje(n, d['libro'], d['p'])
    except Exception as e: problemas.append((n, 'pasaje', d['libro'], d['p'], repr(e))); psg, par = [], None
    ora = None
    try: ora = refs_oracion(n, d['o'])
    except Exception as e: problemas.append((n, 'oración', None, d['o'], repr(e)))
    psg = [(l, C.ajustar(l, r)) for l, r in psg]
    for l, r in psg: verif(n, l, r, 'pasaje')
    if ora:
        ora = (ora[0], C.ajustar(*ora)); verif(n, *ora, 'oración')
    resultado[n] = dict(n=n, psg=psg, par=par, ora=ora, tp=d['tp'], to=d['to'], pend=d['pend'])


# ---------- pasada 4: JSON ----------
def cap(t):
    t = t.capitalize()
    for a in ('Abraham', 'Dios', 'Iglesia'): t = re.sub(r'\b' + a.lower() + r'\b', a, t)
    return t
def items_pend(pend):
    out, nombre, med = [], None, []
    for tipo, t, _ in pend:
        if tipo == 'hito': out.append({'nota': fecha_hito(t)})
        elif t.startswith('ALIANZA'): nombre = cap(t)
        elif t == 'CATÓLICA' and nombre: nombre += ' católica'
        elif t.startswith(('Mediador', 'Signo')): med.append(t)
        elif t.isupper(): out.append({'sec': cap(t)})
        else: out.append({'nota': t})
    pre = ([{'sec': nombre}] if nombre else []) + ([{'nota': ' · '.join(med)}] if med else [])
    return nombre, pre + out
def dia_json(n, r):
    nombre, it = items_pend(r['pend'])
    if r.get('vacio'):
        return nombre, dict(id=f'ini-{n:03d}', dia=f'Día {n}', etiqueta=f'Día {n} · reserva', items=it + [{'nota': 'Día de reserva: para ponerte al día, repasar o releer lo que más te haya tocado.'}])
    psg = r['psg']; prim = True
    for lib, ref in psg:
        if not it or it[-1].get('libro') != lib or it[-2:-1] == [] and False: pass
    grupos = []
    for lib, ref in psg:
        if grupos and grupos[-1][0] == lib: grupos[-1][1].append(ref)
        else: grupos.append((lib, [ref]))
    for gi, (lib, refs) in enumerate(grupos):
        it.append({'libro': lib})
        for k, ref in enumerate(refs):
            e = {'r': ref}
            if gi == 0 and k == 0 and r['tp']: e['t'] = r['tp']
            it.append(e)
    if r['par']: it.append({'nota': 'Paralelo: ' + C.LIBROS_ABREV[r['par'][0]] + ' ' + r['par'][1].replace('-', '–')})
    if r['ora']:
        lib, ref = r['ora']; e = {'r': ref}
        if r['to']: e['t'] = r['to']
        it += [{'libro': lib, 'opt': True}, e]
    return nombre, dict(id=f'ini-{n:03d}', dia=f'Día {n}', etiqueta=f'Día {n}', items=it)
if '--json' in sys.argv:
    tiempos = []; cur_t = None
    final = resultado[357]['pend'] if 357 in resultado else []
    resultado[357]['pend'] = []
    for n in sorted(resultado):
        if n in range(145, 150): continue
        nombre, d = dia_json(n, resultado[n])
        if n == 356: d['items'] += [{'nota': fecha_hito(t)} for tipo, t, _ in final]
        if n >= 357:
            if not tiempos or tiempos[-1]['id'] != 'ini-reserva':
                tiempos.append(dict(id='ini-reserva', cod='ini', nombre='Días de reserva', orden=len(tiempos) + 1, semanas=[dict(n=1, nombre='Para ponerte al día', dias=[])]))
            tiempos[-1]['semanas'][0]['dias'].append(d); continue
        if nombre or not tiempos:
            tiempos.append(dict(id=f'ini-{len(tiempos) + 1}', cod='ini', nombre=nombre, orden=len(tiempos) + 1, semanas=[]))
        t = tiempos[-1]
        if not t['semanas'] or len(t['semanas'][-1]['dias']) >= 7: t['semanas'].append(dict(n=len(t['semanas']) + 1, nombre='', dias=[]))
        t['semanas'][-1]['dias'].append(d)
    for t in tiempos:
        for w in t['semanas']:
            ns = [int(d['id'][4:]) for d in w['dias']]; w['nombre'] = w['nombre'] or f'Días {ns[0]}–{ns[-1]}'
    out = os.path.join(C.RAIZ, 'data', 'plan-iniciacion.json')
    json.dump(dict(id='iniciacion', tiempos=tiempos), open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('escrito', out, len(tiempos), 'tiempos', sum(len(w['dias']) for t in tiempos for w in t['semanas']), 'días', file=sys.stderr)
if '--revisar' in sys.argv:
    for n, r in resultado.items():
        if r.get('vacio'): print(n, 'VACÍO', [p[1][:25] for p in r['pend']]); continue
        print(n, r['psg'], r['par'] or '', '|', r['ora'], '|', r['tp'][:40], '|', r['to'][:30])
print(len(resultado), 'días;', len(problemas), 'problemas', file=sys.stderr)
for p in problemas: print(' ', p, file=sys.stderr)
