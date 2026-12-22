#!/usr/bin/env python3
"""DOCX «Antiguo y Nuevo Testamento» (Biblia para niños) → data/plan-ninos.json.
Cada relato numerado es un «día». Lo que falta en el documento se marca con {falta: ...} («Falta agregar»).
Uso: python3 scripts/parse_ninos.py <archivo.docx>"""
import json, os, re, subprocess, sys
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
txt = subprocess.check_output(['pandoc', sys.argv[1], '-t', 'plain', '--wrap=none'], text=True)
lineas = [l.strip() for l in txt.split('\n')]
bloques = [l for l in lineas if l]                      # párrafos no vacíos

TITULO_NUM = re.compile(r'^(\d+)\. (.+)$')
def es_seccion(i):                                       # título corto, sin punto, seguido de un relato numerado o de texto
    l = bloques[i]
    return len(l) < 60 and not l.endswith(('.', '»', ':', ',')) and not TITULO_NUM.match(l) and not l.startswith('[')
tests = []; test = None; sec = None; dia = None; vistos = set()
def nuevo_test(nombre, id_):
    global test; test = dict(id=id_, cod='nin', nombre=nombre, orden=len(tests) + 1, semanas=[]); tests.append(test)
nuevo_test('Antiguo Testamento', 'nin-at')
def nueva_sec(nombre):
    global sec; sec = dict(n=len(test['semanas']) + 1, nombre=nombre, dias=[]); test['semanas'].append(sec)
def nuevo_dia(n, titulo, ref=None):
    global dia
    pref = 'at' if test['id'] == 'nin-at' else 'nt'
    dia = dict(id=f'nin-{pref}-{n:02d}' if n else f'nin-{pref}-x{len(sec["dias"]) + 1}', dia=f'Relato {n}' if n else 'Relato', etiqueta=titulo,
               items=[{'libro': 'cuento'}] + ([{'nota': ('' if ref.startswith('Evangelio') else 'Pasaje bíblico: ') + ref}] if ref else []))
    if ref: dia['resumen'] = ref
    sec['dias'].append(dia)
i = 0
while i < len(bloques):
    l = bloques[i]
    m = TITULO_NUM.match(l)
    if l.upper() == 'NUEVO TESTAMENTO': nuevo_test('Nuevo Testamento', 'nin-nt'); sec = None; i += 1; continue
    if m:
        n, t = int(m[1]), m[2]
        r = re.match(r'^(.*?)\s*\(([^)]*)\)$', t)
        titulo, ref = (r[1], r[2]) if r else (t, None)
        ref = {'Lc 21': 'Lc 2'}.get(ref, ref)             # errata del documento (Lc 21 → Lc 2)
        if ref and not re.search(r'\d', ref): ref = {'Mc': 'Evangelio de Marcos', 'Lc': 'Evangelio de Lucas', 'Jn': 'Evangelio de Juan', 'Jn y Lc': 'Evangelios de Juan y Lucas'}.get(ref, ref)
        if sec is None: nueva_sec('Relatos')
        nuevo_dia(n, titulo, ref)
    elif l.startswith('[Faltan páginas'):
        dia['items'].append({'falta': l.strip('[]').replace('Faltan páginas', 'páginas').strip(': ') or 'páginas'})
        dia['_faltan'] = l; dia['_marca'] = len(dia['items']) - 1
    elif es_seccion(i) and i + 1 < len(bloques):
        sig = bloques[i + 1]
        if TITULO_NUM.match(sig): nueva_sec(l)
        else: nueva_sec(l); nuevo_dia(0, l)                # sección con texto suelto («Continuación de la historia»)
    else:
        if l in vistos and len(l) > 60: i += 1; dia['_dup'] = dia.get('_dup', 0) + 1; continue     # párrafos repetidos por error en el documento
        vistos.add(l)
        dia['items'].append({'p': l})
    i += 1
# ---- huecos conocidos del documento ----
nt = tests[1]
def buscar(n):
    for w in nt['semanas']:
        for d in w['dias']:
            if d['id'] == f'nin-nt-{n:02d}': return w, d
w34, d34 = buscar(34)
cola34 = d34['items'][d34['_marca'] + 1:]                  # tras el aviso de páginas faltantes sigue el final de otro apartado (el 36)
d34['items'] = d34['items'][:d34['_marca']] + [{'falta': 'final del apartado 34 (el texto se corta en «Antes de…»)'}]
w, d = buscar(33)
w37, d37 = buscar(37)
sec_pasion = [x for x in nt['semanas'] if x['nombre'].startswith('Pasión')][0]
idx = sec_pasion['dias'].index(d34) + 1
sec_pasion['dias'].insert(idx, dict(id='nin-nt-35', dia='Relato 35', etiqueta='Apartado 35', resumen='Falta agregar', items=[{'falta': 'todo el apartado 35 (páginas que faltan en el documento)'}])); idx += 1
sec_pasion['dias'].insert(idx, dict(id='nin-nt-36', dia='Relato 36', etiqueta='Apartado 36 (fragmento)', resumen='Incompleto', items=[{'libro': 'cuento'}, {'falta': 'título y principio del apartado 36 (el documento solo trae el final: Jesús camino de la cruz)'}] + cola34))
# fin del documento: tras el relato 42 faltan páginas, y queda un fragmento suelto de Hechos 2
d42 = buscar(42)[1]
frag = [x for x in d42['items'] if 'p' in x]
for k, x in enumerate(frag):
    if x['p'].startswith('todo el pueblo de Israel: Dios ha hecho Señor'): corte = k; break
resto = frag[corte:]
d42['items'] = [x for x in d42['items'] if x not in resto and 'falta' not in x] + [{'falta': 'final del apartado 42 y apartados siguientes (páginas que faltan en el documento)'}]
d42_pos = [w for w in nt['semanas'] if d42 in w['dias']][0]
nt['semanas'].append(dict(n=len(nt['semanas']) + 1, nombre='Después de la resurrección (incompleto)', dias=[
    dict(id='nin-nt-43', dia='Relato 43', etiqueta='Pedro habla en Pentecostés (fragmento)', resumen='Incompleto · Hch 2', items=[
        {'libro': 'cuento'}, {'nota': 'Pasaje bíblico: Hch 2'}, {'falta': 'principio del relato y título (el documento solo trae el final del discurso de Pedro)'}] + resto),
    dict(id='nin-nt-44', dia='Relatos siguientes', etiqueta='Relatos siguientes', resumen='Falta agregar', items=[{'falta': 'los relatos que siguen (Hechos de los apóstoles y demás páginas que faltan en el documento)'}])]))
# Noé: el documento repite tres párrafos y falta la parte final del diluvio
w4, d4 = [(w, d) for w in tests[0]['semanas'] for d in w['dias'] if d['id'] == 'nin-at-04'][0]
d4['items'].append({'falta': 'resto del relato del diluvio (la lluvia, la paloma, el arca en tierra y el arco iris: el documento repite tres párrafos y se corta)'})
for t in tests:
    for w in t['semanas']:
        for d in w['dias']:
            d.pop('_dup', None); d.pop('_faltan', None); d.pop('_marca', None)
            if not any('p' in x for x in d['items']): d['items'] = [x for x in d['items'] if x.get('libro') != 'cuento']
            if d['items'] and not any('p' in x for x in d['items']) and 'resumen' not in d: d['resumen'] = 'Falta agregar'
json.dump(dict(id='ninos', tiempos=tests), open(os.path.join(RAIZ, 'data', 'plan-ninos.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
nd = sum(len(w['dias']) for t in tests for w in t['semanas'])
print(nd, 'días;', sum(1 for t in tests for w in t['semanas'] for d in w['dias'] for x in d['items'] if 'falta' in x), 'marcas «falta agregar»')
for t in tests:
    print(t['nombre'], [(w['nombre'], len(w['dias'])) for w in t['semanas']])
