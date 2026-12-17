"""Températures des grandes villes et risque d'avalanche (Météo-France, 17 déc. 2026),
sur une vraie fiche climatologique (Marignane) et un vrai bulletin XML (exemple publié par Météo-France) :
python3 tests/test_meteofrance.py"""
import sys, os, json, tempfile, datetime as dt, urllib.parse as UP, re
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
FICHE = open(os.path.join(ICI, 'fixtures', 'FICHECLIM_13054001.data'), 'rb').read()
BRA = open(os.path.join(ICI, 'fixtures', 'BRA_8.xml'), 'rb').read()
os.environ['METEOFRANCE_KEY'] = 'cle-de-test'
def run(f):
    B.CACHE = tempfile.mkdtemp(); B.EV.clear(); f(L); return list(B.EV)

# fiche réelle : normales et records lus
f = B.fiche_clim(FICHE.decode('utf-8'))
assert f['tx'][11] == 12.4 and f['tn'][11] == 4.4 and f['rx'][11] == 20.7 and f['rn'][11] == -12.8, f
assert abs(B.normale_du_jour(f['tx'], dt.date(2026, 12, 17)) - (12.4 + (11.8 - 12.4) * 2 / 30)) < 1e-9
assert B.normale_du_jour(f['tx'], dt.date(2026, 1, 1)) == 12.4 + (11.8 - 12.4) * 16 / 30

# observations : Marseille très doux (21 °C, au-dessus du record de décembre), Paris normal, une station en panne
now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
def obs(dep):
    rows = []
    for h in range(24):
        vt = (now - dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%SZ')
        for st in B.MF_VILLES:
            if st[:2] != f'{int(dep):02d}': continue
            t = 4.5 + 8 * (h % 2)  # proche des normales de mi-décembre de la fiche utilisée
            if st == '13054001' and h == 3: t = 21.0  # au-dessus du record de décembre (20,7 °C)
            if st == '69029001' and h == 5: t = -12.0
            rows.append({'geo_id_insee': st, 'validity_time': vt, 't': t + 273.15, 'tx': None, 'tn': None})
            rows.append({'geo_id_insee': st[:5] + '999', 'validity_time': vt, 't': 400.0})  # autre station du département
    return rows
appels = []
def mf(api, chemins, cap=0):
    appels.append(chemins[0])
    q = UP.parse_qs(UP.urlparse(chemins[0]).query)
    if api == 'DPPaquetObs': return json.dumps(obs(q['id-departement'][0])).encode()
    if chemins[0].endswith('liste-massifs'):
        return json.dumps({'features': [{'properties': {'code': c, 'title': f'Massif {c}', 'mountain': 'Alpes', 'lon_center': 6.0, 'lat_center': 45.2}} for c in range(1, 24)]}).encode()
    c = int(q['id-massif'][0]); demain = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    x = BRA.replace(b'RISQUEMAXI="3"', f'RISQUEMAXI="{4 if c in (3, 15) else 3 if c < 8 else 2}"'.encode(), 1)
    return re.sub(rb'DATEVALIDITE="[^"]+"', f'DATEVALIDITE="{demain}T18:00:00"'.encode(), x)
B.mf_get = mf
B.get = lambda url, timeout=0: FICHE  # même fiche pour toutes les stations (suffisant pour le test)
ev = run(B.temperatures_villes)
assert [e['p'] for e in ev] == ['Lyon (Bron)', 'Marseille (Marignane)'] and ev[1]['b'] == '+8,6 °C' and 'record de décembre' in ev[1]['c'] and '−12,0 °C' in ev[0]['c'], [(e['p'], e['b'], e['c']) for e in ev]
assert any(e['p'] == 'Lyon (Bron)' and e['b'].startswith('−') and 'minimale' in e['t'] for e in ev), [(e['p'], e['b']) for e in ev]
assert len(ev) == 2 and not any(e['p'].startswith('Paris') for e in ev) and all(e['x'] is not None for e in ev)
for e in ev: print(B.phrase(e), '|', e['c'], '|', e['w'])
# sans clé : rien, sans appel
os.environ['METEOFRANCE_KEY'] = ''; n = len(appels); assert run(B.temperatures_villes) == [] and len(appels) == n; os.environ['METEOFRANCE_KEY'] = 'cle-de-test'

# avalanches : 23 massifs, 8 en risque 3 ou plus (1 à 7, et 15) dont 2 en risque 4
ev = run(B.avalanches)
assert ev[0]['b'] == '8' and 'Dont 2 en risque fort' in ev[0]['c'] and len(ev) == 3 and ev[1]['b'] == '4/5' and ev[1]['x'] is not None, [(e['p'], e['b'], e['c']) for e in ev]
for e in ev: print(B.phrase(e), '|', e['c'], '|', e['w'])
# bulletins périmés (hors saison) : rien
B.mf_get = lambda api, ch, cap=0: mf(api, ch).replace(str(dt.date.today() + dt.timedelta(days=1)).encode(), b'2026-06-01')
assert run(B.avalanches) == []
print('OK Météo-France')
