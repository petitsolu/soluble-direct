"""Compteurs vélo de Paris (17 déc. 2026) sur des réponses au format réel de l'API Opendatasoft :
python3 tests/test_velo.py"""
import sys, os, json, tempfile, datetime as dt, urllib.parse as UP, re
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
today = dt.date.today()
def run(f, fake_get):
    B.CACHE = tempfile.mkdtemp(); B.EV.clear(); B.get = fake_get; f(L); return list(B.EV)
URLS = []
def fake(k_annee=1.07, trous=(), cassé=None):
    def g(url, timeout=0):
        URLS.append(url)
        q = UP.parse_qs(UP.urlparse(url).query)
        d0, d1 = re.findall(r"date'(\d{4}-\d\d-\d\d)'", q['where'][0])
        assert q['limit'] == ['-1'] and q['timezone'] == ['Europe/Paris']
        d, fin, res = dt.date.fromisoformat(d0), dt.date.fromisoformat(d1), []
        dernier = today - dt.timedelta(days=4)  # publication avec retard
        while d < fin:
            if d <= dernier and d not in trous:
                for c in range(106):
                    t = 2000 * (k_annee if d.year == today.year or d > today - dt.timedelta(days=300) else 1)
                    res.append({'id_compteur': f'C{c}', 'j': str(d), 't': t, 'n': 24 if (cassé is None or c != cassé) else 11})
            d += dt.timedelta(days=1)
        return json.dumps({'total_count': len(res), 'results': res}).encode()
    return g
ev = run(B.compteurs_velo, fake())
assert len(ev) == 1 and ev[0]['b'] == '+7 %' and ev[0]['p'] == 'Paris' and ev[0]['x'] is not None, ev
assert 'millions de passages' in ev[0]['c'] and 'sur 106 compteurs' in ev[0]['c'] and len(URLS) == 2, ev[0]['c']
print(B.phrase(ev[0]), '|', ev[0]['c'], '|', ev[0]['w'])
# deux jours manquants et un compteur cassé : la comparaison tient, sur 105 compteurs
ev = run(B.compteurs_velo, fake(trous={today - dt.timedelta(days=6), today - dt.timedelta(days=7)}, cassé=3))
assert len(ev) == 1 and 'sur 105 compteurs' in ev[0]['c'], ev
# baisse : signal neutre
ev = run(B.compteurs_velo, fake(k_annee=0.9))
assert ev[0]['b'] == '−10 %' and ev[0]['pol'] == 'info', ev
# écart invraisemblable (compteurs en panne) : rien
assert run(B.compteurs_velo, fake(k_annee=0.2)) == []
# API vide : erreur notée dans le diagnostic (convention de cached), aucune fiche
try: run(B.compteurs_velo, lambda u, timeout=0: b'{"total_count":0,"results":[]}'); raise SystemExit('devait échouer')
except ValueError: pass
print('OK compteurs vélo')
