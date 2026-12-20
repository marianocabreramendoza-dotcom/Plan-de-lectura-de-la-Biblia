#!/usr/bin/env python3
"""Palabras por día de los planes de Iniciación y Cronológico (excluye la oración bíblica opcional).
Uso: python3 scripts/palabras_planes.py"""
import json, os, sys, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import palabras as P
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
def dias_plan(archivo, con_oracion=False):
    for t in json.load(open(f'{R}/{archivo}', encoding='utf-8'))['tiempos']:
        for w in t['semanas']:
            for d in w['dias']:
                lib = None; opt = False; n = 0
                for it in d['items']:
                    if 'libro' in it: lib = it['libro']; opt = it.get('opt', False)
                    if 'r' in it and (con_oracion or not opt):
                        n += P.palabras(lib, it['r'])
                yield d['id'], n
if __name__ == '__main__':
    for f in ('plan-iniciacion.json', 'plan-cronologico.json'):
        v = [n for _, n in dias_plan(f) if n]
        v.sort()
        print(f, 'días', len(v), 'mediana', statistics.median(v), 'media', round(sum(v) / len(v)), 'p90', v[int(.9 * len(v))], 'máx', v[-1], 'total', sum(v))
        print('   minutos a 150 ppm: media', round(sum(v) / len(v) / 150, 1), '| a 200 ppm:', round(sum(v) / len(v) / 200, 1), '| días >3000 palabras:', sum(1 for x in v if x > 3000))
