#!/usr/bin/env python3
"""
parse_plan.py — Convierte los PDF del "Plan de Lectura Integral de la Biblia en un Año"
(Comunidades Sacerdotales de San Juan) en JSON por tiempo litúrgico.

Uso:
    python3 scripts/parse_plan.py RUTA_A_LOS_PDF  [--salida data]

Espera encontrar en RUTA_A_LOS_PDF los archivos 01_Adviento.pdf, 02_Navidad.pdf, 03_Cuaresma.pdf,
04_Pascua.pdf, 05a_Tiempo_Ordinario*.pdf, 05b_Tiempo_Ordinario*.pdf (05c es idéntico a 05a y se ignora).
Requiere: pip install pdfplumber

Estrategia: se leen las palabras con sus coordenadas y se clasifican por columna
(SEMANA | DÍA | LIBRO | capítulo | versículos | ÍNDICE), lo que es mucho más fiable que el texto plano.
"""
import argparse, glob, json, os, re, sys, unicodedata
import pdfplumber

# ---------------------------------------------------------------- columnas (x0 en puntos, página A4 apaisada)
S_MAX, D_MAX, L_MAX, C_MAX, V_MAX = 150, 187, 316, 341, 395
TITLE_X = 436            # los títulos de pericopa empiezan en x≈440; las secciones en x≈400-435
DAYS = ['DOM', 'LUN', 'MAR', 'MIÉ', 'JUE', 'VIE', 'SÁB']

# ---------------------------------------------------------------- libros
# id -> (nombre, patrón sobre el texto de la columna LIBRO normalizado en mayúsculas)
LIBROS = [
    ('gn', 'Génesis', r'GENESIS'), ('ex', 'Éxodo', r'EXODO'), ('lv', 'Levítico', r'LEVITICO'),
    ('nm', 'Números', r'NUMEROS'), ('dt', 'Deuteronomio', r'DEUTERONOMIO'),
    ('jos', 'Josué', r'JOSUE'), ('jue', 'Jueces', r'JUECES'), ('rt', 'Rut', r'RUT'),
    ('1sm', '1 Samuel', r'(1|I) ?SAMUEL'), ('2sm', '2 Samuel', r'(2|II) ?SAMUEL'),
    ('1re', '1 Reyes', r'(1|I) ?REYES'), ('2re', '2 Reyes', r'(2|II) ?REYES'),
    ('1cro', '1 Crónicas', r'(1|I) ?CRONICAS'), ('2cro', '2 Crónicas', r'(2|II) ?CRONICAS'),
    ('esd', 'Esdras', r'ESDRAS'), ('ne', 'Nehemías', r'NEHEMIAS'), ('tb', 'Tobías', r'TOBIAS'),
    ('est', 'Ester', r'ESTER'), ('1mac', '1 Macabeos', r'(1|I) ?MACABEOS'),
    ('job', 'Job', r'JOB'), ('prov', 'Proverbios', r'PROVERBIOS'), ('ecl', 'Eclesiastés', r'ECLESIASTES'),
    ('cant', 'Cantar de los Cantares', r'CANTAR DE LOS CANTARES'), ('sab', 'Sabiduría', r'SABIDURIA'),
    ('sir', 'Eclesiástico (Sirácida)', r'ECLESIASTICO'),
    ('is', 'Isaías', r'ISAIAS'), ('jer', 'Jeremías', r'JEREMIAS'), ('lam', 'Lamentaciones', r'LAMENTACIONES'),
    ('bar', 'Baruc', r'BARUC'), ('zac', 'Zacarías', r'ZACARIAS'), ('mal', 'Malaquías', r'MALAQUIAS'),
    ('mc', 'Marcos', r'MARCOS'), ('lc', 'Lucas', r'LUCAS'), ('hch', 'Hechos de los Apóstoles', r'HECHOS'),
    ('rom', 'Romanos', r'ROMANOS'), ('1cor', '1 Corintios', r'(1|I) ?CORINTIOS'),
    ('2cor', '2 Corintios', r'(2|II) ?CORINTIOS'), ('gal', 'Gálatas', r'GALATAS'),
    ('ef', 'Efesios', r'EFESIOS'), ('flp', 'Filipenses', r'FILIPENSES'),
    ('1tes', '1 Tesalonicenses', r'(1|I) ?TESALONICENSES'), ('2tes', '2 Tesalonicenses', r'(2|II) ?TESALONICENSES'),
    ('1tim', '1 Timoteo', r'(1|I) ?TIMOTEO'), ('2tim', '2 Timoteo', r'(2|II) ?TIMOTEO'),
    ('tit', 'Tito', r'TITO'), ('flm', 'Filemón', r'FILEMON'), ('heb', 'Hebreos', r'HEBREOS'),
    ('sant', 'Santiago', r'SANTIAGO'), ('1pe', '1 Pedro', r'(1|I) ?PEDRO'), ('2pe', '2 Pedro', r'(2|II) ?PEDRO'),
    ('1jn', '1 Juan', r'(1|I) ?JUAN'), ('2jn', '2 Juan', r'II ?JUAN'), ('3jn', '3 Juan', r'III ?JUAN'),
    ('jds', 'Judas', r'JUDAS'), ('ap', 'Apocalipsis', r'APOCALIPSIS'),
]
# "CARTA DE JEREMÍAS" es Baruc 6 en la numeración de la Nova Vulgata / Vatican.va
CARTA_JER = 'CARTA DE JEREMIAS'


def sin_acentos(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def detectar_libro(texto):
    """Devuelve (id, nombre, extra) si el texto de la columna LIBRO empieza por un libro bíblico."""
    t = sin_acentos(texto).upper().strip()
    t = re.sub(r'(?<=[A-Z\)])\d$', '', t)          # nota al pie pegada: "I PEDRO1", "APOCALIPSIS3"
    if t.startswith(CARTA_JER):
        return 'bar', 'Baruc', {'cap_fijo': 6, 'nota': 'Carta de Jeremías'}
    # orden: patrones más largos primero ("III JUAN" antes de "I JUAN"; "2 SAMUEL" antes que "2 ...")
    for id_, nombre, pat in sorted(LIBROS, key=lambda x: -len(x[2])):
        if re.match(r'^(' + pat + r')\b', t):
            if id_ == '1jn' and re.match(r'^III? ?JUAN', t):
                continue
            return id_, nombre, {}
    return None


# ---------------------------------------------------------------- lectura de filas
def page_rows(page, ytol=3.0):
    ws = page.extract_words(x_tolerance=1.5, y_tolerance=2)
    ws.sort(key=lambda w: (w['top'], w['x0']))
    rows = []
    for w in ws:
        if rows and abs(rows[-1]['top'] - w['top']) <= ytol:
            rows[-1]['w'].append(w)
        else:
            rows.append({'top': w['top'], 'w': [w]})
    for r in rows:
        r['w'].sort(key=lambda w: w['x0'])
    return rows


def columnas(r):
    c = {'S': [], 'D': [], 'L': [], 'C': [], 'V': [], 'I': []}
    for w in r['w']:
        x = w['x0']
        k = 'S' if x < S_MAX else 'D' if x < D_MAX else 'L' if x < L_MAX else 'C' if x < C_MAX else 'V' if x < V_MAX else 'I'
        c[k].append(w)
    return c


def txt(ws):
    return ' '.join(w['text'] for w in ws).strip()


def es_pie_de_pagina(c):
    if any(w['text'] not in DAYS for w in c['D']):
        return True
    if any(re.match(r'^[a-záéíóúñ]{2,}', w['text']) for w in c['C']):
        return True
    return False


def filas_del_documento(pdf_path):
    pdf = pdfplumber.open(pdf_path)
    out = []
    for page in pdf.pages:
        rows = page_rows(page)
        h = next(i for i, r in enumerate(rows) if any(w['text'] == 'SEMANA' for w in r['w']))
        for r in rows[h + 1:]:
            c = columnas(r)
            if es_pie_de_pagina(c):
                continue
            out.append((r, c))
    return out


# ---------------------------------------------------------------- referencias
TOKEN_REF = re.compile(r'^(?=.*\d)[0-9a-z:;,\-–—]+$|^[–—-]$')


def separar_ref_y_titulo(ws):
    """ws: palabras de C+V+I (x>=316). Devuelve (texto_ref, texto_titulo)."""
    ref, i = [], 0
    while i < len(ws):
        w = ws[i]
        if w['x0'] >= TITLE_X and ref and not TOKEN_REF.match(w['text']):
            break
        if TOKEN_REF.match(w['text']) and w['x0'] < TITLE_X + 20:
            ref.append(w['text'])
            i += 1
            continue
        break
    # no aceptar una "referencia" formada solo por guiones
    if not any(re.search(r'\d', t) for t in ref):
        return '', txt(ws)
    return ' '.join(ref), txt(ws[i:])


SEG = re.compile(r'^(?:(\d+)[a-z]*:)?(\d+[a-z]{0,2})(?:-(?:(\d+)[a-z]*:)?(\d+[a-z]{0,2}))?$')


def num(v):
    return int(re.match(r'\d+', v).group())


def parse_ref(raw, cap_actual):
    """Convierte el texto de una celda de perícopa en una lista de rangos canónicos 'c:v-c:v'.
    Devuelve (lista_de_rangos, capitulo_final, aviso)."""
    t = raw.replace('–', '-').replace('—', '-')
    t = re.sub(r'^(\d+)\s+(\d+)$', r'\1-\2', t.strip())      # "25 31" (guion perdido)
    t = re.sub(r'\s+', '', t)
    out, aviso = [], None
    cap = cap_actual
    for seg in [s for s in t.split(';') if s]:
        m = SEG.match(seg)
        if not m:
            return [], cap, f'no se entiende la referencia "{raw}"'
        c1, v1, c2, v2 = m.groups()
        c1 = int(c1) if c1 else None
        c2 = int(c2) if c2 else None
        if c1 is None and c2 is not None:
            # "12-13:19": el primer número es un capítulo completo
            c1, v1 = num(v1), '1'
        if c1 is None:
            c1 = cap
            if c1 is None:
                c1 = 0       # prólogo (p. ej. Sirácida, prólogo del traductor)
        if v2 is None:
            c2, v2 = c1, None
        else:
            if c2 is None:
                if num(v2) < num(v1):                     # "4: 17-1" => 3:17 - 4:1
                    c2 = c1
                    c1 = c1 - 1
                    aviso = 'cruza capítulo (inferido)'
                else:
                    c2 = c1
        if v2 is None:
            out.append(f'{c1}:{v1}')
        elif c1 == c2:
            out.append(f'{c1}:{v1}-{v2}')
        else:
            out.append(f'{c1}:{v1}-{c2}:{v2}')
        cap = c2 if v2 is not None else c1
    return out, cap, aviso


# correcciones puntuales: (libro, texto_ref_crudo, titulo_empieza_por) -> lista de (rango, titulo)
CORRECCIONES = {
    ('gn', '1 – 2 4a', 'Relato de la Creación'): [('1:1-2:4a', 'Relato de la Creación')],
    # Job: capítulos completos
    ('job', '4 – 5', 'Primer discurso de Elifaz'): [('4:1-5:*', None)],
    ('job', '6 – 7', 'Respuesta de Job'): [('6:1-7:*', None)],
    ('job', '9 – 10', 'Respuesta de Job'): [('9:1-10:*', None)],
    ('job', '12 – 13:19', 'Respuesta de Job'): [('12:1-13:19', None)],
    ('job', '16–17', 'Respuesta de Job'): [('16:1-17:*', None)],
    ('job', '23 – 24:1 – 25', 'Respuesta de Job'): [('23:1-24:25', None)],
    ('job', '36–37', 'Cuarto discurso de Elihú'): [('36:1-37:*', None)],
    ('sir', '1 – 35', 'Prólogo'): [('0:1-35', None)],
    ('bar', '1 – 72', ''): [('6:1-72', 'Carta de Jeremías')],
}


# ---------------------------------------------------------------- análisis de un documento
def es_seccion(t):
    letras = [ch for ch in t if ch.isalpha()]
    if not letras:
        return False
    if re.match(r'^(?:[IVX]+\s*[–-]|\d+\s*\.)', t):
        return True
    ups = sum(1 for ch in letras if ch.isupper())
    return len(letras) > 6 and ups / len(letras) > 0.75


class Doc:
    def __init__(self, nombre):
        self.nombre = nombre
        self.semanas = []
        self.avisos = []

    @property
    def semana(self):
        return self.semanas[-1]

    def nueva_semana(self, etiqueta=''):
        self.semanas.append({'etiqueta': etiqueta, 'dias': []})

    def nuevo_dia(self, dia, especial=None):
        if not self.semanas:
            self.nueva_semana()
        self.semana['dias'].append({'dia': dia, 'especial': especial, 'items': []})

    @property
    def dia(self):
        return self.semana['dias'][-1]


def analizar(pdf_path, nombre):
    doc = Doc(nombre)
    libro = None              # (id, nombre, extra)
    cap = None
    libro_marcado_en_dia = None
    filas = filas_del_documento(pdf_path)

    def asegurar_libro_en_dia():
        nonlocal libro_marcado_en_dia
        if libro is None:
            return
        if libro_marcado_en_dia is not doc.dia or doc.dia['items'] == [] or \
                not any(it.get('libro') == libro[0] for it in doc.dia['items']):
            doc.dia['items'].append({'libro': libro[0]})
            libro_marcado_en_dia = doc.dia

    for r, c in filas:
        s_txt, d_txt = txt(c['S']), txt(c['D'])
        l_txt = txt(c['L'])
        # --- fecha especial (24/25 de diciembre)
        m = re.match(r'^(\d{1,2}) de (\w+)', s_txt)
        if m:
            doc.nueva_semana('especial')
            doc.nuevo_dia('', especial=f'{int(m.group(1)):02d}-{m.group(2)[:3]}')
            cap = None
        # --- día de la semana
        if d_txt in DAYS:
            if d_txt == 'DOM' or not doc.semanas:
                doc.nueva_semana(s_txt)
            elif doc.semana['etiqueta'] == 'especial':
                doc.nueva_semana(s_txt)
            elif s_txt and not doc.semana['etiqueta']:
                doc.semana['etiqueta'] = s_txt
            doc.nuevo_dia(d_txt)
        elif s_txt and doc.semanas and not m:
            if not doc.semana['etiqueta'] and not doc.semana['dias']:
                doc.semana['etiqueta'] = s_txt
            elif doc.semana['dias'] and doc.semana['dias'][-1]['items'] == [] and not doc.semana['etiqueta']:
                doc.semana['etiqueta'] = s_txt
        if not doc.semanas or not doc.semana['dias']:
            continue
        # --- columna LIBRO
        l_ref = ''
        if c['L'] and re.match(r'^\d+[a-z]?:\d', c['L'][-1]['text']):
            l_ref = c['L'][-1]['text']                      # token de referencia que cae en la columna LIBRO
            l_txt = txt(c['L'][:-1])
        libro_info = detectar_libro(l_txt) if l_txt else None
        resto_l = ''
        if libro_info:
            libro = libro_info
            cap = libro_info[2].get('cap_fijo')
            if libro_info[2].get('nota'):
                doc.dia['items'].append({'nota': libro_info[2]['nota']})
            asegurar_libro_en_dia()
        elif l_txt:
            resto_l = l_txt
        derecha = c['C'] + c['V'] + c['I']
        if l_ref:
            derecha = [{'text': l_ref, 'x0': 0}] + derecha
        ref_txt, titulo = separar_ref_y_titulo(derecha) if derecha else ('', '')
        if not ref_txt and derecha and not resto_l:
            titulo = txt(derecha)
        # --- filas sin referencia: secciones y notas
        if not ref_txt:
            partes = ' '.join(x for x in (resto_l, titulo) if x).strip()
            if not partes:
                continue
            if re.match(r'^(Primera|Segunda|Tercera) Parte del Libro', partes) or es_seccion(partes) and not resto_l.startswith(('SAN ', 'PREG')):
                doc.dia['items'].append({'sec': partes})
            elif resto_l and es_seccion(resto_l) and not libro_info:
                doc.dia['items'].append({'nota': (resto_l + (' — ' + titulo if titulo else '')).strip()})
            else:
                doc.dia['items'].append({'nota': partes})
            continue
        # --- fila con referencia
        asegurar_libro_en_dia()
        clave = (libro[0] if libro else None, ref_txt, '')
        corr = None
        for (b, rr, tt), v in CORRECCIONES.items():
            if b == clave[0] and rr == ref_txt and titulo.startswith(tt):
                corr = v
        if corr:
            for rango, t in corr:
                doc.dia['items'].append({'r': rango, 't': t if t is not None else titulo})
            m2 = re.search(r'(\d+)(?::[^-]*)?$', corr[-1][0].split('-')[-1])
            cap = int(corr[-1][0].split('-')[-1].split(':')[0]) if ':' in corr[-1][0].split('-')[-1] else cap
            continue
        rangos, cap, aviso = parse_ref(ref_txt, cap)
        if not rangos:
            doc.avisos.append(f'{nombre}: {aviso} (título: {titulo})')
            continue
        if aviso and 'inferido' in aviso:
            doc.avisos.append(f'{nombre}: {libro and libro[1]} {ref_txt!r} -> {rangos} ({aviso})')
        doc.dia['items'].append({'r': ';'.join(rangos), 't': titulo})
    return doc


# ---------------------------------------------------------------- validación de continuidad
def pos(r):
    """(cap, verso) numéricos de inicio/fin de un rango canónico."""
    a, _, b = r.partition('-')
    ca, va = a.split(':')
    if b:
        if ':' in b:
            cb, vb = b.split(':')
        else:
            cb, vb = ca, b
    else:
        cb, vb = ca, va
    return int(ca), va, int(cb), vb


def validar(doc):
    """Recorre las perícopas en orden y avisa de saltos/solapamientos dentro de un mismo libro."""
    avisos = []
    ultimo = {}
    for si, sem in enumerate(doc.semanas):
        for d in sem['dias']:
            lib = None
            for it in d['items']:
                if 'libro' in it:
                    lib = it['libro']
                if 'r' not in it:
                    continue
                ca, va, cb, vb = pos(it['r'].split(';')[0])
                prev = ultimo.get(lib)
                if prev:
                    pc, pv = prev
                    if vb != '*' and ca == pc and va.isdigit() and pv.isdigit() and int(va) not in (int(pv) + 1, int(pv)):
                        avisos.append(f'{doc.nombre} sem{si + 1} {d["dia"]}: {lib} salto {pc}:{pv} -> {it["r"]} ({it["t"][:40]})')
                    elif ca != pc and not (ca == pc + 1 and va.startswith('1') and va == '1') and ca > pc:
                        avisos.append(f'{doc.nombre} sem{si + 1} {d["dia"]}: {lib} cambia de capítulo {pc}:{pv} -> {it["r"]} ({it["t"][:40]})')
                    elif ca < pc:
                        avisos.append(f'{doc.nombre} sem{si + 1} {d["dia"]}: {lib} retrocede {pc}:{pv} -> {it["r"]} ({it["t"][:40]})')
                ultimo[lib] = (cb, re.match(r'\d+|\*', vb).group())
    return avisos


# ---------------------------------------------------------------- correcciones de erratas del PDF
# (libro, rango calculado, el título empieza por) -> (rango corregido, explicación)
FIXES = {
    ('is', '24:1-16a', 'La salvación de un resto'): ('24:13-16a', 'Errata del PDF: decía "1 – 16a"; la continuidad (24:7-12 → 24:16b-23) indica 13-16a.'),
    ('gn', '37:1-25a', 'José atacado'): ('37:12-25a', 'Errata del PDF: decía "1 – 25a"; continúa 37:2b-11.'),
    ('jer', '3:20-4:13', 'El retorno de Israel'): ('3:19-4:13', 'Errata probable del PDF: decía "20"; la lectura anterior termina en 3:18.'),
    ('lv', '8:20-36', 'La aspersión'): ('8:30-36', 'Errata del PDF: decía "20 – 36"; la lectura anterior llega a 8:29.'),
    ('nm', '26:19-51', 'El segundo censo'): ('25:19-26:51', 'Errata del PDF: el capítulo está desplazado; la lectura anterior termina en 25:18.'),
    ('gal', '0:19-1:17', 'La elección de Pablo'): ('1:10-17', 'Errata del PDF: decía "19 – 17"; sigue a 1:6-9.'),
    ('2cro', '19:31-20:1', 'Fin del reinado de Josafat'): ('20:31-21:1', 'Errata del PDF: decía "31 – 1" (20:31–21:1).'),
    ('job', '33:6-33', 'Primer discurso de Elihú'): ('32:6-33:33', 'Errata del PDF: decía "33: 6 – 33"; el discurso empieza en 32:6.'),
    ('job', '41:25-26', 'Leviatán'): ('40:25-41:26', 'El PDF imprime "41: 25 – 26"; sigue a 40:24.'),
}
# lecturas sin título que se fusionan con la siguiente: (libro, primer rango) -> rangos que se absorben
FUSIONES = [
    # Jeremías 46:1 no tiene título propio en el PDF; se une a 46:2-12
    dict(libro='jer', primero='46:1', siguientes=1, resultado='46:1-12', nota='46:1 no tiene título propio en el PDF; se une a 46:2-12.'),
    # Jeremías 42-43: tres celdas "42a / 43a / 42b / 43b" que forman una sola lectura (orden del PDF)
    dict(libro='jer', primero='42:7-18', siguientes=0, resultado=None, nota=None),
    dict(libro='jer', primero='43:1-3', siguientes=2, resultado='43:1-3;42:19-22;43:4-7',
         nota='Jr 42-43: el PDF numera 42a/43a/42b/43b; se agrupan en una sola lectura en el orden impreso.'),
]


def aplicar_fixes(doc, log):
    for sem in doc.semanas:
        for d in sem['dias']:
            lib = None
            nuevos, i = [], 0
            items = d['items']
            # 1. fixes puntuales
            for it in items:
                if 'libro' in it:
                    lib = it['libro']
                if 'r' in it:
                    for (b, rg, tit), (nuevo, why) in FIXES.items():
                        if b == lib and it['r'] == rg and it['t'].startswith(tit):
                            log.append({'libro': lib, 'antes': it['r'], 'despues': nuevo, 'motivo': why})
                            it['r'] = nuevo
            # 2. fusiones
            i = 0
            lib = None
            while i < len(items):
                it = items[i]
                if 'libro' in it:
                    lib = it['libro']
                fus = None
                if 'r' in it:
                    fus = next((f for f in FUSIONES if f['libro'] == lib and f['primero'] == it['r'] and f['resultado']), None)
                if fus:
                    grupo = [it] + [x for x in items[i + 1:i + 1 + fus['siguientes']]]
                    if len(grupo) == fus['siguientes'] + 1 and all('r' in g for g in grupo):
                        titulo = next((g['t'] for g in reversed(grupo) if g['t']), '')
                        nuevos.append({'r': fus['resultado'], 't': titulo})
                        log.append({'libro': lib, 'antes': ' + '.join(g['r'] for g in grupo), 'despues': fus['resultado'], 'motivo': fus['nota']})
                        i += fus['siguientes'] + 1
                        continue
                nuevos.append(it)
                i += 1
            d['items'] = nuevos


# ---------------------------------------------------------------- construcción de los JSON finales
ORDINALES = {1: '1.ª', 2: '2.ª', 3: '3.ª', 4: '4.ª', 5: '5.ª', 6: '6.ª', 7: '7.ª'}


def id_dia(cod, n, dia):
    d = sin_acentos(dia).lower()
    return f'{cod}-{n}-{d}'


def dia_json(cod, n, d, etiqueta=None):
    out = {'id': id_dia(cod, n, d['dia']) if d['dia'] else f'{cod}-{d["especial"].replace("-", "")}', 'dia': d['dia'] or ''}
    if d.get('especial'):
        out['fecha'] = d['especial']          # "24-dic", "25-dic"
    if etiqueta:
        out['etiqueta'] = etiqueta
    out['items'] = d['items']
    return out


def construir(docs):
    T = []

    def semana(cod, n, nombre, dias, extra=None):
        w = {'n': n, 'nombre': nombre, 'dias': [dia_json(cod, n, d) for d in dias]}
        if extra:
            w.update(extra)
        return w

    # --- Adviento
    d01 = docs['01'].semanas
    sem = [semana('adv', i + 1, f'{ORDINALES[i + 1]} semana de Adviento', d01[i]['dias']) for i in range(4)]
    sem.append(semana('adv', 5, 'Vigilia de Navidad (24 de diciembre)', d01[4]['dias']))
    T.append(dict(id='adviento', cod='adv', nombre='Adviento', orden=1, semanas=sem))

    # --- Navidad
    d02 = docs['02'].semanas
    et = ['Ester (1/4)', 'Ester (2/4)', 'Ester (3/4)', 'Ester (4/4)']
    dias = [dia_json('nav', 1, d02[0]['dias'][0], 'Natividad del Señor')]
    for k, d in enumerate(d02[1]['dias']):
        dd = dia_json('nav', 1, d, et[k])
        dd['id'] = f'nav-ester-{k + 1}'
        dd['dia'] = ''
        dias.append(dd)
    dias[0]['id'] = 'nav-25dic'
    T.append(dict(id='navidad', cod='nav', nombre='Navidad', orden=2,
                  semanas=[{'n': 1, 'nombre': 'Navidad', 'dias': dias}]))

    # --- Septuagésima / Cuaresma / Semana Santa (doc 03: 9 semanas)
    d03 = docs['03'].semanas
    nom_sep = ['Septuagésima', 'Sexagésima', 'Quincuagésima']
    T.append(dict(id='septuagesima', cod='sep', nombre='Septuagésima', orden=3,
                  semanas=[semana('sep', i + 1, nom_sep[i], d03[i]['dias']) for i in range(3)]))
    nom_cua = ['1.ª semana de Cuaresma', '2.ª semana de Cuaresma', '3.ª semana de Cuaresma',
               '4.ª semana de Cuaresma (Laetare)', '5.ª semana de Cuaresma (1.ª de Pasión)', 'Semana Santa']
    T.append(dict(id='cuaresma', cod='cua', nombre='Cuaresma y Semana Santa', orden=4,
                  semanas=[semana('cua', i + 1, nom_cua[i], d03[3 + i]['dias']) for i in range(6)]))

    # --- Pascua (doc 04: 7 semanas + domingo de Pentecostés)
    d04 = docs['04'].semanas
    nom_pas = ['Octava de Pascua', '2.ª semana de Pascua (Divina Misericordia)', '3.ª semana de Pascua',
               '4.ª semana de Pascua', '5.ª semana de Pascua', '6.ª semana de Pascua (Ascensión)', '7.ª semana de Pascua']
    T.append(dict(id='pascua', cod='pas', nombre='Pascua', orden=5,
                  semanas=[semana('pas', i + 1, nom_pas[i], d04[i]['dias']) for i in range(7)]))

    # --- Pentecostés (domingo del doc 04 + doc 05b)
    d05b = docs['05b'].semanas
    octava = d04[7]['dias'] + d05b[0]['dias']
    T.append(dict(id='pentecostes', cod='pen', nombre='Pentecostés y Trinidad', orden=6,
                  semanas=[semana('pen', 1, 'Octava de Pentecostés', octava),
                           semana('pen', 2, 'Semana de la Santísima Trinidad', d05b[1]['dias'])]))

    # --- Tiempo Ordinario (05a; 05c es idéntico)
    d05a = docs['05a'].semanas
    ultimo = d05a[-1]['dias'][-1]
    if ultimo['items'] and ultimo['items'][-1].get('nota', '').startswith('Comentario general a las Colecciones Proféticas'):
        nota = ultimo['items'].pop()
        d05a[-1]['dias'].append({'dia': 'JUE', 'especial': None, 'items': [nota]})
    semanas = []
    for i, w in enumerate(d05a):
        semanas.append(semana('ord', i + 1, f'Semana {i + 1} del Tiempo Ordinario', w['dias']))
    T.append(dict(id='ordinario', cod='ord', nombre='Tiempo Ordinario', orden=7, semanas=semanas))
    return T


def estadisticas(T):
    for t in T:
        dias = [d for w in t['semanas'] for d in w['dias']]
        per = sum(1 for d in dias for it in d['items'] if 'r' in it)
        print(f"{t['id']:13s} semanas={len(t['semanas']):2d} días={len(dias):3d} perícopas={per}")


def libros_usados(T):
    return sorted({it['libro'] for t in T for w in t['semanas'] for d in w['dias'] for it in d['items'] if 'libro' in it})


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('pdfs')
    ap.add_argument('--salida', default='data')
    a = ap.parse_args()

    def buscar(pat):
        r = sorted(glob.glob(os.path.join(a.pdfs, pat)))
        if not r:
            sys.exit(f'No encuentro {pat} en {a.pdfs}')
        return r[0]

    docs = {
        '01': analizar(buscar('*01_Adviento.pdf'), '01'),
        '02': analizar(buscar('*02_Navidad.pdf'), '02'),
        '03': analizar(buscar('*03_Cuaresma.pdf'), '03'),
        '04': analizar(buscar('*04_Pascua.pdf'), '04'),
        '05a': analizar(buscar('*05a_*.pdf'), '05a'),
        '05b': analizar(buscar('*05b_*.pdf'), '05b'),
    }
    log = []
    for d in docs.values():
        aplicar_fixes(d, log)
    todos = []
    for k, d in docs.items():
        print(k, 'semanas:', len(d.semanas), [len(s['dias']) for s in d.semanas])
        for av in d.avisos + validar(d):
            print('  !', av)
    T = construir(docs)
    estadisticas(T)
    os.makedirs(os.path.join(a.salida, 'plan'), exist_ok=True)
    manifiesto = []
    for t in T:
        fn = f"{t['orden']:02d}-{t['id']}.json"
        json.dump(t, open(os.path.join(a.salida, 'plan', fn), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        manifiesto.append({'id': t['id'], 'cod': t['cod'], 'nombre': t['nombre'], 'archivo': f'plan/{fn}'})
    json.dump({'version': 1, 'tiempos': manifiesto, 'libros': libros_usados(T)},
              open(os.path.join(a.salida, 'indice.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(log, open(os.path.join(a.salida, 'correcciones.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('correcciones aplicadas:', len(log))
