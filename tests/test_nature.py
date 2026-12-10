"""Sources du 10 déc. 2026 au soir (pesticides, étiages Onde, pollen, forêts) sur des échantillons au format réel :
python3 tests/test_nature.py"""
import sys, os, json, tempfile, datetime as dt, io, urllib.parse as UP
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
today = dt.date.today()
def run(f, fake_get=None):
    B.CACHE = tempfile.mkdtemp(); B.EV.clear()
    if fake_get: B.get = fake_get
    f(L); return list(B.EV)

# --- pesticides : en-tête réel du CSV Hub'Eau (séparateur ;), années 2015-2024, 2025 pas encore publiée
def phyto(url, timeout=0):
    y = int(UP.parse_qs(UP.urlparse(url).query)['annee_min'][0])
    h = '"classification";"fonction";"libelle_substance";"quantite"\n'
    if y >= 2025: return h.encode()
    k = 1 + (y - 2015) * 0.01
    rows = [('Autre', 'Fongicide', 'soufre', 16.8e6 * k), ('Env A', 'Herbicide', 'glyphosate', (9.7e6 if y == 2018 else 8.27e6 if y == 2024 else 6.75e6)),
            ('CMR', 'Herbicide', 'prosulfocarbe', (19e6 if y == 2018 else 11.14e6 if y == 2024 else 9.57e6)), ('Env A', 'Fongicide', 'folpel', 30e6)]
    return (h + ''.join(f'"{a}";"{b}";"{c}";"{d}"\n' for a, b, c, d in rows)).encode()
ev = run(B.pesticides, phyto)
assert [e['b'] for e in ev] == [B.fr(67722) + ' t', B.fr(11140) + ' t', B.fr(8270) + ' t'], [e['b'] for e in ev]
assert 'Record depuis 2015 : ' + B.fr(19000) + ' t en 2018' in ev[1]['c'] and 'premier herbicide' not in ev[2]['t'] and ev[0]['w'] == 'bilan 2024', ev
for e in ev: print(B.phrase(e), '|', e['c'])

# --- Onde : colonnes réelles ; Gers 24 stations sur 45 à sec ou sans écoulement visible
def onde(url, timeout=0):
    h = '"code_station";"code_departement";"date_observation";"code_ecoulement"\n'
    j = (today - dt.timedelta(days=10)).isoformat(); r = []
    for i in range(45): r.append(f'"S32{i}";"32";"{j}";"{"3" if i < 20 else "2" if i < 24 else "1a"}"')
    for d in ('35', '86', '21', '45', '09', '79', '31'):
        for i in range(60): r.append(f'"S{d}{i}";"{d}";"{j}";"{"3" if i < 3 else "1f"}"')
    r.append(f'"X1";"13";"{j}";"3"')  # département avec trop peu de stations : ignoré
    return (h + '\n'.join(r) + '\n').encode()
ev = run(B.etiages, onde)
assert ev[0]['p'] == 'France entière' and ev[0]['b'] == '10 %' and ev[1]['p'] == 'Gers' and ev[1]['b'] == '53 %' and len(ev) == 2, [(e['p'], e['b']) for e in ev]
for e in ev: print(B.phrase(e), '|', e['c'])

# --- pollen : colonnes réelles du flux ind_pol (ordre du serveur) ; hiver = aucune fiche
def pol(niveau):
    def g(url, timeout=0):
        h = 'FID,code_ambr,code_arm,code_aul,code_boul,code_gram,code_oliv,code_zone,source,code_qual\n'
        r = [f'ind_pol.{i},1,1,1,{niveau if i < 300 else 1},1,1,{69001 + i % 290 if i < 300 else 13001 + i % 100},Atmo,{niveau if i < 300 else 1}' for i in range(1500)]
        return (h + '\n'.join(r)).encode()
    return g
assert run(B.pollen, pol(1)) == []
ev = run(B.pollen, pol(5))
assert ev[0]['b'] == '300' and 'le bouleau' in ev[0]['c'] and ev[1]['p'] == 'Rhône', [(e['p'], e['b']) for e in ev]
for e in ev: print(B.phrase(e), '|', e['c'])

# --- Global Forest Watch : sans clé, rien ; avec clé, réponse au format de l'API (data: [{iso, ha}])
os.environ.pop('GFW_KEY', None)
assert run(B.deforestation) == []
class R(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass
def gfw_open(req, timeout=0):
    assert req.get_header('X-api-key') == '12345678-aaaa-bbbb-cccc-123456789abc'
    sql = UP.parse_qs(UP.urlparse(req.full_url).query)['sql'][0]
    cur = f"'{today.year}-01-01'" in sql
    return R(json.dumps({'data': [{'iso': 'BRA', 'ha': 900000 if cur else 1200000}, {'iso': 'BOL', 'ha': 400000}, {'iso': 'COD', 'ha': 350000},
                                   {'iso': 'IDN', 'ha': 120000 if cur else 100000}]}).encode())
B.urllib.request.urlopen = gfw_open
os.environ['GFW_KEY'] = 'Ta clé : 1234'
try: run(B.deforestation); raise SystemExit('clé mal copiée non détectée')
except ValueError as x: assert '1234' not in str(x) and '13 reçus' in str(x), x
os.environ['GFW_KEY'] = ' 12345678-aaaa-bbbb-cccc-123456789abc\n'
ev = run(B.deforestation)
assert ev[0]['p'] == 'Monde (tropiques)' and ev[0]['b'] == '1,77 M ha' and 'Brésil, Bolivie, RD Congo' in ev[0]['c'], ev[0]
assert {e['p'] for e in ev[1:]} == {'Brésil', 'Indonésie'} and all(e['x'] for e in ev[1:]), [(e['p'], e['b']) for e in ev]
for e in ev: print(B.phrase(e), '|', e['c'])
print('OK nature')
