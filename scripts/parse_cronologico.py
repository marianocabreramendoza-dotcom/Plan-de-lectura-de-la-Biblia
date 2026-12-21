#!/usr/bin/env python3
"""PDF «Plan anual de lectura cronológica de la Biblia» → data/plan-cronologico.json (por fecha: cro-MMDD)."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comun_planes as C
pdf = sys.argv[1]
txt = subprocess.check_output(['pdftotext', '-layout', pdf, '-'], text=True)
MES = {m: i + 1 for i, m in enumerate('ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC'.split())}
DIAS_MES = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
# Erratas evidentes del PDF (se aplican al texto de la línea antes de interpretarla)
FIX = [('Job 32-24', 'Job 32-34'), ('Samo 116', 'Salmo 116'), ('Salmo78:1-72', 'Salmo 78:1-72'), ('Salmo 50 1-23', 'Salmo 50:1-23'),
       ('1 Reyes 1:1:27', '1 Reyes 1:1-27'), ('2 Samuel 12:26:31', '2 Samuel 12:26-31'), ('2Corintios 11:16-13-14', '2 Corintios 11:16-13:14'),
       ('Apocalipsis 6:1-10-11', 'Apocalipsis 6:1-10:11'), ('2 Crónicas 14-1b-7', '2 Crónicas 14:1b-7'), ('Génesis 10:1-5', 'Génesis 10:1-5'),
       ('Salmos 127:1-5', 'Salmo 127:1-5'), ('Salmos 9:1-20', 'Salmo 9:1-20'), ('Josué 19:32-21:45', 'Josué 19:32-21:45'),
       ('Levítico1-4', 'Levítico 1-4'), ('Levítico5-7', 'Levítico 5-7'), ('Levítico8-10', 'Levítico 8-10'), ('Números1-2', 'Números 1-2'),
       ('Números7', 'Números 7'), ('Números8-10', 'Números 8-10'), ('Deuteronomio 15-18', 'Deuteronomio 15-18'),
       ('1 Reyes 15:33-34; 15:16; 15:32; 15:17:22', '1 Reyes 15:33-34; 15:16; 15:17-22'),
       ('1 Crónicas 29:63-30', '1 Crónicas 29:26-30'), ('2 Juan 1-14', '3 Juan 1-14'), ('Génesis 25:5-6', 'Génesis 25:5-6'),
       ('Proverbios 19.1-21:31', 'Proverbios 19:1-21:31'), ('1 Reyes 15:9:11', '1 Reyes 15:9-11'), ('1 Reyes 9:15-16; 20-23', '1 Reyes 9:15-16; 9:20-23'),
       ('2 Crónicas 16:1-21', '2 Crónicas 26:1-23'),
       # numeración protestante del PDF → numeración del texto de Vatican.va
       ('Joel 1:1-2:32', 'Joel 1-3'), ('Joel 3:1-21', 'Joel 4'), ('Malaquías 1:1-4:6', 'Malaquías 1-3'),
       ('Nehemías 7:73b-9:37', 'Nehemías 8:1-9:37'), ('Nehemías 9:38-11:36', 'Nehemías 10:1-11:36')]
filas = []   # (num, mes, dia, [líneas])
for raw in txt.splitlines():
    s = re.sub(r'\s+', ' ', raw.replace('\xa0', ' ').replace('\x0c', '')).strip()
    if not s or s.startswith(('Plan anual', 'de lectura cronológica', 'NB:', '✔', '#')) or re.fullmatch(r'\d+', s): continue
    m = re.match(r'^(\d{3})\s+([A-Z]{3})\s*(\d{2})\s+(.*)$', s)
    if m:
        filas.append([int(m[1]), MES[m[2]], int(m[3]), [m[4].strip()]])
    elif filas:
        filas[-1][3].append(s)
dias, problemas, vistos = [], [], set()
for n, mes, dia, lineas in filas:
    # el # manda: día n del año
    acum = 0; mm = 1
    while n > acum + DIAS_MES[mm - 1]: acum += DIAS_MES[mm - 1]; mm += 1
    dd = n - acum
    items = []
    for ln in lineas:
        for a, b in FIX:
            if a in ln: ln = None if b is None else ln.replace(a, b)
            if ln is None: break
        if ln is None: continue
        ln = re.sub(r'\s+', ' ', ln)
        if re.fullmatch(r'[\d:;,\- ]+', ln) and items:                      # continuación de la línea anterior
            lib0 = items[-1][0]
            try: items[-1] = (lib0, items[-1][1] + ';' + C.ajustar(lib0, C.a_ref(lib0, ln.strip(' ;,').replace(',', ';'))))
            except Exception as e: problemas.append((n, ln, repr(e)))
            continue
        m = re.match(r'^((?:[123] ?)?[A-Za-zÁÉÍÓÚáéíóúñÑ]+(?: (?:de|los|las|del))*(?: [A-Za-zÁÉÍÓÚáéíóúñ]+)*?)\s*(\d.*)$', ln)
        if not m: problemas.append((n, ln, 'sin libro')); continue
        try: lib = C.libro_id(m[1].strip()); ref = C.ajustar(lib, C.a_ref(lib, m[2].strip(' ;')))
        except Exception as e: problemas.append((n, ln, repr(e))); continue
        err = C.verificar(lib, ref)
        if err: problemas.append((n, ln, err))
        items.append((lib, ref))
    dias.append(dict(n=n, mes=mm, dia=dd, items=items))
assert [d['n'] for d in dias] == list(range(1, 366)), 'faltan o sobran días'
# estructura tiempos/semanas/días (mes → semanas de 7 días)
NOM = 'Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre'.split()
tiempos = []
for mi in range(12):
    ds = [d for d in dias if d['mes'] == mi + 1]
    semanas = []
    for k in range(0, len(ds), 7):
        bloque = ds[k:k + 7]
        semanas.append(dict(n=k // 7 + 1, nombre=f'{bloque[0]["dia"]}–{bloque[-1]["dia"]} de {NOM[mi].lower()}', dias=[
            dict(id=f'cro-{d["mes"]:02d}{d["dia"]:02d}', dia='', fecha=f'{d["dia"]}-{d["mes"]}', etiqueta=f'{d["dia"]} de {NOM[mi].lower()}',
                 items=[x for lib, ref in d['items'] for x in ({'libro': lib}, {'r': ref})] if False else
                 sum(([{'libro': lib}, {'r': ref}] for lib, ref in d['items']), []))
            for d in bloque]))
    tiempos.append(dict(id=f'cro-{mi + 1:02d}', cod='cro', nombre=NOM[mi], orden=mi + 1, semanas=semanas))
json.dump(dict(id='cronologico', tiempos=tiempos), open(os.path.join(C.RAIZ, 'data', 'plan-cronologico.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(dias), 'días;', len(problemas), 'problemas')
for p in problemas: print(' ', p)
