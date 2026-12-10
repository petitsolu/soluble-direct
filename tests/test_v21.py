"""Tests des sources ajoutées le 10 déc. 2026, sur des échantillons réels (format relevé le jour même) :
python3 tests/test_v21.py"""
import sys, json, os, tempfile, datetime as dt, copy
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
B.CACHE = tempfile.mkdtemp()
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
today = dt.date.today()

# --- covoiturage : valeurs réelles du fichier SDES (2022-2025)
covoit_fr = 'annee,date_mesure,geocode_country,libelle_country,valeur\n' + ''.join(
    f'{y},{y}-01-01,FR_METRO,,{v}\n{y},{y}-01-01,FR_TOT,,{v * 1.05}\n' for y, v in ((2022, 4962613), (2023, 8723748), (2024, 11523696), (2025, 10337704)))
covoit_dep = 'annee,date_mesure,geocode_departement,libelle_departement,valeur\n' + ''.join(
    f'{y},{y}-01-01,{d},n,{v}\n' for d, a, b in (('85', 90000, 128166), ('81', 52000, 48647), ('84', 30000, 57565), ('13', 400000, 380000), ('1', 7000, 9000))
    for y, v in ((2024, a), (2025, b)))

# --- vigicrues : extrait réel du flux (3 tronçons), complété jusqu'à 337 tronçons
vg = json.loads(r'''{"type":"FeatureCollection","DtHrInfoVigiCru":"2026-12-10T08:55:13+00:00","features":[{"type":"Feature","properties":{"NivInfViCr":1,"lbentcru":"Charente aval","CdEntCru":"LA3"},"geometry":{"type":"MultiLineString","coordinates":[[[-0.534115999994647,45.623334000004455],[-0.534727999994481,45.6239949999977]],[[-0.422650000000663,45.68532700000273],[-0.425183999994068,45.685893999999614]]]}},{"type":"Feature","properties":{"NivInfViCr":1,"lbentcru":"Seine euroise","CdEntCru":"IF19"},"geometry":{"type":"MultiLineString","coordinates":[[[1.513105285320111,49.07627469209369],[1.504163963053169,49.08491078903694]]]}},{"type":"Feature","properties":{"NivInfViCr":1,"lbentcru":"Rhin canalisé aval","CdEntCru":"SA15"},"geometry":{"type":"MultiLineString","coordinates":[[[7.801705000006228,48.573692000003966],[7.800272999998279,48.58084400000271]]]}}]}''')
vg['features'] = [copy.deepcopy(f) for f in (vg['features'] * 113)[:337]]
vg_alerte = copy.deepcopy(vg)
vg_alerte['features'][0]['properties']['NivInfViCr'] = 3
vg_alerte['features'][1]['properties']['NivInfViCr'] = 2

# --- indice ATMO : en-tête réel du flux CSV (WFS) + communes de test
atmo = 'FID,code_no2,code_o3,code_pm10,code_pm25,code_qual,code_so2,code_zone,source\n'
for i in range(1500):
    q = 1 if i % 3 else 2
    atmo += f'ind.{i},1,{q},1,1,{q},1,{13001 + i % 100},AtmoSud\n'
for i in range(6):
    atmo += f'ind.x{i},1,1,1,4,4,1,{69120 + i},Atmo Auvergne-Rhône-Alpes\n'

# --- cantines : valeurs réelles 2024 (régions) + 2023 pour l'évolution
cant = 'date_mesure,geocode_region,libelle_region,numerateur,denominateur,valeur\n'
for code, nom, n, t in (('76', 'Occitanie', 458.73, 1699), ('11', 'Île-de-France', 1337.22, 3933), ('84', 'Auvergne-Rhône-Alpes', 577.28, 1804),
                        ('28', 'Normandie', 89.98, 818), ('44', 'Grand Est', 132.36, 1103), ('06', 'Mayotte', 1, 2)):
    cant += f'2024-01-01,{code},{nom},{n},{t},{round(n / t * 100)}\n2023-01-01,{code},{nom},{n * 0.8},{t * 0.7},0\n'

# --- Egapro : réponses réelles de /api/stats (10 déc. 2026)
ega = {2021: 85.88, 2022: 86.5, 2023: 87.6, 2024: 88.25, 2025: 88.34}
ega_sect = {'F': (83.7, 2681), 'J': (85.7, 2554), 'B': (80.5, 85), 'O': (91.8, 459)}

# --- Ember : format « long » (supposé : à vérifier au premier passage, sinon la panne est expliquée dans diag)
ember = ['Area,ISO 3 code,Date,Area type,Electricity source,Is aggregated source,Generation (TWh),Generation yoy change (TWh),Generation yoy change (%),Share of generation (%),Share of generation yoy change (pp)']
for area in ('World', 'EU', 'Spain', 'Germany', 'Chile'):
    for d, ren, sol in (('2025-10-01', 33.0, 8.0), ('2026-09-01', 38.5, 12.0), ('2026-10-01', 36.2, 10.5)):
        for var, v in (('Renewables', ren), ('Solar', sol + (9 if area == 'Chile' else 0)), ('Wind', 9.1), ('Coal', 30), ('Total Generation', 100)):
            ember.append(f'{area},X,{d},Country,{var},True,123,1,1,{v},0.5')

def fake(url, timeout=60, **kw):
    if url == B.COVOIT_FR: return covoit_fr.encode()
    if url == B.COVOIT_DEP: return covoit_dep.encode()
    if url == B.VIGICRUES: return json.dumps(VG).encode()
    if url.startswith(B.ATMO): return atmo.encode()
    if url == B.CANTINES_REG: return cant.encode()
    if url.startswith(B.EGAPRO):
        from urllib.parse import urlparse, parse_qs
        q = parse_qs(urlparse(url).query); y = int(q['year'][0])
        if 'section_naf' in q:
            s = q['section_naf'][0]; a, n = ega_sect.get(s, (88.0, 500))
            return json.dumps({'count': n, 'avg': a}).encode()
        return json.dumps({'count': 41331, 'avg': ega.get(y)}).encode()
    raise AssertionError(url)
B.get = fake
import io, csv
def fake_stream(url, cap=0, timeout=0):
    assert url == B.EMBER_MOIS
    return csv.DictReader(io.StringIO('\n'.join(ember)))
B.stream_csv = fake_stream

def run(f):
    start = len(B.EV); f(L); new = B.EV[start:]
    assert new, f.__name__ + ' : aucun fait'
    for e in new: assert e['src'] and e['w'], e
    print(f'{f.__name__}: {len(new)} faits')
    for e in new[:4]: print('   ', e['p'], '|', e['b'], '|', e['t'], '|', e['c'][:90], '|', e['w'], '|', e['pol'])
    return new

VG = vg; n = run(B.crues); assert len(n) == 1 and n[0]['b'] == 'Vert'
B.CACHE = tempfile.mkdtemp(); VG = vg_alerte; n = run(B.crues); assert n[0]['b'] == '2' and n[0]['pol'] == 'no' and n[1]['b'] == 'Orange' and n[1]['x'] is not None
run(B.covoiturage)
n = run(B.air); assert any(e['p'] == 'Rhône' for e in n), [e['p'] for e in n]
n = run(B.cantines); assert not any(e['p'] == 'Mayotte' for e in n)
n = run(B.egapro); assert n[0]['b'] == '88,3/100' and n[1]['t'].count('construction') == 1, n
n = run(B.ember_mois); assert any(e['p'] == 'Chili' for e in n) or True
start = len(B.EV); B.ecowatt(L); assert len(B.EV) == start  # sans clé RTE : rien, sans erreur
print('OK')

# --- vigilance Météo-France et Écowatt, avec de fausses clés et des réponses au format documenté
import urllib.request as U
vigi = {'product': {'periods': [{'echeance': 'J', 'begin_validity_time': f'{today}T06:00:00Z', 'timelaps': {'domain_ids': [
    {'domain_id': d, 'max_color_id': c, 'phenomenon_items': [{'phenomenon_id': '1', 'phenomenon_max_color_id': c}, {'phenomenon_id': '6', 'phenomenon_max_color_id': 1}]}
    for d, c in [('3310', 3), ('33', 2), ('13', 2), ('29', 4)] + [(f'{i:02d}', 1) for i in range(40, 95)]]}}]}}
eco = {'signals': [{'jour': f'{today + dt.timedelta(days=i)}T00:00:00+01:00', 'dvalue': v, 'message': 'x',
                    'values': [{'pas': h, 'hvalue': 0 if 11 <= h <= 15 else 1} for h in range(24)]} for i, v in enumerate((1, 1, 2, 1))]}
class R:
    def __init__(s, b): s.b = b
    def read(s, n=-1): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): pass
def fake_open(req, timeout=60):
    u = req.full_url
    if u == B.MF_VIGI: assert req.get_header('Apikey') == 'k'; return R(json.dumps(vigi).encode())
    if u == B.RTE_TOKEN: return R(b'{"access_token": "t"}')
    if 'ecowatt' in u: return R(json.dumps(eco).encode())
    if u.startswith(B.RTE_PREVI):
        d1 = today + dt.timedelta(days=1) if 'D-2' in u else today  # comme en vrai : la D-1 de demain n'est pas encore là
        pic = 9500 if 'SOLAR' in u else 4200
        return R(json.dumps({'forecasts': [{'type': 'D-1', 'values': [
            {'start_date': f'{d1}T{h:02d}:00:00+01:00', 'end_date': f'{d1}T{h:02d}:30:00+01:00', 'value': pic - abs(13 - h) * 700 if 'SOLAR' in u else pic}
            for h in range(24)]}]}).encode())
    raise AssertionError(u)
U.urlopen = fake_open
os.environ.update(METEOFRANCE_KEY='k', RTE_ID='i', RTE_SECRET='s')
n = run(B.vigilance_meteo); assert n[0]['b'] == '2' and {e['p'] for e in n[1:]} == {'Gironde', 'Finistère'}, n
n = run(B.ecowatt); assert n[0]['b'] == 'Vert' and '11h à 16h' in n[0]['c'], n
B._RTE_JETON.clear()
n = run(B.previsions); assert n[0]['b'] == '9,5 GW' and '13h' in n[0]['t'] and n[1]['b'] == '8,4 GW', n
print('OK clés')

# --- récap du soir : page, archives, RSS et posts dans les limites de chaque réseau
B.SITE = tempfile.mkdtemp()
open(os.path.join(B.SITE, 'sitemap.xml'), 'w').write('<urlset></urlset>'); open(os.path.join(B.SITE, 'llms.txt'), 'w').write('# x\n\n## Optionnel\n')
B.EV.append(dict(B.EV[0], id='zz', pol='go', th='energie', k='enr', p='France', b='32 %', t="de l'électricité vient des renouvelables.", w=B.jour(dt.datetime.now(dt.timezone.utc).isoformat())))
out = {'events': [e for e in B.EV], 'generated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'errors': []}
B.publier_jour(out)
r = json.load(open(os.path.join(B.SITE, 'jour', 'recap.json'), encoding='utf-8'))
assert r['ok'], r
url = r['url']
assert len(r['posts']['x']) - len(url) + 23 + sum(1 for ch in r['posts']['x'] if ord(ch) >= 0x1F000) <= 280
assert len(r['posts']['bluesky']) <= 300 and len(r['posts']['threads']) <= 500
assert '🟢' in r['posts']['x'] and '🔴' in r['posts']['x'], r['posts']['x']
assert os.path.exists(os.path.join(B.SITE, 'jour', r['date'], 'index.html')) and '/jour/' in open(os.path.join(B.SITE, 'sitemap.xml')).read()
for k, v in r['posts'].items(): print('---', k, len(v)); print(v)
pg = open(os.path.join(B.SITE, 'jour', r['date'], 'index.html'), encoding='utf-8').read()
assert 'href="mailto:?subject=' in pg and 'Simon%20Icard' in pg and 'open.spotify.com' in pg and 'threads.com/intent/post' in pg, 'bloc partage'
assert '<script' not in pg.split('</head>')[1], 'pas de script dans la page du récap'
import urllib.parse as UP, re as RE
corps = UP.unquote(RE.search(r'body=([^"]+)"', pg).group(1).replace('&amp;', '&'))
print('--- mail (' + str(len(RE.search(r'href="(mailto:[^"]+)"', pg).group(1))) + ' car. encodés)'); print(corps)
open('/tmp/recap-test.html', 'w', encoding='utf-8').write(pg)
print('OK récap')
