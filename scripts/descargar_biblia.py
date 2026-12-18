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
    python3 scripts/descargar_biblia.py --alias "NOMBRE EN EL ÍNDICE=id"   # si un nombre del índice no se reconoce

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
# Estructura real del índice (comprobada en vatican.va): el nombre de cada libro va en <font size=3>
# (a veces dentro de un enlace) y sus capítulos son enlaces <a href=__P2.HTM>1</a>.
def construir_alias(libros, extra):
    tabla = {}
    for l in libros:
        for a in [l['nombre']] + l.get('alias', []):
            tabla[norm(a)] = l['id']
    for e in extra or []:
        nombre, _, id_ = e.partition('=')
        tabla[norm(nombre)] = id_.strip()
    return tabla


def normalizar_nombre(nombre):
    """'PRIMER LIBRO DE LOS REYES' -> '1 reyes'; 'CARTA A LOS GALATAS' -> 'galatas'."""
    n = norm(nombre)
    if n == 'carta de jeremias':
        return n
    n = re.sub(r'^(primer|primera)\b', '1', n)
    n = re.sub(r'^segund[oa]\b', '2', n)
    n = re.sub(r'^tercer[a]?\b', '3', n)
    n = re.sub(r'^(\d) (libro de los|libro de las|libro de|carta a los|carta a|carta de san|carta de) ', r'\1 ', n)
    n = re.sub(r'^(carta a los|carta a|carta de san|carta de|evangelio segun san) ', '', n)
    return n


def leer_indice(libros, extra_alias):
    """Devuelve ({id_libro: {cap(int): 'archivo.HTM'}}, [nombres sin reconocer])."""
    html_ = decodificar(descargar('_INDEX.HTM'))
    alias = construir_alias(libros, extra_alias)
    alias['carta de jeremias'] = '_cartajer'          # en Vatican.va es un libro aparte; el plan lo cuenta como Baruc 6
    actual, resultado, desconocidos = None, {}, []
    token = re.compile(r'<font size=3>(.*?)</font>|<a href=["\']?([^>\s"\']+)["\']?>\s*(\d+)\s*</a>', re.I | re.S)
    for m in token.finditer(html_):
        if m.group(1) is not None:
            nombre = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', m.group(1)))).strip()
            actual = alias.get(norm(nombre)) or alias.get(normalizar_nombre(nombre))
            if actual:
                resultado.setdefault(actual, {})
            elif nombre not in ('El Antiguo Testamento', 'El Nuevo Testamento'):
                desconocidos.append(nombre)
        elif actual:
            resultado[actual].setdefault(int(m.group(3)), os.path.basename(m.group(2)))
    return resultado, desconocidos


# ---------------------------------------------------------------- capítulo
# Cada versículo es un párrafo <p class=MsoNormal> que empieza por su número ("1 Al principio…").
PARRAFO = re.compile(r'<p class=MsoNormal[^>]*>(.*?)</p>', re.I | re.S)
VERSO = re.compile(r'^(\d{1,3}(?:[a-z]{1,2})?)\s+(\S.*)$', re.S)


def extraer_versos(raw):
    versos = []
    for m in PARRAFO.finditer(decodificar(raw)):
        txt = html.unescape(re.sub(r'<[^>]+>', '', m.group(1)))
        txt = re.sub(r'\s+', ' ', txt.replace('\xa0', ' ')).strip()
        v = VERSO.match(txt)
        if v:
            versos.append([v.group(1), v.group(2).strip()])
        elif versos and txt:
            versos[-1][1] += '\n' + txt               # párrafo sin número: continuación del verso anterior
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
        if i == 'bar' and indice.get('_cartajer'):                       # Carta de Jeremías = Baruc 6
            for n, arch in indice['_cartajer'].items():
                libro['caps']['6'] = extraer_versos(descargar(arch))
        json.dump(libro, open(os.path.join(salida, f'{i}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Listo. Ahora ejecuta: python3 scripts/verificar_plan.py')


if __name__ == '__main__':
    main()
