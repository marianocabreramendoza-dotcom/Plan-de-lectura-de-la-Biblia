"""Utilidades compartidas por parse_cronologico.py y parse_iniciacion.py."""
import json, os, re, unicodedata
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def norm(s): return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', s.lower()).encode('ascii', 'ignore').decode())
LIBROS = json.load(open(os.path.join(RAIZ, 'data', 'libros.json'), encoding='utf-8'))['libros']
ID = {}
for l in LIBROS:
    for k in [l['id'], l['nombre'], l['abrev'], *l.get('alias', [])]: ID[norm(k)] = l['id']
ID.update({norm(k): v for k, v in {
    'Ezra': 'esd', 'Samo': 'sal', 'Salmo': 'sal', 'Salmos': 'sal', 'Cantar': 'cant', 'Cantar de los Cantares': 'cant',
    'Eclesiastico': 'sir', 'Sirah': 'sir', 'Tobit': 'tb', 'Baruch': 'bar', 'Prv': 'prov', 'Proverbios': 'prov',
    '1 Pedro': '1pe', '2 Pedro': '2pe', '1 Juan': '1jn', '2 Juan': '2jn', '3 Juan': '3jn', 'Santiago': 'sant', 'Judas': 'jds',
    'Lc': 'lc', 'Mt': 'mt', 'Mc': 'mc', 'Jn': 'jn', 'Hechos': 'hch', 'Apocalipsis': 'ap', '2 Sam': '2sm', '1 Sam': '1sm',
    '2 Corintios': '2cor', '2Corintios': '2cor', 'Crónicas': None}.items() if v})
UNICO_CAP = {'abd', 'flm', '2jn', '3jn', 'jds'}
_cache = {}
def bible(l):
    if l not in _cache: _cache[l] = json.load(open(os.path.join(RAIZ, 'data', 'biblia', f'{l}.json'), encoding='utf-8'))['caps']
    return _cache[l]
def libro_id(nombre):
    k = norm(nombre)
    if k not in ID: raise KeyError(nombre)
    return ID[k]
def a_ref(libro, txt):
    """'1-3' → '1:1-3:*'; '9' → '9:1-*'; '10:21-11:26' → igual; '1:1-4' → igual; libro de un capítulo: '1-16' → '1:1-16'."""
    out = []
    for p in [x.strip() for x in txt.split(';') if x.strip()]:
        p = re.sub(r'\s*[–—-]\s*', '-', p.replace(' :', ':').replace(': ', ':'))
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', p)
        if m and libro in UNICO_CAP:
            out.append(f'1:{m[1]}-{m[2] or "*"}' if m[2] else f'1:{m[1]}-{m[1]}'); continue
        if m:
            a, b = m[1], m[2] or m[1]
            out.append(f'{a}:1-*' if a == b else f'{a}:1-{b}:*'); continue
        m = re.fullmatch(r'(\d+)-(\d+):(\d+)', p)                      # '27-28:9' = 27:1-28:9
        if m: out.append(f'{m[1]}:1-{m[2]}:{m[3]}'); continue
        m = re.fullmatch(r'(\d+):(\d+[a-z]?)(?:-(\d+):(\d+[a-z]?)|-(\d+[a-z]?))?', p)
        if not m: raise ValueError(f'ref no válida: {libro} {p!r}')
        c1, v1, c2, v2, vv = m.groups()
        out.append(f'{c1}:{v1}-{c2}:{v2}' if c2 else f'{c1}:{v1}-{vv}' if vv and vv != v1 else f'{c1}:{v1}-{v1}')
    out = [re.sub(r'^(\d+):(\d+[a-z]?)-\2$', r'\1:\2', o) for o in out]
    return ';'.join(out)
def verificar(libro, ref):
    """Devuelve None si el pasaje existe en el texto descargado, o un mensaje con el problema."""
    caps = bible(libro)
    for r in ref.split(';'):
        m = re.fullmatch(r'(\d+):(\d+)([a-z]?)(?:-(?:(\d+):)?(\d+|\*)([a-z]?))?', r)
        if not m: return f'sintaxis {r}'
        c1, v1, _, c2, v2, _ = m.groups(); c2 = c2 or c1
        for c in (c1, c2):
            if c not in caps: return f'no existe el capítulo {c}'
        if v2 and v2 != '*':
            ult = max(int(re.match(r'\d+', n).group()) for n, _t in caps[c2])
            if int(v2) > ult: return f'{c2}:{v2} (el capítulo llega a {ult})'
        if int(v1) > max(int(re.match(r'\d+', n).group()) for n, _t in caps[c1]): return f'{c1}:{v1} no existe'
    return None

def ajustar(libro, ref):
    """Si el pasaje termina más allá del último versículo/capítulo del texto (numeraciones distintas), lo extiende hasta el final."""
    caps = bible(libro); out = []
    for r in ref.split(';'):
        m = re.fullmatch(r'(\d+):(\d+[a-z]?)-(?:(\d+):)?(\d+[a-z]?|\*)', r)
        if m:
            c1, v1, c2, v2 = m.groups(); nc2 = c2 or c1; nv2 = v2
            if nc2 not in caps: nc2 = str(max(int(x) for x in caps if int(x) < 100)); nv2 = '*'      # último capítulo disponible
            elif nv2 != '*':
                ult = max(int(re.match(r'\d+', n).group()) for n, _t in caps[nc2])
                if int(re.match(r'\d+', nv2).group()) > ult: nv2 = '*'
            if (nc2, nv2) != (c2 or c1, v2):
                r = f'{c1}:{v1}-{nc2}:{nv2}' if nc2 != c1 else f'{c1}:{v1}-{nv2}'
        out.append(r)
    return ';'.join(re.sub(r'^(\d+):(\d+[a-z]?)-\2$', r'\1:\2', o) for o in out)

LIBROS_ABREV = {l['id']: l['abrev'] for l in LIBROS}
