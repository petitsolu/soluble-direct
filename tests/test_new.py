"""Tests sur fichiers d exemple au format officiel : python3 tests/test_new.py"""
import sys, json, io, zipfile, gzip, os, tempfile, datetime as dt
import os; ICI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(ICI, '..', 'build'))
import build as B
B.CACHE = tempfile.mkdtemp()
L = json.load(open(os.path.join(ICI, '..', 'build', 'lookup.json'), encoding='utf-8'))
# faux fichiers au format documenté
enaf = 'idcom;idcomtxt;iddep;' + ';'.join(f'naf{y:02d}art{y+1:02d}' for y in range(11, 25)) + '\n'
for d, base in (('13', 900000), ('33', 1200000), ('01', 400000), ('75', 10)):
    enaf += f'{d}001;X;{d};' + ';'.join(str(int(base * (1 - 0.04 * (y - 11)))) for y in range(11, 25)) + '\n'
today = dt.date.today()
cat = 'cod_nat_catnat;cod_commune;lib_commune;num_risque_jo;lib_risque_jo;dat_deb;dat_fin;dat_pub_arrete;dat_pub_jo;dat_maj\n'
for i in range(40):
    d = today - dt.timedelta(days=i * 3)
    cat += f'X{i};{"13055" if i % 2 else "33063"};V;1;Inondations et/ou Coulées de Boue;2026-01-01;2026-01-02;{d};{d:%d/%m/%Y};x\n'
for a in range(2016, 2026):
    cat += f'Y;01001;V;1;Sécheresse;{a}-01-01;{a}-01-02;{a}-02-01;{a}-02-01;x\n'
zb = io.BytesIO(); z = zipfile.ZipFile(zb, 'w'); z.writestr('catnat_gaspar_20261201.csv', cat.encode('cp1252')); z.close()
velo_fr = 'annee,date_mesure,geocode_country,libelle_country,type_amenagement,valeur,numerateur,denominateur\n'
for y, k in (('2025', 1.0), ('2026', 1.06)):
    for t, km in (('pistes cyclables', 37217), ('voies vertes', 24312), ('autre', 21646), ('bandes cyclables', 14983)):
        velo_fr += f'{y},{y}-01-01,FR_METRO,,{t},0,{km*k},65846255\n'
velo_dep = 'annee,date_mesure,geocode_departement,libelle_departement,type_amenagement,valeur,numerateur,denominateur\n'
for d, a in (('13', 100), ('33', 300), ('35', 50)):
    velo_dep += f'2025,x,{d},n,pistes cyclables,0,{a},1\n2026,x,{d},n,pistes cyclables,{0},{a*1.2},1\n'
abc = 'index;code_geographique;libelle_geographique;nom;annee_debut;avancement\n0;01004;Ambérieu;ABC d\'Ambérieu;2014;Fini\n1;13055;Marseille;ABC de Marseille;2026;En cours\n2;33063;Bordeaux;ABC de Bordeaux;2025;En cours\n'
ss = 'Code_region,annee,indicateur,unite_de_compte,nombre\n11,2024,Violences physiques intrafamiliales,Victime,44000\n11,2025,Violences physiques intrafamiliales,Victime,47170\n93,2025,Violences physiques intrafamiliales,Victime,10000\n93,2024,Violences physiques intrafamiliales,Victime,9000\n11,2025,Violences sexuelles,Victime,23624\n11,2024,Violences sexuelles,Victime,22071\n'
wiki = {'items': [{'timestamp': (today - dt.timedelta(days=60 - i)).strftime('%Y%m%d00'), 'views': 3000 + i * 10} for i in range(60)]}
def fake(url, timeout=60, **kw):
    if url == B.ENAF: return enaf.encode()
    if url == B.GASPAR: return zb.getvalue()
    if url == B.VELO_FR: return velo_fr.encode()
    if url == B.VELO_DEP: return gzip.compress(velo_dep.encode())
    if url == B.ABC: return abc.encode()
    if url == B.SSMSI: return ss.encode()
    if 'wikimedia' in url: return json.dumps(wiki).encode()
    raise AssertionError(url)
real = B.get
for f in (B.artificialisation, B.catnat, B.cyclable, B.atlas_biodiversite, B.violences, B.wikipedia, B.faits_annuels):
    B.get = fake; n = len(B.EV); f(L)
    print('==', f.__name__, len(B.EV) - n)
B.get = real; n = len(B.EV); B.plans_climat(L); print('== plans_climat (réel)', len(B.EV) - n)
for e in B.EV: print(e['th'], e['pol'], e['p'], '|', e['b'], '|', e['t'], '|', e['c'], '|', e['w'], e['x'] is not None)
