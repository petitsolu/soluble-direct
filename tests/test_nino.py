"""El Niño (Climate Pulse 2.0), sur le format réel du CSV relevé le 10 déc. 2026 : python3 tests/test_nino.py"""
import sys, os, tempfile, datetime as dt, json
ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B

HEAD = """# Title: ERA5 daily sea surface temperature, Nino 3.4 region
# Licence: CC-BY-4.0 (Creative Commons Attribution 4.0 International)
date,sst,clim_1991_2020,anom_1991_2020,rnino_anom_1991_2020,status
"""
def serie(fin, finale, record_recent=True):
    lignes, d = [], dt.date(1979, 1, 1)
    while d <= fin:
        a, r = 0.1, 0.1
        if d == dt.date(1982, 12, 29): a, r = 2.9852, 3.3932
        if d == dt.date(1997, 12, 1): a, r = 2.8, 2.9
        if record_recent and d == fin - dt.timedelta(days=2): a, r = 3.5470, 2.7211
        if d == fin: a, r = 3.5227, 2.6945
        lignes.append(f"{d},30.1,26.6,{a:.4f},{r:.4f},{'FINAL' if d < fin or finale else 'PRELIMINARY'}")
        d += dt.timedelta(days=1)
    return HEAD + '\n'.join(lignes) + '\n'

def run(txt):
    B.CACHE = tempfile.mkdtemp(); B.EV.clear()
    B.get = lambda url, timeout=0: txt.encode()
    B.el_nino({})
    assert len(B.EV) == 1, B.EV
    return B.EV[0]

e = run(serie(dt.date(2026, 12, 8), True))
print(e['p'], '|', e['b'], '|', e['t'], '|', e['c'], '|', e['w'])
assert e['b'] == '+3,52 °C' and e['w'] == '8 déc. 2026' and e['s'] == 'mo' and e['th'] == 'climat'
assert 'depuis 1979 (6 déc.)' in e['c'] and "reste sous l'épisode 1982-83 (+3,39 °C)" in e['c'], e['c']
assert len(e['c']) <= 200 and len(e['t']) <= 160

e = run(serie(dt.date(2026, 12, 8), False, record_recent=False))
print(e['c'])
assert e['b'] == '+3,52 °C' and 'Donnée provisoire' in e['c']

try:
    run(HEAD.replace('rnino_anom_1991_2020', 'autre') + '2026-12-08,30,26,3,2,FINAL\n'); raise SystemExit('aurait dû échouer')
except ValueError as x:
    print('format inattendu refusé :', x)
print('OK')
