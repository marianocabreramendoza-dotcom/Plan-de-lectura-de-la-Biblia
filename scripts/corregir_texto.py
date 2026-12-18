#!/usr/bin/env python3
"""Correcciones puntuales (idempotentes) al texto descargado de Vatican.va, tras revisar todo el corpus:
 - 2 Re 24: una referencia cruzada («2 Cro 36.9-10») se coló como versículo.
 - Hch 28:1 y Esd 1:10 traen en el mismo párrafo el versículo siguiente (2 y 11).
Uso: python3 scripts/corregir_texto.py [carpeta_data]
"""
import json, os, re, sys

data = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')


def abrir(libro):
    ruta = os.path.join(data, 'biblia', f'{libro}.json')
    return ruta, json.load(open(ruta, encoding='utf-8'))


def guardar(ruta, d):
    json.dump(d, open(ruta, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


def dividir(libro, cap, etiqueta, siguiente):
    ruta, d = abrir(libro)
    vs = d['caps'][cap]
    for i, (l, t) in enumerate(vs):
        if l == etiqueta:
            m = re.search(rf'\s{siguiente}\s(?=[A-ZÁÉÍÓÚ¡¿«])', t)
            if m and not any(x[0] == siguiente for x in vs[i + 1:i + 3]):
                vs[i] = [l, t[:m.start()].strip()]
                vs.insert(i + 1, [siguiente, t[m.end():].strip()])
                guardar(ruta, d)
                print(f'{libro} {cap}:{etiqueta} dividido en {etiqueta} y {siguiente}')
            return


ruta, d = abrir('2re')
antes = len(d['caps']['24'])
d['caps']['24'] = [v for v in d['caps']['24'] if not re.match(r'^cro \d+[.,]\d', v[1])]
if len(d['caps']['24']) != antes:
    guardar(ruta, d); print('2re 24: eliminada referencia cruzada')
dividir('hch', '28', '1', '2')
dividir('esd', '1', '10', '11')
