#!/usr/bin/env python3
"""
descargar_biblia.py — Descarga el texto bíblico de Vatican.va ("El libro del Pueblo de Dios",
https://www.vatican.va/archive/ESL0506/) y lo guarda como data/biblia/<id>.json.

Formato de salida (un archivo por libro):
    {"id": "is", "nombre": "Isaías", "fuente": "https://www.vatican.va/archive/ESL0506/",
     "caps": {"1": [["1", "texto del v. 1"], ["2", "texto del v. 2"], ...], "2": [...]}}
Las etiquetas de versículo son cadenas ("1", "2", "14a", "1m"...) para respetar la numeración
con letras (p. ej. las adiciones griegas de Ester). El capítulo "0" es un prólogo (Sirácida).

Uso típico (solo los libros que usa el plan):
    python3 scripts/descargar_biblia.py --plan data            # descarga y escribe data/biblia/*.json
    python3 scripts/descargar_biblia.py --libros is,rt         # solo algunos
    python3 scripts/descargar_biblia.py --sondeo               # muestra cómo se interpreta el índice y UNA página, sin escribir
    python3 scripts/descargar_biblia.py --alias "Eclesiástico=sir"   # si un nombre del índice no se reconoce

Es cortés con el servidor (pausa entre peticiones) y guarda en caché las páginas en scripts/.cache/
para poder reanudar. Solo usa la biblioteca estándar de Python.
"""
import argparse, html, json, os, re, sys, time, unicodedata, urllib.request
from html.parser import HTMLParser

BASE = 'https://www.vatican.va/archive/ESL0506/'
AQUI = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(AQUI, '.cache')
UA = 'biblia-en-un-anio/1.0 (uso personal; contacto: ver repositorio)'


def sin_acentos(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def norm(s):
    return re.sub(r'\s+', ' ', sin_acentos(s).lower()).strip(' .:-–')


def descargar(nombre, pausa=0.6):
    os.makedirs(CACHE, exist_ok=True)
    ruta = os.path.join(CACHE, nombre)
    if os.path.exists(ruta):
        return open(ruta, 'rb').read()
    req = urllib.request.Request(BASE + nombre, headers={'User-Agent': UA})
    for intento in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            open(ruta, 'wb').write(data)
            time.sleep(pausa)
            return data
        except Exception as e:                                   # noqa
            print(f'  reintento {intento + 1} para {nombre}: {e}', file=sys.stderr)
            time.sleep(2 * (intento + 1))
    raise SystemExit(f'No pude descargar {BASE}{nombre}')


def decodificar(raw):
    m = re.search(rb'charset=["\']?([A-Za-z0-9_-]+)', raw[:3000])
    for enc in ([m.group(1).decode()] if m else []) + ['utf-8', 'cp1252', 'latin-1']:
        try:
            return raw.decode(enc)
        except Exception:                                        # noqa
            continue
    return raw.decode('latin-1', 'replace')


# ---------------------------------------------------------------- análisis HTML
BLOQUES = {'p', 'br', 'div', 'tr', 'table', 'li', 'ul', 'ol', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'center', 'hr', 'blockquote'}


class Parser(HTMLParser):
    """Devuelve (lineas, enlaces). lineas = texto por bloque; enlaces = [(texto, href)]."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lineas, self.buf, self.enlaces = [], [], []
        self.href, self.txt_a, self.ignorar = None, [], 0

    def volcar(self):
        t = re.sub(r'\s+', ' ', ''.join(self.buf)).strip()
        if t:
            self.lineas.append(t)
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.ignorar += 1
        if tag in BLOQUES:
            self.volcar()
        if tag == 'a':
            self.href, self.txt_a = dict(attrs).get('href'), []

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.ignorar = max(0, self.ignorar - 1)
        if tag in BLOQUES:
            self.volcar()
        if tag == 'a' and self.href is not None:
            self.enlaces.append((re.sub(r'\s+', ' ', ''.join(self.txt_a)).strip(), self.href))
            self.href = None

    def handle_data(self, d):
        if self.ignorar:
            return
        self.buf.append(d)
        if self.href is not None:
            self.txt_a.append(d)

    def close(self):
        super().close()
        self.volcar()


def analizar_html(raw):
    p = Parser()
    p.feed(decodificar(raw))
    p.close()
    return p.lineas, p.enlaces


# ---------------------------------------------------------------- índice (libros y capítulos)
def construir_alias(libros, extra):
    tabla = {}
    for l in libros:
        for a in [l['nombre']] + l.get('alias', []):
            tabla[norm(a)] = l['id']
    for e in extra or []:
        nombre, _, id_ = e.partition('=')
        tabla[norm(nombre)] = id_.strip()
    return tabla


def leer_indice(libros, extra_alias):
    """Devuelve {id_libro: {cap(int): 'archivo.HTM'}} y la lista de textos no reconocidos."""
    lineas, enlaces = analizar_html(descargar('_INDEX.HTM'))
    alias = construir_alias(libros, extra_alias)
    actual, resultado, desconocidos = None, {}, []
    for texto, href in enlaces:
        if not href or not re.search(r'_?P\d+\.HTM', href, re.I):
            continue
        archivo = os.path.basename(href.split('#')[0])
        m = re.fullmatch(r'(?:cap[ií]tulo|cap\.?)?\s*(\d+)', norm(texto))
        if m and actual:
            resultado.setdefault(actual, {}).setdefault(int(m.group(1)), archivo)
            continue
        t = norm(texto)
        if t in alias:
            actual = alias[t]
            resultado.setdefault(actual, {})
        else:
            actual = None
            if texto:
                desconocidos.append(texto)
    return resultado, desconocidos


# ---------------------------------------------------------------- capítulo
RUIDO = re.compile(r'^(la santa sede|back|up|ayuda|biblia|intratext|texto|anterior|siguiente|pulse aqu|cap[ií]tulo \d+$|'
                   r'copyright|©|libreria editrice|\d+ de \d+$)', re.I)
VERSO = re.compile(r'^(\d{1,3}(?:[a-z]{1,2})?)\s+(\S.*)$')


def extraer_versos(raw):
    lineas, _ = analizar_html(raw)
    versos, actual = [], None
    for ln in lineas:
        if RUIDO.match(ln):
            continue
        m = VERSO.match(ln)
        if m:
            actual = [m.group(1), m.group(2).strip()]
            versos.append(actual)
        elif actual and not re.fullmatch(r'[\W\d]*', ln):
            actual[1] += '\n' + ln          # continuación (verso en varias líneas / poesía)
    return versos


def descargar_libro(id_, nombre, caps):
    out = {'id': id_, 'nombre': nombre, 'fuente': BASE, 'caps': {}}
    for n in sorted(caps):
        versos = extraer_versos(descargar(caps[n]))
        if not versos:
            print(f'  ! {nombre} {n}: no se extrajeron versículos de {caps[n]}', file=sys.stderr)
        out['caps'][str(n)] = versos
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', help='carpeta data/ del proyecto (lee indice.json y libros.json y escribe biblia/)')
    ap.add_argument('--libros', help='ids separados por comas (p. ej. is,rt)')
    ap.add_argument('--salida', default=None)
    ap.add_argument('--sondeo', action='store_true')
    ap.add_argument('--alias', action='append', help='"Nombre en el índice=id"')
    a = ap.parse_args()

    data = a.plan or os.path.join(AQUI, '..', 'data')
    libros = json.load(open(os.path.join(data, 'libros.json'), encoding='utf-8'))['libros']
    nombres = {l['id']: l['nombre'] for l in libros}
    if a.libros:
        ids = a.libros.split(',')
    else:
        ids = json.load(open(os.path.join(data, 'indice.json'), encoding='utf-8'))['libros']
    salida = a.salida or os.path.join(data, 'biblia')

    indice, desconocidos = leer_indice(libros, a.alias)
    print(f'Índice: {len(indice)} libros reconocidos.')
    if desconocidos:
        print('Entradas del índice sin reconocer (si falta algún libro, usa --alias):')
        for d in dict.fromkeys(desconocidos):
            print('   ', d[:60])
    faltan = [i for i in ids if i not in indice or not indice[i]]
    if faltan:
        print('No encontré en el índice:', ', '.join(faltan))

    if a.sondeo:
        for i in ids[:3]:
            if i in indice and indice[i]:
                n = sorted(indice[i])[0]
                v = extraer_versos(descargar(indice[i][n]))
                print(f'{nombres[i]} cap. {n}: {len(v)} versículos; primeros: {[x[0] for x in v[:6]]}; {len(indice[i])} capítulos')
        return

    os.makedirs(salida, exist_ok=True)
    for i in ids:
        if i not in indice or not indice[i]:
            continue
        print('→', nombres[i], f'({len(indice[i])} capítulos)')
        libro = descargar_libro(i, nombres[i], indice[i])
        json.dump(libro, open(os.path.join(salida, f'{i}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Listo. Ahora ejecuta: python3 scripts/verificar_plan.py')


if __name__ == '__main__':
    main()
