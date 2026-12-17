"""Qualité de l'eau du robinet (Hub'Eau, 17 déc. 2026), sur des réponses au format réel de l'API :
python3 tests/test_eau_robinet.py"""
import sys, os, json, tempfile, urllib.parse as UP
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
def ligne(p, par, lib, val, lim, com, dep):
    return {'code_prelevement': p, 'code_parametre': par, 'libelle_parametre': lib, 'resultat_numerique': val,
            'limite_qualite_parametre': lim, 'code_commune': com, 'code_departement': dep}
NC = ([ligne(f'P{i}', '7787', 'Chloridazone desphényl', 0.3, '<=0,1 µg/L', f'02{i:03d}', '02') for i in range(6)]
      + [ligne('P1', '6276', 'Total des pesticides analysés', 0.8, '<=0,5 µg/L', '02001', '02'),  # même prélèvement : compté une fois
         ligne('Q1', '1340', 'Nitrates (en NO3)', 62.0, '<=50 mg/L', '51001', '51'),
         ligne('Q2', '1340', 'Nitrates (en NO3)', 45.0, '<=50 mg/L', '51002', '51'),          # sous la limite : ignoré
         ligne('R1', '8847', 'Somme de 20 substances perfluoroalkylées (PFAS)', 0.2, '<=0,1 µg/L', '01004', '01'),
         ligne('R1', '8901', 'Acide perfluoro-octanoïque (PFOA)', 0.2, '<=0,1 µg/L', '01004', '01'),  # PFAS : pas un pesticide
         ligne('S1', '1382', 'Plomb', 30.0, '<=10 µg/L', '75056', '75')])                     # autre paramètre : ignoré
def fake(url, timeout=0):
    q = UP.parse_qs(UP.urlparse(url).query)
    if q.get('size') == ['1']: return json.dumps({'count': {'6276': 1800, '1340': 15000, '8847': 1300}[q['code_parametre'][0]], 'data': []}).encode()
    assert q['conformite_limites_pc_prelevement'] == ['N']
    return json.dumps({'count': len(NC), 'data': NC, 'next': None}).encode()
B.CACHE = tempfile.mkdtemp(); B.EV.clear(); B.get = fake; B.eau_robinet(L); ev = list(B.EV)
fr_ = {e['t'].split(' au-dessus')[0] + '|' + e['b']: e for e in ev if e['p'] == 'France'}
assert [e['b'] for e in ev if e['p'] == 'France'] == ['6', '1', '1'], [(e['p'], e['b'], e['t']) for e in ev]
assert 'chloridazone desphényl' in ev[0]['c'] and '6 communes concernées, sur ' + B.fr(1800) in ev[0]['c'], ev[0]['c']
assert any(e['p'] == 'Aisne' and e['b'] == '6' for e in ev) and len(ev) == 4, [(e['p'], e['b']) for e in ev]
for e in ev: print(B.phrase(e), '|', e['c'], '|', e['w'])
print('OK eau du robinet')
