"""Tests sur fichiers d exemple au format officiel : python3 tests/test_new.py"""
import sys, json, io, tempfile, datetime as dt, urllib.request
import os; ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
B.CACHE = tempfile.mkdtemp()
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
today = dt.date.today()
irve = 'nom_amenageur,id_pdc_itinerance,code_insee_commune,puissance_nominale,date_mise_en_service,nbre_pdc\n'
for i in range(300):
    d = today - dt.timedelta(days=i * 3)
    irve += f'A,FR{i},{"13055" if i % 3 else "69123"},{22 if i % 4 else 150000},{d.isoformat()},2\n'
irve += 'A,FRX,75056,7.4,,1\nA,FRY,75056,50,2031-01-01,1\n'
def fake_urlopen(req, timeout=0):
    assert req.full_url == B.IRVE
    return io.BytesIO(('﻿' + irve).encode())
urllib.request.urlopen = fake_urlopen
neuf = 'annee,date_mesure,geocode_country,libelle_country,type_energie,valeur,numerateur,denominateur\n'
for y, n, t in (('2019', 42806, 2186014), ('2024', 291000, 1696149), ('2025', 327094, 1605451)):
    neuf += f'{y},x,FR_METRO,,Electrique et hydrogène,0,{n},{t}\n{y},x,FR_METRO,,Essence - thermique,0,1,{t}\n'
parc = 'annee,date_mesure,geocode_country,libelle_country,carburant,valeur,numerateur,denominateur\n2025,x,FR_METRO,,Électrique,2.86,1111255,38845843\n2026,x,FR_METRO,,Électrique,3.56,1389024,39001252\n2026,x,FR_METRO_HORS_IDF,,Électrique,3,1,2\n'
dep = 'annee,date_mesure,geocode_departement,libelle_departement,type_energie,valeur,numerateur,denominateur\n2025,x,92,HdS,Electrique et hydrogène,0,30000,90000\n2025,x,13,BdR,Electrique et hydrogène,0,9000,50000\n2025,x,48,Loz,Electrique et hydrogène,0,100,800\n'
owid = 'Entity,Code,Year,Share of new cars that are electric\nNorway,NOR,2023,93\nNorway,NOR,2024,92\nGermany,DEU,2024,19\nFrance,FRA,2024,24\nPoland,POL,2024,5\nWorld,OWID_WRL,2024,22\nEuropean Union (27),,2024,22\nChina,CHN,2024,48\nIndia,IND,2024,2\nUnited States,USA,2024,10\n'
def fake(url, timeout=60, **kw):
    return {B.VP_NEUF: neuf, B.VP_PARC: parc, B.VP_NEUF_DEP: dep, B.OWID_EV: owid}[url].encode()
B.get = fake
for f in (B.bornes, B.voitures, B.ev_monde):
    n = len(B.EV); f(L); print('==', f.__name__, len(B.EV) - n)
for e in B.EV: print(e['s'], e['pol'], e['p'], '|', e['b'], '|', e['t'], '|', e['c'], '|', e['w'], e['x'] is not None)
