#!/usr/bin/env python3
"""Fabrique site/data.json à partir des données publiques.

Lancé toutes les 15 minutes par GitHub Actions. Bibliothèque standard
uniquement (aucune dépendance à installer). Aucune clé, sauf une, facultative :
les clés gratuites RTE (Écowatt : secrets GitHub RTE_ID et RTE_SECRET) et Météo-France (vigilance :
secret METEOFRANCE_KEY), jamais écrites dans le dépôt.

Sources :
  - RTE éCO2mix national et régional, temps réel (ODRÉ, Licence Ouverte 2.0)
  - RTE part des EnR et intensité CO2, temps réel (ODRÉ, Licence Ouverte 2.0)
  - Registre national des installations de production (ODRÉ, Licence Ouverte 2.0)
  - Our World in Data énergie (Ember) et CO2 (Global Carbon Project), CC BY 4.0
"""
import csv, collections, datetime as dt, gzip, io, json, math, os, random, re, signal, statistics, sys, urllib.parse, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, '..', 'site')
CACHE = os.path.join(HERE, 'cache')
ODRE = 'https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/'
OWID_E = 'https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv'
OWID_C = 'https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv'
MAX_BYTES = 40_000_000          # garde-fou : on refuse une réponse anormalement grosse
UA = 'csoluble-direct/1.0 (+https://csoluble.media)'
KINDS = {'vigilance', 'covoit', 'crue', 'air', 'cantine', 'salaire', 'ecowatt', 'solaire', 'eolien', 'eau', 'bio', 'stockage', 'sobriete', 'ecart', 'riviere', 'logement', 'espece', 'train', 'nappe', 'reemploi', 'enr', 'co2', 'secheresse', 'temperature', 'banquise', 'feu', 'sol', 'catnat', 'plan', 'foret', 'velo', 'atlas', 'ecoute', 'lecture', 'borne', 'voiture', 'micro', 'parite', 'champ', 'pesticide', 'pollen', 'avalanche'}
THEMES = {'air', 'energie', 'eau', 'vivant', 'logement', 'mobilite', 'reemploi', 'climat', 'territoires', 'violences', 'egalite', 'alimentation', 'societe'}
POLS = {'go', 'no', 'info'}

# ---------------------------------------------------------------- réseau
DEAD = set()  # hôtes injoignables pendant ce passage : on n'insiste pas, on passe à la source suivante
def get(url, timeout=60, cap=MAX_BYTES):
    assert url.startswith('https://'), url
    host = urllib.parse.urlparse(url).hostname
    if host in DEAD:
        raise ConnectionError(f'{host} injoignable')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read(cap + 1)
                if len(data) > cap:
                    raise ValueError('réponse trop volumineuse')
                return data
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (400, 401, 403, 404): break
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            err = e
            msg = str(e)
            if 'Tunnel connection failed' in msg or 'Name or service not known' in msg or 'nodename nor servname' in msg:
                DEAD.add(host); break  # hôte bloqué ou inexistant : inutile d'insister
            if isinstance(e, TimeoutError) or 'timed out' in msg:
                DEAD.add(host); break  # hôte qui ne répond plus : on ne l'attend pas pour chacune de ses adresses
            import time; time.sleep(3 * (attempt + 1))  # coupure passagère : on patiente puis on réessaie
        except Exception as e:
            err = e
    raise err

def odre(ds, where, select=None):
    q = {'where': where}
    if select: q['select'] = select
    return json.loads(get(ODRE + ds + '/exports/json?' + urllib.parse.urlencode(q)))

def cached(name, max_age_h, fn):
    """Les données lentes (annuelles, trimestrielles) ne sont retéléchargées qu'une fois par semaine."""
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, name)
    now = dt.datetime.now().timestamp()
    # l'heure de récolte est écrite DANS le fichier : une copie (git, cache GitHub) change la date du fichier, pas ce champ
    try:
        box = json.load(open(p, encoding='utf-8'))
        if isinstance(box, dict) and set(box) == {'_t', 'v'} and now - box['_t'] < max_age_h * 3600:
            return box['v']
    except (OSError, ValueError):
        pass
    val = fn()
    if not val:  # un résultat vide n'est jamais mis en cache : on réessaiera au prochain passage
        raise ValueError(f'{name} : aucune donnée reçue')
    tmp = p + '.tmp'
    json.dump({'_t': now, 'v': val}, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, p)
    return val

# ---------------------------------------------------------------- mise en forme
PARIS = dt.timezone(dt.timedelta(hours=1))  # heure d'hiver ; voir to_paris()
def to_paris(iso):
    t = dt.datetime.fromisoformat(iso)
    # heure d'été du dernier dimanche de mars au dernier dimanche d'octobre
    y = t.year
    def last_sunday(m):
        d = dt.datetime(y, m, 31 if m in (3, 10) else 30, tzinfo=dt.timezone.utc)
        return d - dt.timedelta(days=(d.weekday() + 1) % 7)
    off = 2 if last_sunday(3).replace(hour=1) <= t < last_sunday(10).replace(hour=1) else 1
    return t.astimezone(dt.timezone(dt.timedelta(hours=off)))
def hh(iso):
    t = to_paris(iso); return f"{t.hour}h{t.minute:02d}" if t.minute else f"{t.hour}h"
MOIS_LONG = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
def dfr(d):
    y, m, j = map(int, d[:10].split('-')); return f"{'1er' if j == 1 else j} {MOIS[m-1]} {y}"
def jour(iso):
    t = to_paris(iso); return f"{t.day} {MOIS[t.month-1]}"
def fr(n, d=0):
    return f"{n:,.{d}f}".replace(',', ' ').replace('.', ',')
def num(v):
    try:
        x = float(v); return x if math.isfinite(x) else 0.0
    except (TypeError, ValueError):
        return 0.0

def coupe(t, n):
    """Raccourcit au dernier mot entier, avec des points de suspension."""
    return t if len(t) <= n else t[:n - 1].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'

EV = []
def add(s, k, place, big, text, ctx, src, when, xy=None, hl=None, th='energie', pol=None, u=None):
    assert k in KINDS and th in THEMES and s in ('fr', 'eu', 'mo', 'po')
    pol = pol or ('no' if k == 'ecart' else 'go')
    assert pol in POLS
    import hashlib
    big, text, ctx = str(big), str(text), str(ctx)
    if not src or not when:  # pas de source ou pas de date : pas de signal
        print('signal écarté (source ou date manquante) :', place, file=sys.stderr); return
    if len(big) > 14:  # un chiffre coupé serait faux : on n'affiche pas le signal
        print('signal écarté (chiffre trop long) :', big, place, file=sys.stderr); return
    if big.endswith('%'):
        try:
            v = float(big.rstrip(' %').replace('−', '-').replace('+', '').replace(' ', '').replace(',', '.'))
            if not big.startswith(('+', '−', '-')) and not 0 <= v <= 1000: raise ValueError  # un débit peut dépasser 100 % de la normale
        except ValueError:
            print('signal écarté (pourcentage invraisemblable) :', big, place, file=sys.stderr); return
    text, ctx = coupe(text, 160), coupe(ctx, 200)
    eid = hashlib.sha1(f"{s}|{place}|{text}|{when}".encode()).hexdigest()[:8]
    if any(e['id'] == eid for e in EV[-50:]): return  # doublon exact
    EV.append({'id': eid, 'th': th, 'pol': pol, 's': s, 'k': k, 'p': place[:80], 'b': big[:14], 't': text[:160], 'c': ctx[:200],
               'src': src[:120], 'w': when[:40], 'x': xy[0] if xy else None, 'y': xy[1] if xy else None, 'hl': hl})
    if u and u.startswith('https://csoluble.media/'): EV[-1]['u'] = u[:300]

# ---------------------------------------------------------------- FRANCE
def france(L):
    now = dt.datetime.now(dt.timezone.utc)
    since = (now - dt.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%S+00:00')
    reg = odre('eco2mix-regional-tr', f'date_heure>="{since}" and consommation is not null')
    by = collections.defaultdict(list)
    for r in reg: by[r['code_insee_region']].append(r)
    SRC = 'RTE éCO2mix régional, temps réel'
    for code, rows in by.items():
        if code not in L['reg']: continue
        rows.sort(key=lambda r: r['date_heure'])
        xy, hl, last = L['reg'][code], 'R' + code, rows[-1]
        name = last['libelle_region']
        r = max(rows, key=lambda r: num(r['tco_solaire']))
        if num(r['tco_solaire']) >= 4:
            add('fr', 'solaire', name, f"{fr(num(r['tco_solaire']))} %",
                f"À {hh(r['date_heure'])}, le soleil couvrait {fr(num(r['tco_solaire']))} % de la consommation d'électricité de la région.",
                f"{fr(num(r['solaire']))} MW d'électricité solaire à ce moment-là. La nuit, zéro.", SRC, f"{jour(r['date_heure'])}, {hh(r['date_heure'])}", xy, hl)
        r = max(rows, key=lambda r: num(r['tco_eolien']))
        if num(r['tco_eolien']) >= 4:
            add('fr', 'eolien', name, f"{fr(num(r['tco_eolien']))} %",
                f"Pic du vent sur 24 h, à {hh(r['date_heure'])} : {fr(num(r['tco_eolien']))} % des besoins en électricité de la région.",
                f"{fr(num(r['eolien']))} MW d'électricité éolienne. Au plus calme : {fr(min(num(x['eolien']) for x in rows))} MW.", SRC, f"{jour(r['date_heure'])}, {hh(r['date_heure'])}", xy, hl)
        if num(last['tco_hydraulique']) >= 10:
            add('fr', 'eau', name, f"{fr(num(last['tco_hydraulique']))} %",
                f"Barrages et rivières couvrent {fr(num(last['tco_hydraulique']))} % de la consommation d'électricité de la région en ce moment.",
                f"{fr(num(last['hydraulique']))} MW d'hydraulique.", SRC, f"{jour(last['date_heure'])}, {hh(last['date_heure'])}", xy, hl)
        r = max(rows, key=lambda r: num(r['destockage_batterie']))
        if num(r['destockage_batterie']) >= 10:
            add('fr', 'stockage', name, f"{fr(num(r['destockage_batterie']))} MW",
                f"À {hh(r['date_heure'])}, des batteries ont rendu au réseau l'électricité stockée plus tôt.",
                "Le stockage déplace l'électricité vers les heures où elle manque.", SRC, f"{jour(r['date_heure'])}, {hh(r['date_heure'])}", xy, hl)
        c = num(last['consommation'])
        if c > 0:
            imp = num(last['ech_physiques']) / c * 100
            if imp >= 40:
                add('fr', 'ecart', name, f"{fr(imp)} %",
                    f"Part de l'électricité consommée dans la région qui vient d'ailleurs, en ce moment.",
                    f"{fr(c)} MW consommés, {fr(num(last['ech_physiques']))} MW importés.", SRC, f"{jour(last['date_heure'])}, {hh(last['date_heure'])}", xy, hl)
        r = max(rows, key=lambda r: num(r['tco_thermique']))
        if num(r['tco_thermique']) >= 12:
            add('fr', 'ecart', name, f"{fr(num(r['tco_thermique']))} %",
                f"À {hh(r['date_heure'])}, les centrales fossiles de la région produisaient l'équivalent de cette part de ses besoins en électricité.",
                "Surtout du gaz : la part du mix qui émet du CO₂.", SRC, f"{jour(r['date_heure'])}, {hh(r['date_heure'])}", xy, hl)

    nat = sorted([r for r in odre('eco2mix-national-tr', f'date_heure>="{since}"') if r.get('consommation')], key=lambda r: r['date_heure'])
    if nat:
        SRC = 'RTE éCO2mix national, temps réel'
        N = nat[-1]; co2 = [num(r['taux_co2']) for r in nat if r.get('taux_co2')]
        add('fr', 'sobriete', 'France entière', f"{fr(num(N['taux_co2']))} g",
            "de CO₂ par kWh d'électricité produit en France, en ce moment.",
            f"Sur 24 h : de {fr(min(co2))} à {fr(max(co2))} g.", SRC, f"{jour(N['date_heure'])}, {hh(N['date_heure'])}")
        r = max(nat, key=lambda r: num(r['solaire']))
        if num(r['solaire']) > 0:
            add('fr', 'solaire', 'France entière', f"{fr(num(r['solaire']))} MW",
                f"d'électricité solaire au plus fort des dernières 24 h, à {hh(r['date_heure'])}.",
                f"{fr(num(r['solaire'])/num(r['consommation'])*100)} % de la consommation d'électricité du moment.", SRC, f"{jour(r['date_heure'])}, {hh(r['date_heure'])}")
        if num(N['ech_physiques']) < 0:
            add('fr', 'sobriete', 'France entière', f"{fr(-num(N['ech_physiques']))} MW",
                "d'électricité exportés vers les pays voisins en ce moment.", "La France produit plus qu'elle ne consomme.", SRC, f"{jour(N['date_heure'])}, {hh(N['date_heure'])}")
        # part fossile de la PRODUCTION (consommation − échanges) : quand la France exporte, rapporter au seul
        # « consommé en France » gonflerait la part, une partie de cette électricité partant à l'étranger
        prod = num(N['consommation']) - num(N['ech_physiques'])
        fos = (num(N['gaz']) + num(N['fioul']) + num(N['charbon'])) / prod * 100
        def an_passe():
            y = dt.date.today().year - 1
            q = urllib.parse.urlencode({'where': f'date_heure>="{y}-01-01" and date_heure<"{y + 1}-01-01" and consommation is not null',
                                        'select': 'avg(gaz) as g, avg(fioul) as f, avg(charbon) as c, avg(consommation) as k, avg(ech_physiques) as e'})
            r = (json.loads(get(ODRE + 'eco2mix-national-cons-def/records?' + q)).get('results') or [{}])[0]  # une seule ligne agrégée
            pr = num(r.get('k')) - num(r.get('e'))
            return {'annee': y, 'part': (num(r.get('g')) + num(r.get('f')) + num(r.get('c'))) / pr * 100, 'charbon': num(r.get('c')) / pr * 100}
        try: A = cached('fossile-annee-v2.json', 24 * 30, an_passe)
        except Exception: A = {}
        repere = (f" Sur toute l'année {A['annee']} : {fr(A['part'], 1)} %, dont {fr(A['charbon'], 1)} % de charbon."
                  if A.get('part') and 0 < A['part'] < 50 and A.get('charbon') is not None else '')
        pc = lambda k: fr(num(N[k]) / prod * 100, 1)
        add('fr', 'ecart', 'France entière', f"{fr(fos)} %",
            f"de l'électricité produite en France à {hh(N['date_heure'])} venait du gaz, du fioul et du charbon.",
            f"Gaz {fr(num(N['gaz']))} MW ({pc('gaz')} %), charbon {fr(num(N['charbon']))} MW ({pc('charbon')} %), fioul {fr(num(N['fioul']))} MW ({pc('fioul')} %).{repere}", SRC, f"{jour(N['date_heure'])}, {hh(N['date_heure'])}")
    enr = sorted(odre('part-enr-intensite-ges-conso-tr', f'date_heure_utc>="{since}"'), key=lambda r: r['date_heure_utc'])
    if enr:
        E = enr[-1]
        add('fr', 'eau', 'France entière', f"{fr(num(E['part_enr_conso']))} %",
            "d'énergies renouvelables dans l'électricité consommée en France.",
            f"Entre {fr(min(num(r['part_enr_conso']) for r in enr))} et {fr(max(num(r['part_enr_conso']) for r in enr))} % sur 24 h. Le nucléaire fait l'essentiel du reste.",
            'RTE, part des EnR, temps réel', f"{jour(E['date_heure_utc'])}, {hh(E['date_heure_utc'])}")

    # installations mises en service depuis le 1er janvier (registre, mis à jour chaque trimestre)
    year = now.year
    inst = cached(f'registre-{year}.json', 24 * 7, lambda: odre(
        'registre-national-installation-production-stockage-electricite-agrege',
        f'datemiseenservice_date>="{year}-01-01" and puismaxinstallee>=500',
        'commune,codeinseecommune,departement,region,filiere,puismaxinstallee,datemiseenservice_date,nominstallation'))
    if len(inst) < 20 and now.month <= 4:  # début d'année : on garde l'année précédente
        year -= 1
        inst = cached(f'registre-{year}.json', 24 * 30, lambda: odre(
            'registre-national-installation-production-stockage-electricite-agrege',
            f'datemiseenservice_date>="{year}-01-01" and datemiseenservice_date<"{year+1}-01-01" and puismaxinstallee>=500',
            'commune,codeinseecommune,departement,region,filiere,puismaxinstallee,datemiseenservice_date,nominstallation'))
    SRC = 'Registre national des installations (Enedis, RTE)'
    LAB = {'Solaire': ('solaire', 'Centrale solaire'), 'Eolien': ('eolien', 'Parc éolien'),
           'Hydraulique': ('eau', 'Centrale hydraulique'), 'Bioénergies': ('bio', 'Centrale biomasse ou biogaz'),
           'Stockage non hydraulique': ('stockage', 'Batteries')}
    for fil, n in [('Eolien', 40), ('Hydraulique', 6), ('Bioénergies', 6), ('Stockage non hydraulique', 18), ('Solaire', 60)]:
        xs = sorted([x for x in inst if x.get('filiere') == fil and x.get('codeinseecommune') in L['com']], key=lambda x: -num(x['puismaxinstallee']))
        seen = set()
        for x in xs:
            if x['codeinseecommune'] in seen: continue
            seen.add(x['codeinseecommune'])
            if len(seen) > n: break
            k, lab = LAB[fil]; p = num(x['puismaxinstallee']) / 1000
            nm = x.get('nominstallation') or ''
            add('fr', k, f"{x['commune']} ({x['departement']})", f"{fr(p, 1 if p < 10 else 0)} MW",
                f"{lab} {'mis' if lab == 'Parc éolien' else 'mises' if lab == 'Batteries' else 'mise'} en service le {dfr(x['datemiseenservice_date'])}.",
                f"Région {x['region']}." + (f" Nom déclaré : {nm.title()}." if nm and nm != 'Confidentiel' else ''),
                SRC, dfr(x['datemiseenservice_date']), L['com'][x['codeinseecommune']])
    tot = collections.Counter(); cnt = collections.Counter()
    for x in inst:
        if x.get('filiere') in LAB: tot[x['filiere']] += num(x['puismaxinstallee']); cnt[x['filiere']] += 1
    last = max((x['datemiseenservice_date'] for x in inst), default=None)
    for fil, mw in tot.items():
        k, lab = LAB[fil]
        add('fr', k, 'France entière', f"{fr(mw/1000)} MW",
            {'solaire': 'de solaire raccordés', 'eolien': "d'éolien raccordés", 'eau': "d'hydraulique raccordés",
             'bio': 'de bioénergies raccordés', 'stockage': 'de batteries raccordées'}[k] + f" au réseau électrique en {year} (installations de plus de 500 kW).",
            f"{cnt[fil]} installations recensées" + (f", jusqu'au {dfr(last)}." if last else '.'), SRC, str(year))

# ---------------------------------------------------------------- EUROPE et MONDE
def owid():
    def slim(url, fields):
        out = collections.defaultdict(dict)
        txt = get(url, timeout=120).decode('utf-8')
        for r in csv.DictReader(io.StringIO(txt)):
            y = int(r['year'])
            if y in (1990, 2015) or y >= 2022:
                out[r['country']][str(y)] = {f: r.get(f) for f in fields}
        return out
    return {'en': slim(OWID_E, ['renewables_share_elec', 'solar_share_elec', 'wind_share_elec', 'hydro_share_elec', 'fossil_share_elec', 'coal_share_elec']),
            'co': slim(OWID_C, ['co2'])}

def monde(L):
    D = cached('owid.json', 24 * 7, owid)
    en, co = D['en'], D['co']
    def g(d, c, y, f):
        v = d.get(c, {}).get(str(y), {}).get(f)
        try: return float(v)
        except (TypeError, ValueError): return None
    Y = max(int(y) for y, v in en.get('World', {}).items() if v.get('renewables_share_elec'))
    S = f'Our World in Data (Ember), {Y}'
    SC = 'Our World in Data (Global Carbon Project)'
    YC = max(int(y) for y, v in co.get('World', {}).items() if v.get('co2'))
    for c, P in L['pays'].items():
        for s in ('eu', 'mo'):
            if P['scales'] not in (s, 'both'): continue
            r25, r15 = g(en, c, Y, 'renewables_share_elec'), g(en, c, 2015, 'renewables_share_elec')
            if r25 is None: continue
            so, so15 = g(en, c, Y, 'solar_share_elec'), g(en, c, 2015, 'solar_share_elec')
            wi, hy = g(en, c, Y, 'wind_share_elec'), g(en, c, Y, 'hydro_share_elec')
            fo, coal = g(en, c, Y, 'fossil_share_elec'), g(en, c, Y, 'coal_share_elec')
            out = []
            if so is not None and so15 is not None and so - so15 >= 5:
                out.append(('solaire', f"{fr(so)} %", f"de l'électricité vient du soleil en {Y}.", f"C'était {fr(so15, 1)} % en 2015."))
            if wi and wi >= 15:
                out.append(('eolien', f"{fr(wi)} %", f"de l'électricité vient du vent en {Y}.", f"Toutes renouvelables : {fr(r25)} %."))
            if hy and hy >= 40:
                out.append(('eau', f"{fr(hy)} %", f"de l'électricité vient de l'hydraulique en {Y}.", "Une ressource qui dépend des pluies et de la neige."))
            if r15 is not None and r25 - r15 >= 15 and not out:
                out.append(('solaire' if (so or 0) > (wi or 0) else 'eolien', f"{fr(r25)} %", f"d'électricité renouvelable en {Y}.", f"Contre {fr(r15)} % en 2015."))
            c1, c0 = g(co, c, YC, 'co2'), g(co, c, 1990, 'co2')
            if s == 'eu' and c1 and c0 and c1 < c0 * 0.6:
                out.append(('sobriete', f"−{fr((1-c1/c0)*100)} %", f"d'émissions de CO₂ entre 1990 et {YC}.", f"{fr(c0)} Mt en 1990, {fr(c1)} Mt en {YC}."))
            gap = None
            if coal and coal >= 25:
                gap = ('ecart', f"{fr(coal)} %", f"de l'électricité vient encore du charbon en {Y}.", f"Fossiles au total : {fr(fo)} %.")
            elif fo and fo >= 55:
                gap = ('ecart', f"{fr(fo)} %", f"de l'électricité vient encore des fossiles en {Y}.", f"Renouvelables : {fr(r25)} %.")
            elif s == 'mo' and c1 and c0 and c1 > c0 * 2.5 and c1 > 150:
                gap = ('ecart', f"×{fr(c1/c0, 1)}", f"les émissions de CO₂ depuis 1990.", f"{fr(c0)} Mt en 1990, {fr(c1)} Mt en {YC}.")
            out = out[:2] + ([gap] if gap else [])
            for k, big, t, ctx in out:
                co2 = 'CO₂' in t
                add(s, k, P['fr'], big, t, ctx, SC if co2 else S, f'1990-{YC}' if co2 else str(Y), P[s], P[s + '_id'])
    w = lambda f, y: g(en, 'World', y, f)
    add('mo', 'solaire', 'Monde', f"{fr(w('solar_share_elec', Y), 1)} %", f"de l'électricité mondiale vient du soleil en {Y}.",
        f"{fr(w('solar_share_elec', 2015), 1)} % en 2015.", S, str(Y))
    add('mo', 'eolien', 'Monde', f"{fr(w('renewables_share_elec', Y))} %", f"d'électricité renouvelable dans le monde en {Y}.",
        f"Contre {fr(w('renewables_share_elec', 2015))} % en 2015.", S, str(Y))
    add('mo', 'ecart', 'Monde', f"{fr(w('fossil_share_elec', Y))} %", f"de l'électricité mondiale reste fossile en {Y}.",
        f"Dont {fr(w('coal_share_elec', Y))} % de charbon.", S, str(Y))
    add('mo', 'ecart', 'Monde', f"{fr(g(co, 'World', YC, 'co2')/1000, 1)} Gt", f"de CO₂ émises par les activités humaines en {YC}.",
        f"{fr(g(co, 'World', 2015, 'co2')/1000, 1)} Gt en 2015.", SC, str(YC))
    u = 'European Union (27)'
    add('eu', 'eolien', 'Union européenne', f"{fr(g(en, u, Y, 'renewables_share_elec'))} %", f"d'électricité renouvelable dans l'UE en {Y}.",
        f"Contre {fr(g(en, u, 2015, 'renewables_share_elec'))} % en 2015.", S, str(Y))
    add('eu', 'sobriete', 'Union européenne', f"−{fr((1-g(co, u, YC, 'co2')/g(co, u, 1990, 'co2'))*100)} %", f"d'émissions de CO₂ dans l'UE entre 1990 et {YC}.",
        "Objectif européen : −55 % de gaz à effet de serre nets en 2030.", SC, f'1990-{YC}')
    add('eu', 'ecart', 'Union européenne', f"{fr(g(en, u, Y, 'fossil_share_elec'))} %", f"de l'électricité de l'UE reste fossile en {Y}.",
        f"Dont {fr(g(en, u, Y, 'coal_share_elec'))} % de charbon.", S, str(Y))


# ---------------------------------------------------------------- projection France (identique à d3 geoConicConformal du fond de carte)
def proj_fr(L, lon, lat):
    P = L['proj']
    y0, y1 = (math.radians(v) for v in P['par'])
    tany = lambda y: math.tan((math.pi / 2 + y) / 2)
    n = math.log(math.cos(y0) / math.cos(y1)) / math.log(tany(y1) / tany(y0))
    f = math.cos(y0) * tany(y0) ** n / n
    x, y = math.radians(lon + P['rot'][0]), math.radians(lat)
    r = f / tany(y) ** n
    X, Y = r * math.sin(n * x), f - r * math.cos(n * x)
    return [round(X * P['k'] + P['t'][0], 1), round(P['t'][1] - Y * P['k'], 1)]

def in_fr(xy):
    return xy and 0 <= xy[0] <= 600 and 0 <= xy[1] <= 600

# ---------------------------------------------------------------- EAU : débit des rivières comparé à la normale du moment
HUBEAU = 'https://hubeau.eaufrance.fr/api/v2/hydrometrie/'
RIVIERES = [  # (cours d'eau, mot du nom de station) ; la première station qui répond est retenue
    ('Seine', 'Paris'), ('Loire', 'Orléans'), ('Loire', 'Saumur'), ('Rhône', 'Beaucaire'), ('Rhône', 'Lyon'),
    ('Garonne', 'Tonneins'), ('Garonne', 'Toulouse'), ('Dordogne', 'Bergerac'), ('Lot', 'Cahors'), ('Tarn', 'Albi'),
    ('Allier', 'Vichy'), ('Marne', 'Gournay'), ('Oise', 'Creil'), ('Meuse', 'Chooz'), ('Moselle', 'Toul'),
    ('Saône', 'Mâcon'), ('Doubs', 'Besançon'), ('Isère', 'Grenoble'), ('Durance', 'Cadarache'), ('Var', 'Malaussène'),
    ('Hérault', 'Agde'), ('Aude', 'Carcassonne'), ('Adour', 'Dax'), ('Vienne', 'Châtellerault'), ('Charente', 'Chaniers'),
    ('Vilaine', 'Rennes'), ('Orne', 'Caen'), ('Somme', 'Abbeville'), ('Ill', 'Strasbourg'), ('Gave de Pau', 'Orthez'),
    ('Ariège', 'Foix'), ('Cher', 'Tours'), ('Huveaune', 'Aubagne'), ('Ardèche', 'Vallon'), ('Gardon', 'Russan'),
]
def hubeau(path, **q):
    return json.loads(get(HUBEAU + path + '?' + urllib.parse.urlencode(q), timeout=60))

def stations():
    out = []
    for riv, ville in RIVIERES:
        try:
            d = hubeau('referentiel/stations', libelle_station=ville, en_service='true', format='json', size=20)
        except Exception:
            continue
        for st in d.get('data', []):
            if riv.lower() not in (st.get('libelle_cours_eau') or '').lower(): continue
            if (st.get('date_ouverture_station') or '9999') > '2010': continue
            out.append({'code': st['code_station'], 'nom': st['libelle_station'], 'riv': riv,
                        'lon': st['longitude_station'], 'lat': st['latitude_station']})
            break
    return out

def normales(sts):
    """Médiane des débits moyens journaliers sur 2014-2025, jour de l'année par jour de l'année."""
    out = {}
    for st in sts:
        try:
            d = hubeau('obs_elab', code_entite=st['code'], grandeur_hydro_elab='QmnJ',
                       date_debut_obs_elab='2014-01-01', date_fin_obs_elab='2025-12-31', size=20000)
        except Exception:
            continue
        by = collections.defaultdict(list)
        for o in d.get('data', []):
            v = o.get('resultat_obs_elab')
            if v is None: continue
            doy = dt.date.fromisoformat(o['date_obs_elab'][:10]).timetuple().tm_yday
            by[doy].append(v)
        if len(by) > 300: out[st['code']] = {str(k): v for k, v in by.items()}
    return out

def eau(L):
    sts = cached('stations.json', 24 * 30, stations)
    norm = cached('normales.json', 24 * 30, lambda: normales(sts))
    today = dt.datetime.now(dt.timezone.utc)
    doy = today.timetuple().tm_yday
    SRC = "Hub'Eau, hydrométrie (Vigicrues, DREAL)"
    for st in sts:
        N = norm.get(st['code'])
        if not N: continue
        win = [v for d in range(doy - 10, doy + 11) for v in N.get(str((d - 1) % 366 + 1), [])]
        if len(win) < 60: continue
        win.sort(); med = win[len(win) // 2]
        try:
            d = hubeau('observations_tr', code_entite=st['code'], grandeur_hydro='Q', size=500,
                       date_debut_obs=(today - dt.timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%SZ'))
        except Exception:
            continue
        obs = max(d.get('data') or [{}], key=lambda o: o.get('date_obs', ''), default=None)
        if not obs or obs.get('resultat_obs') is None: continue
        if not obs or med <= 0: continue
        q, ratio = obs['resultat_obs'], obs['resultat_obs'] / med
        when = to_paris(obs['date_obs'].replace('Z', '+00:00'))
        if (today - when).total_seconds() > 6 * 3600: continue
        xy = proj_fr(L, st['lon'], st['lat'])
        if not in_fr(xy): continue
        m3 = q / 1000
        lab = st['nom'].split(' à ')[0]
        lab = lab[0].lower() + lab[1:]
        place = st['nom'].split(' - ')[0].split(' [')[0]
        if ratio < 0.5:
            pol, txt = 'no', f"de son débit habituel pour la saison : {lab} est en basses eaux."
        elif ratio > 2.5:
            pol, txt = 'info', f"de son débit habituel pour la saison : {lab} est en hautes eaux."
        else:
            pol, txt = 'info', "de son débit habituel pour la saison."
        add('fr', 'riviere', place, f"{fr(ratio * 100)} %", txt,
            f"{fr(m3, 1 if m3 < 10 else 0)} m³/s en ce moment, contre {fr(med / 1000, 1 if med < 10000 else 0)} m³/s en médiane 2014-2025 à cette période.",
            SRC, f"{when.day} {MOIS[when.month-1]}, {when.hour}h{when.minute:02d}", xy, th='eau', pol=pol)

# ---------------------------------------------------------------- LOGEMENT : diagnostics de performance énergétique (ADEME)
DPE = 'https://data.ademe.fr/data-fair/api/v1/datasets/meg-83tjwtg8dyz4vv7h1dqe/values_agg?'
def logement(L):
    end = dt.date.today() - dt.timedelta(days=1)
    start = end - dt.timedelta(days=29)
    qs = f"date_etablissement_dpe:[{start} TO {end}]"
    SRC = 'ADEME, DPE logements existants'
    WHEN = f"{start.day} {MOIS[start.month-1]} – {end.day} {MOIS[end.month-1]} {end.year}"
    CAVEAT = "Les DPE sont surtout faits lors d'une vente ou d'une location : un échantillon, pas tout le parc."
    nat = json.loads(get(DPE + urllib.parse.urlencode({'field': 'etiquette_dpe', 'qs': qs, 'agg_size': 10})))
    tot = sum(a['total'] for a in nat['aggs']) or 1
    c = {a['value']: a['total'] for a in nat['aggs']}
    ab, fg = (c.get('A', 0) + c.get('B', 0)) / tot * 100, (c.get('F', 0) + c.get('G', 0)) / tot * 100
    ab_nat = ab
    add('fr', 'logement', 'France entière', f"{fr(ab, 1)} %", "des logements diagnostiqués en 30 jours sont classés A ou B.",
        f"{fr(tot)} DPE établis. {CAVEAT}", SRC, WHEN, th='logement', pol='info')
    add('fr', 'logement', 'France entière', f"{fr(fg, 1)} %", "des logements diagnostiqués en 30 jours sont des passoires (F ou G).",
        f"{fr(c.get('G', 0))} classés G, la pire étiquette. {CAVEAT}", SRC, WHEN, th='logement', pol='no')
    dep = json.loads(get(DPE + urllib.parse.urlencode({'field': 'code_departement_ban;etiquette_dpe', 'qs': qs, 'agg_size': '110;8'})))
    rows = []
    for a in dep['aggs']:
        code = a['value']
        if code not in L['dep'] or a['total'] < 300: continue
        cc = {b['value']: b['total'] for b in a.get('aggs', [])}
        rows.append((code, a['total'], (cc.get('A', 0) + cc.get('B', 0)) / a['total'] * 100, (cc.get('F', 0) + cc.get('G', 0)) / a['total'] * 100))
    for code, n, ab, fg in sorted(rows, key=lambda r: -r[2])[:8]:
        D = L['dep'][code]
        add('fr', 'logement', D['n'], f"{fr(ab, 1)} %", "des logements diagnostiqués ce mois-ci sont classés A ou B.",
            f"Sur {fr(n)} DPE ; moyenne nationale {fr(ab_nat, 1)} %. {CAVEAT}", SRC, WHEN, D['xy'], th='logement', pol='go')
    for code, n, ab, fg in sorted(rows, key=lambda r: -r[3])[:8]:
        D = L['dep'][code]
        add('fr', 'logement', D['n'], f"{fr(fg, 1)} %", "des logements diagnostiqués ce mois-ci sont des passoires (F ou G).",
            f"Sur {fr(n)} DPE. {CAVEAT}", SRC, WHEN, D['xy'], th='logement', pol='no')

# ---------------------------------------------------------------- VIVANT : observations naturalistes (GBIF)
GBIF = 'https://api.gbif.org/v1/occurrence/search?'
MENACE = {'EX', 'EW', 'CR', 'EN', 'VU', 'NT', 'DD'}  # menacées, quasi menacées ou mal connues : jamais affichées
SENSIBLES = {'Aves', 'Reptilia', 'Amphibia', 'Squamata', 'Testudines', 'Crocodylia'}
GROUPE = {'Aves': 'Oiseau', 'Insecta': 'Insecte', 'Magnoliopsida': 'Plante', 'Liliopsida': 'Plante', 'Polypodiopsida': 'Fougère',
          'Pinopsida': 'Conifère', 'Mammalia': 'Mammifère', 'Squamata': 'Reptile', 'Testudines': 'Tortue', 'Reptilia': 'Reptile',
          'Amphibia': 'Amphibien', 'Arachnida': 'Araignée', 'Agaricomycetes': 'Champignon', 'Lecanoromycetes': 'Lichen',
          'Arthoniomycetes': 'Lichen', 'Gastropoda': 'Escargot', 'Bivalvia': 'Coquillage', 'Actinopterygii': 'Poisson',
          'Bryopsida': 'Mousse', 'Malacostraca': 'Crustacé', 'Anthozoa': 'Corail', 'Chilopoda': 'Mille-pattes', 'Diplopoda': 'Mille-pattes'}
def vivant(L):
    # GBIF intègre les observations avec plusieurs semaines de retard : sur 7 jours, la récolte était vide
    end = dt.date.today(); start = end - dt.timedelta(days=30)
    seen, n = set(), 0
    for lic in ('CC0_1_0', 'CC_BY_4_0'):  # on écarte les licences « non commerciales »
        q = {'country': 'FR', 'hasCoordinate': 'true', 'hasGeospatialIssue': 'false', 'basisOfRecord': 'HUMAN_OBSERVATION',
             'eventDate': f'{start},{end}', 'license': lic, 'limit': 300, 'occurrenceStatus': 'PRESENT'}
        d = json.loads(get(GBIF + urllib.parse.urlencode(q)))
        for o in d.get('results', []):
            if o.get('iucnRedListCategory') in MENACE: continue
            if (o.get('coordinateUncertaintyInMeters') or 0) > 10000: continue
            name = o.get('vernacularName') or o.get('species')
            if not name or name in seen or o.get('taxonRank') not in ('SPECIES', 'SUBSPECIES'): continue
            # position volontairement floutée : arrondie à 0,1° (environ 10 km), et à 0,5° (environ 50 km)
            # pour les groupes souvent visés par le braconnage ou le dérangement (oiseaux, reptiles, amphibiens, orchidées)
            # (GBIF classe désormais les reptiles par ordre : Squamata, Testudines, Crocodylia)
            sensible = (o.get('class') in SENSIBLES or o.get('order') in SENSIBLES or o.get('family') == 'Orchidaceae')
            pas = 0.5 if sensible else 0.1
            lon, lat = round(o['decimalLongitude'] / pas) * pas, round(o['decimalLatitude'] / pas) * pas
            xy = proj_fr(L, lon, lat)
            if not in_fr(xy): continue
            seen.add(name); n += 1
            day = (o.get('eventDate') or '')[:10]
            where = o.get('stateProvince') or 'France'
            add('fr', 'espece', where, GROUPE.get(o.get('class'), 'Espèce'), f"{name} : observation du {dfr(day)}." if len(day) == 10 else f"{name} : observation de ce mois-ci.",
                (f"{o['species']}. " if o.get('vernacularName') and o.get('species') else '') + f"Observation de {o.get('datasetName') or 'science participative'}, position floutée à {'50' if pas == 0.5 else '10'} km.",
                f"GBIF.org, licence {lic.replace('_', ' ').replace(' 4 0', ' 4.0').replace(' 1 0', ' 1.0')}", dfr(day) if len(day) == 10 else 'ce mois-ci', xy, th='vivant', pol='info')
            if n >= 60: return

# ---------------------------------------------------------------- MOBILITÉ : CO2 du train face à l'avion et à la voiture (SNCF)
SNCF_CO2 = 'https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/emission-co2-perimetre-complet/exports/json'
def mobilite(L):
    rows = cached('sncf-co2.json', 24 * 30, lambda: json.loads(get(SNCF_CO2)))
    if rows and not os.environ.get('QUIET'):
        print('SNCF champs :', sorted(rows[0].keys()), file=sys.stderr)
    def pick(r, *keys):
        for k in r:
            if all(w in k.lower() for w in keys): return r[k]
    for r in rows:
        o, d = pick(r, 'origine'), pick(r, 'destination')
        tr, av, vo = num(pick(r, 'train')), num(pick(r, 'avion')), num(pick(r, 'voiture'))
        if not (o and d and tr > 0): continue
        city = str(d).split(' ')[0].lower()
        code = L['nom'].get(city)
        if not code: continue
        best = max(av, vo)
        if best <= tr: continue
        add('fr', 'train', f"{o} → {d}", f"÷{fr(best / tr)}",
            f"d'émissions en prenant le train plutôt que {'l avion' if av >= vo else 'la voiture'}.".replace("l avion", "l'avion"),
            f"{fr(tr, 1)} kg CO₂e par voyageur en train" + (f", {fr(av)} en avion" if av else '') + (f", {fr(vo)} en voiture" if vo else '') + ". Fabrication et maintenance comprises.",
            'SNCF Voyageurs, émissions CO2e (périmètre complet)', 'estimation SNCF', L['com'][code], th='mobilite', pol='go')

# ================================================================ v4 : nouvelles sources (8 déc. 2026)

# ---------------------------------------------------------------- ÉNERGIE : biométhane injecté dans le réseau de gaz (ODRÉ)
def biomethane(L):
    rows = cached('biomethane.json', 24 * 7, lambda: odre('points-dinjection-de-biomethane-en-france', 'site_ouvert="True"'))
    SRC = "Points d'injection de biométhane (GRDF, GRTgaz, Teréga, via ODRÉ)"
    today = dt.date.today()
    recent = [r for r in rows if r.get('date_de_mes') and (today - dt.date.fromisoformat(r['date_de_mes'][:10])).days <= 365]
    cap = sum(num(r.get('capacite_de_production_gwh_an')) for r in rows)
    add('fr', 'bio', 'France entière', f"{fr(len(rows))}",
        "méthaniseurs injectent du gaz renouvelable dans le réseau.",
        f"Capacité cumulée : {fr(cap / 1000, 1)} TWh par an. {fr(len(recent))} sites raccordés ces 12 derniers mois.",
        SRC, 'état actuel')
    for r in sorted(recent, key=lambda r: -num(r.get('capacite_de_production_gwh_an')))[:30]:
        c = r.get('coordonnees') or {}
        if 'lon' not in c: continue
        xy = proj_fr(L, c['lon'], c['lat'])
        if not in_fr(xy): continue
        add('fr', 'bio', f"{r.get('commune')} ({r.get('departement')})", f"{fr(num(r.get('capacite_de_production_gwh_an')), 1)} GWh",
            f"par an : nouveau méthaniseur raccordé au réseau de gaz le {dfr(r['date_de_mes'])}.",
            f"Procédé : {(r.get('procede') or 'méthanisation').lower()}. Réseau {(r.get('type_de_reseau') or '').lower()} ({r.get('grx_demandeur') or 'gestionnaire non précisé'}).",
            SRC, dfr(r['date_de_mes']), xy)

# ---------------------------------------------------------------- EAU : niveau des nappes, comparé aux mêmes semaines depuis 2014 (Hub'Eau)
NAPPES = 'https://hubeau.eaufrance.fr/api/v1/niveaux_nappes/'
def piezos():
    out, today = [], dt.date.today()
    for dep in [f"{i:02d}" for i in range(1, 96) if i != 20] + ['2A', '2B']:
        try:
            d = json.loads(get(NAPPES + 'stations?' + urllib.parse.urlencode({'code_departement': dep, 'size': 200, 'format': 'json'}), timeout=60))
        except Exception:
            continue
        best = None
        for s in d.get('data', []):
            if (s.get('date_debut_mesure') or '9999') > '2005-01-01': continue
            if (s.get('date_fin_mesure') or '') < str(today - dt.timedelta(days=10)): continue
            if s.get('x') is None or s.get('y') is None: continue
            if not best or (s.get('nb_mesures_piezo') or 0) > (best.get('nb_mesures_piezo') or 0): best = s
        if best:
            out.append({'code': best['code_bss'], 'commune': best.get('nom_commune'), 'dep': best.get('nom_departement'),
                        'lon': best['x'], 'lat': best['y']})
    return out

def piezo_normales(sts):
    out = {}
    for st in sts:
        try:
            d = json.loads(get(NAPPES + 'chroniques?' + urllib.parse.urlencode({'code_bss': st['code'], 'date_debut_mesure': '2014-01-01',
                                                                                  'date_fin_mesure': '2025-12-31', 'size': 20000}), timeout=90))
        except Exception:
            continue
        by = collections.defaultdict(list)
        for o in d.get('data', []):
            v = o.get('niveau_nappe_eau')
            if v is None or not o.get('date_mesure'): continue
            by[str(dt.date.fromisoformat(o['date_mesure'][:10]).timetuple().tm_yday)].append(v)
        if len(by) > 300: out[st['code']] = by
    return out

def nappes(L):
    sts = cached('piezos.json', 24 * 30, piezos)
    norm = cached('piezo-normales.json', 24 * 30, lambda: piezo_normales(sts))
    today = dt.date.today(); doy = today.timetuple().tm_yday
    SRC = "Hub'Eau, niveau des nappes (ADES, BRGM)"
    bas = 0; vus = 0
    recents = collections.defaultdict(list)
    codes = [st['code'] for st in sts if st['code'] in norm]
    for i in range(0, len(codes), 20):
        try:
            d = json.loads(get(NAPPES + 'chroniques_tr?' + urllib.parse.urlencode({'code_bss': ','.join(codes[i:i + 20]), 'size': 5000,
                'date_debut_mesure': str(today - dt.timedelta(days=3))}), timeout=60))
        except Exception:
            continue
        for o in d.get('data', []): recents[o.get('code_bss')].append(o)
    for st in sts:
        N = norm.get(st['code'])
        if not N: continue
        win = [v for d in range(doy - 10, doy + 11) for v in N.get(str((d - 1) % 366 + 1), [])]
        if len(win) < 60: continue
        d = {'data': recents.get(st['code'], [])}
        obs = [o for o in d.get('data', []) if o.get('niveau_eau_ngf') is not None]
        if not obs: continue
        last = max(obs, key=lambda o: o.get('date_mesure', ''))
        v = last['niveau_eau_ngf']
        pct = sum(1 for w in win if w < v) / len(win) * 100
        xy = proj_fr(L, st['lon'], st['lat'])
        if not in_fr(xy): continue
        vus += 1
        if pct < 10: lab, pol = 'Très bas', 'no'
        elif pct < 30: lab, pol = 'Bas', 'no'
        elif pct <= 70: lab, pol = 'Normal', 'info'
        elif pct <= 90: lab, pol = 'Haut', 'info'
        else: lab, pol = 'Très haut', 'info'
        if pol == 'no': bas += 1
        when = to_paris(last['date_mesure'].replace('Z', '+00:00'))
        add('fr', 'nappe', f"{st['commune']} ({st['dep']})", lab,
            ("niveau de la nappe : proche de la normale pour la saison." if lab == 'Normal' else
             "niveau de la nappe : plus bas que tous les relevés faits à cette période depuis 2014." if pct == 0 else
             "niveau de la nappe : plus haut que tous les relevés faits à cette période depuis 2014." if pct == 100 else
             f"niveau de la nappe : plus bas que {fr(100 - pct)} % des relevés faits à cette période depuis 2014." if pct < 50 else
             f"niveau de la nappe : plus haut que {fr(pct)} % des relevés faits à cette période depuis 2014."),
            "Une nappe se recharge surtout en hiver : c'est le niveau des prochains mois qui dira si l'été sera tendu.",
            SRC, f"{when.day} {MOIS[when.month-1]}", xy, th='eau', pol=pol)
    if vus:
        add('fr', 'nappe', 'France entière', f"{bas} / {vus}", "nappes suivies sont sous leur niveau habituel pour la saison.",
            "Un piézomètre de référence par département, comparé aux mêmes semaines de 2014 à 2025.", SRC, 'cette semaine', th='eau',
            pol='no' if bas > vus / 2 else 'info')

# ---------------------------------------------------------------- RÉEMPLOI : lieux pour réparer, donner, revendre (ADEME)
CIRC = 'https://data.ademe.fr/data-fair/api/v1/datasets/wvw1zecq4f4gyvonve5j0hr7/'
def reemploi(L):
    SRC = "ADEME, acteurs de l'économie circulaire (« Que faire de mes objets »)"
    def agg(field, qs=None, size=20):
        q = {'field': field, 'agg_size': size}
        if qs: q['qs'] = qs
        return {a['value']: a['total'] for a in json.loads(get(CIRC + 'values_agg?' + urllib.parse.urlencode(q)))['aggs']}
    bonus = agg('propose_le_bonus_reparation').get('true', 0)
    types = agg('type_dacteur')
    add('fr', 'reemploi', 'France entière', fr(bonus), "réparateurs labellisés pour le bonus réparation.",
        "Le bonus réduit directement la facture de réparation d'appareils et de vêtements.", SRC, 'annuaire à jour', th='reemploi', pol='go')
    add('fr', 'reemploi', 'France entière', fr(types.get('ess', 0)), "structures de l'économie sociale et solidaire pour donner, réparer ou racheter.",
        f"Ressourceries, recycleries, ateliers. Plus {fr(types.get('artisan', 0))} artisans réparateurs.", SRC, 'annuaire à jour', th='reemploi', pol='go')
    dep = agg('_reverse_geoloc-departement.insee_dep', 'propose_le_bonus_reparation:true', 110)
    for code, n in sorted(dep.items(), key=lambda kv: -kv[1])[:10]:
        D = L['dep'].get(code)
        if not D: continue
        add('fr', 'reemploi', D['n'], fr(n), "réparateurs labellisés bonus réparation dans le département.",
            "Annuaire public de l'ADEME, tenu à jour par les acteurs eux-mêmes.", SRC, 'annuaire à jour', D['xy'], th='reemploi', pol='go')

# ---------------------------------------------------------------- EUROPE EN DIRECT : part renouvelable de l'électricité (Energy-Charts)
EC = 'https://api.energy-charts.info/signal?country='
ISO2 = {'Germany': 'de', 'Austria': 'at', 'Belgium': 'be', 'Bulgaria': 'bg', 'Croatia': 'hr', 'Denmark': 'dk', 'Spain': 'es', 'Estonia': 'ee',
        'Finland': 'fi', 'Greece': 'gr', 'Hungary': 'hu', 'Ireland': 'ie', 'Italy': 'it', 'Latvia': 'lv', 'Lithuania': 'lt', 'Netherlands': 'nl',
        'Poland': 'pl', 'Portugal': 'pt', 'Czechia': 'cz', 'Romania': 'ro', 'Slovakia': 'sk', 'Slovenia': 'si', 'Sweden': 'se', 'Norway': 'no',
        'United Kingdom': 'uk', 'Switzerland': 'ch', 'Serbia': 'rs', 'Bosnia and Herzegovina': 'ba', 'Montenegro': 'me', 'North Macedonia': 'mk',
        'Kosovo': 'xk', 'Moldova': 'md', 'Ukraine': 'ua', 'Cyprus': 'cy', 'Luxembourg': 'lu', 'France': 'fr'}
def europe_live(L):
    SRC = 'Energy-Charts (Fraunhofer ISE), part renouvelable'
    def fetch():
        out = {}
        for en, code in ISO2.items():
            try: out[en] = json.loads(get(EC + code, timeout=30))
            except Exception: pass
        if not out: raise ConnectionError('Energy-Charts injoignable')
        return out
    D = cached('energy-charts.json', 1, fetch)  # au plus une fois par heure : l'API limite les appels
    for en, d in D.items():
        P = L['pays'].get(en)
        if not P or not P.get('eu') or P.get('scales') not in ('eu', 'both'): continue
        pts = [(t, s) for t, s in zip(d.get('unix_seconds') or [], d.get('share') or []) if s is not None]
        now = dt.datetime.now(dt.timezone.utc).timestamp()
        pts = [(t, s) for t, s in pts if now - 86400 <= t <= now]
        if not pts: continue
        t, s = pts[-1]
        lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
        when = to_paris(dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat())
        add('eu', 'enr', P['fr'], f"{fr(s)} %", "de l'électricité vient de sources renouvelables en ce moment.",
            f"Sur 24 h : de {fr(lo)} à {fr(hi)} %." + (' Valeur estimée.' if d.get('substitute') else ''),
            SRC, f"{when.day} {MOIS[when.month-1]}, {when.hour}h{when.minute:02d}", P['eu'], P.get('eu_id'), pol='go' if s >= 50 else 'info')

# ---------------------------------------------------------------- MONDE : CO2 dans l'atmosphère (NOAA, Mauna Loa)
def co2_air(L):
    txt = get('https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_daily_mlo.csv').decode('utf-8', 'replace')
    rows = []
    for line in txt.splitlines():
        if not line.strip() or line.startswith('#'): continue
        p = [x.strip() for x in line.split(',')]
        try:
            y, m, d, ppm = int(p[0]), int(p[1]), int(p[2]), float(p[-1])
        except (ValueError, IndexError):
            continue
        if 300 < ppm < 600: rows.append((dt.date(y, m, d), ppm))
    if not rows: raise ValueError('CSV NOAA vide')
    day, ppm = rows[-1]
    year_ago = [v for d0, v in rows if abs((d0 - day.replace(year=day.year - 1)).days) <= 7]
    ctx = f"Avant l'ère industrielle : environ 280 ppm."
    if year_ago:
        ctx = f"{'+' if ppm >= sum(year_ago)/len(year_ago) else ''}{fr(ppm - sum(year_ago) / len(year_ago), 1)} ppm en un an. " + ctx
    add('mo', 'co2', 'Monde (Mauna Loa, Hawaï)', f"{fr(ppm, 1)} ppm", "de CO₂ dans l'air, mesuré au sommet du Mauna Loa.",
        ctx, 'NOAA GML et Scripps (Lan, Keeling)', f"{day.day} {MOIS[day.month-1]} {day.year}", L['points']['mauna_loa'], pol='no', th='climat')

# ---------------------------------------------------------------- EAU : restrictions sécheresse en vigueur (VigiEau)
VIGIEAU = 'https://www.data.gouv.fr/api/1/datasets/r/f425cfa6-ccd1-438e-bb03-9d90ab527851'  # VigiEau, arrêtés de restriction (CSV quotidien, ~13 Mo)
NIVEAUX = ['vigilance', 'alerte', 'alerte_renforcee', 'crise']
def secheresse(L):
    SRC = 'VigiEau, arrêtés sécheresse en vigueur'
    def norm(v): return str(v or '').strip().lower().replace(' ', '_').replace('é', 'e')
    auj = dt.date.today().isoformat()
    pires, cles = {}, None
    for r in table(get(VIGIEAU, timeout=120)):
        k = {str(kk).strip().lower(): vv for kk, vv in r.items() if kk}
        if cles is None: cles = list(k)
        col = next((kk for kk in k if 'zones' in kk and 'gravit' in kk), None)
        if not col: raise ValueError('colonnes inattendues : ' + ','.join(cles)[:170])
        if norm(k.get('statut')) not in ('publie', 'en_vigueur'): continue
        d0, d1 = str(k.get('date_debut') or '')[:10], str(k.get('date_fin') or '')[:10]
        if not d0 or d0 > auj or (d1 and d1 < auj): continue  # arrêté pas encore ou plus en vigueur
        dep = str(k.get('departement') or '').strip().upper()
        dep = dep.zfill(2) if dep.isdigit() else dep
        try:
            niveaux = json.loads(k.get(col) or '[]')
        except ValueError:
            niveaux = str(k.get(col)).strip('[]').replace('"', '').split(',')
        for lvl in map(norm, niveaux if isinstance(niveaux, list) else [niveaux]):
            if lvl in NIVEAUX and dep and NIVEAUX.index(lvl) > pires.get(dep, -1): pires[dep] = NIVEAUX.index(lvl)
    if cles is None: raise ValueError('fichier VigiEau vide')
    lab = {0: 'Vigilance', 1: 'Alerte', 2: 'Alerte renforcée', 3: 'Crise'}
    n = collections.Counter(pires.values())
    add('fr', 'secheresse', 'France entière', f"{len(pires)}", "départements ont au moins une zone sous restriction d'eau.",
        ', '.join(f"{v} en {lab[k].lower()}" for k, v in sorted(n.items(), reverse=True)) or "Aucune restriction en vigueur.",
        SRC, "aujourd'hui", th='eau', pol='no' if n.get(2) or n.get(3) else 'info')
    for dep, k in sorted(pires.items(), key=lambda kv: -kv[1]):
        if k < 2 or dep not in L['dep']: continue
        D = L['dep'][dep]
        big, txt = ('Crise', "niveau de restriction d'eau le plus élevé en vigueur dans le département.") if k == 3 else \
                   ('Alerte', "renforcée : niveau de restriction d'eau le plus élevé en vigueur dans le département.")  # « Alerte renforcée » dépasse 14 signes
        add('fr', 'secheresse', D['n'], big, txt,
            "Usages de l'eau limités par arrêté préfectoral : arrosage, lavage, remplissage, irrigation selon le niveau.",
            SRC, "aujourd'hui", D['xy'], th='eau', pol='no')

# ---------------------------------------------------------------- MOBILITÉ : ponctualité des TGV (SNCF, AQST)
SNCF_REG = 'https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/regularite-mensuelle-tgv-aqst/exports/json'
def sncf_regularite(L):
    rows = cached('sncf-regularite.json', 24 * 7, lambda: json.loads(get(SNCF_REG, timeout=120)))
    if not rows: raise ValueError('vide')
    k_date = next(k for k in rows[0] if k.lower() == 'date')
    last = max(str(r[k_date])[:7] for r in rows)
    cur = [r for r in rows if str(r[k_date])[:7] == last]
    prev = num(sum(num(r.get('nb_train_prevu')) - num(r.get('nb_annulation')) for r in cur))
    late = sum(num(r.get('nb_train_retard_arrivee')) for r in cur)
    if prev <= 0: raise ValueError('champs inattendus : ' + ','.join(sorted(rows[0].keys()))[:150])
    y, m = map(int, last.split('-'))
    add('fr', 'train', 'France entière', f"{fr((1 - late / prev) * 100, 1)} %", "des TGV sont arrivés à l'heure (moins de 5 minutes de retard).",
        f"{fr(prev)} trains circulés sur {len(cur)} liaisons, {fr(sum(num(r.get('nb_annulation')) for r in cur))} annulés.",
        'SNCF Voyageurs et AQST, régularité mensuelle TGV', f"{MOIS[m-1]} {y}", th='mobilite', pol='info')

# ================================================================ v5 : sciences du climat (9 déc. 2026)
def csv_rows(txt):
    """Lignes d'un CSV scientifique : commentaires (#) ignorés, cellules nettoyées."""
    return [[c.strip() for c in line.split(',')] for line in txt.splitlines() if line.strip() and not line.lstrip().startswith('#')]

# ---------------------------------------------------------------- Température de la planète, chaque jour (Copernicus C3S, Climate Pulse, ERA5)
PULSE = 'https://sites.ecmwf.int/data/climatepulse/data/series/'
def climate_pulse(L):
    SRC = 'Copernicus C3S / ECMWF, Climate Pulse (ERA5)'
    done = 0
    for fichier, quoi, moy, ou in [('era5_daily_series_2t_global.csv', "dans l'air à la surface de la Terre", "Moyenne de l'air à la surface du globe", 'Monde'),
                                   ('era5_daily_series_sst_60S-60N_ocean.csv', 'à la surface des océans', 'Moyenne des océans entre 60° S et 60° N', 'Océans (60° S – 60° N)')]:
        try:
            rows = csv_rows(get(PULSE + fichier).decode('utf-8', 'replace'))
        except Exception:
            continue
        head = [h.lower() for h in rows[0]]
        data = [r for r in rows[1:] if len(r) == len(head)]
        if not data: continue
        col = lambda *names: next((head.index(n) for n in names if n in head), None)
        i_val, i_pi, i_91 = col('2t', 'sst'), col('ano_pi', 'ano_1850-1900'), col('ano_91-20')
        last = data[-1]
        try:
            day = dt.date.fromisoformat(last[0][:10])
            val = float(last[i_val]) if i_val is not None else None
        except (ValueError, TypeError):
            continue
        if i_pi is not None:
            ano, pi = float(last[i_pi]), True
        elif i_91 is not None:
            ano, pi = float(last[i_91]), False
        else:
            continue
        signe = '+' if ano >= 0 else '−'
        plus = 'au-dessus' if ano >= 0 else 'en dessous'
        texte = (f"{plus} de la moyenne d'avant l'ère industrielle (1850-1900), {quoi}, ce jour-là." if pi else
                 f"{plus} de la normale {quoi}, ce jour-là.")
        ctx = (f"{moy} : {fr(val, 2)} °C. " if val is not None else '') + \
              ("" if pi else "La normale (1991-2020) est déjà plus chaude qu'avant l'ère industrielle. ") + \
              ("Donnée provisoire." if 'prelim' in ','.join(last).lower() else "")
        add('mo', 'temperature', ou, f"{signe}{fr(abs(ano), 2)} °C", texte,
            ctx.strip(), SRC, f"{day.day} {MOIS[day.month-1]} {day.year}", th='climat', pol='no' if ano > 0 else 'info')
        done += 1
    if not done: raise ConnectionError('Climate Pulse injoignable ou format inattendu')

# ---------------------------------------------------------------- El Niño : surface du Pacifique équatorial, chaque jour (Copernicus C3S, Climate Pulse 2.0)
NINO = 'https://sites.ecmwf.int/data/climatepulse/timeseries/csv/daily/timeseries_era5_sst_daily_nino34.csv'
def el_nino(L):
    SRC = 'Copernicus C3S / ECMWF, Climate Pulse (ERA5)'
    def fetch():
        rows = csv_rows(get(NINO, timeout=60).decode('utf-8', 'replace'))
        head = [h.lower() for h in rows[0]]
        need = ('date', 'anom_1991_2020', 'rnino_anom_1991_2020')
        if not all(n in head for n in need): raise ValueError('colonnes inattendues : ' + ','.join(head)[:150])
        i = [head.index(n) for n in need]
        st = head.index('status') if 'status' in head else None
        out = []
        for r in rows[1:]:
            try: out.append([r[i[0]][:10], float(r[i[1]]), float(r[i[2]]), r[st] if st is not None and st < len(r) else ''])
            except (ValueError, IndexError): continue
        return out
    D = cached('el-nino-v1.json', 6, fetch)
    if len(D) < 400: raise ValueError('série El Niño trop courte')
    day, ano, rel, status = D[-1]
    d = dt.date.fromisoformat(day)
    sg = lambda v: ('+' if v >= 0 else '−') + fr(abs(v), 2) + ' °C'
    def saison(date):  # un épisode à cheval sur deux années : « 1982-83 »
        y = int(date[:4]); y0 = y if int(date[5:7]) >= 7 else y - 1
        return f"{y0}-{str(y0 + 1)[2:]}"
    top = max(D, key=lambda r: r[1])
    anciens = [r for r in D if r[0] < (d - dt.timedelta(days=365)).isoformat()]  # hors épisode en cours
    top_rel = max(anciens, key=lambda r: r[2])
    if top[0] >= (d - dt.timedelta(days=14)).isoformat() and ano > 0:
        tj = dt.date.fromisoformat(top[0])
        ctx = f"Écart le plus fort depuis 1979 ({tj.day} {MOIS[tj.month-1]}). Corrigé du réchauffement des océans tropicaux, l'indice relatif ({sg(rel)}) " + \
              (f"dépasse aussi l'épisode {saison(top_rel[0])} ({sg(top_rel[2])})." if rel > top_rel[2] else f"reste sous l'épisode {saison(top_rel[0])} ({sg(top_rel[2])}).")
    else:
        ctx = f"Indice relatif, corrigé du réchauffement des océans tropicaux : {sg(rel)}. Région Niño 3.4, au centre du Pacifique équatorial."
    if 'PRELIM' in status.upper(): ctx = coupe(ctx, 170) + ' Donnée provisoire.'
    add('mo', 'temperature', 'Pacifique équatorial (Niño 3.4)', sg(ano),
        "d'écart à la normale 1991-2020 à la surface du Pacifique équatorial, le baromètre d'El Niño.",
        ctx, SRC, f"{d.day} {MOIS[d.month-1]} {d.year}", th='climat', pol='info')

# ---------------------------------------------------------------- Banquise arctique et antarctique, chaque jour (NSIDC pour la NOAA)
NSIDC = 'https://noaadata.apps.nsidc.org/NOAA/G02135/{h}/daily/data/{H}_seaice_extent_daily_v4.0.csv'
def banquise(L):
    SRC = 'NSIDC, Sea Ice Index v4 (NOAA)'
    done = 0
    for h, nom, pkey in [('north', 'Arctique', 'arctique'), ('south', 'Antarctique', 'antarctique')]:
        try:
            rows = csv_rows(get(NSIDC.format(h=h, H=h[0].upper())).decode('utf-8', 'replace'))
        except Exception:
            continue
        pts = []
        for r in rows:
            try: pts.append((dt.date(int(r[0]), int(r[1]), int(r[2])), float(r[3])))
            except (ValueError, IndexError): pass  # lignes d'en-tête et d'unités
        if not pts: continue
        day, ext = pts[-1]
        doy = day.timetuple().tm_yday
        ref = sorted(v for d, v in pts if 1981 <= d.year <= 2010 and abs(d.timetuple().tm_yday - doy) <= 2)
        if len(ref) < 20: continue
        med = ref[len(ref) // 2]
        diff = ext - med
        add('mo', 'banquise', f"Banquise {nom.lower()}", f"{fr(ext, 2)} M km²",
            f"d'étendue de glace de mer en {nom}.",
            f"{'−' if diff < 0 else '+'}{fr(abs(diff) * 1e6)} km² par rapport à la médiane 1981-2010 à cette date ({fr(med, 2)} M km²).",
            SRC, f"{day.day} {MOIS[day.month-1]} {day.year}", L['points'][pkey], th='climat', pol='no' if diff < 0 else 'info')
        done += 1
    if not done: raise ConnectionError('NSIDC injoignable ou format inattendu')

# ---------------------------------------------------------------- Température mondiale du mois (NASA GISS, GISTEMP v4)
def gistemp(L):
    rows = csv_rows(get('https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv').decode('utf-8', 'replace'))
    hi = next(i for i, r in enumerate(rows) if r and r[0] == 'Year')
    head = rows[hi]
    last = None
    for r in rows[hi + 1:]:
        if not r or not r[0].isdigit(): continue
        for m in range(12, 0, -1):
            v = r[head.index(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][m - 1])]
            if v not in ('***', '****', ''):
                last = (int(r[0]), m, float(v)); break
    if not last: raise ValueError('GISTEMP : aucune valeur')
    y, m, ano = last
    add('mo', 'temperature', 'Monde', f"{'+' if ano >= 0 else '−'}{fr(abs(ano), 2)} °C",
        f"d'écart à la moyenne 1951-1980 : température mondiale de {MOIS_LONG[m-1]} {y}.",
        "Terres et océans. Attention : la référence 1951-1980 était déjà plus chaude que l'ère préindustrielle.",
        'NASA GISS, GISTEMP v4', f"{MOIS[m-1]} {y}", th='climat', pol='no' if ano > 0 else 'info')

# ---------------------------------------------------------------- Feux de forêt depuis le 1er janvier (Copernicus EMS, EFFIS / GWIS)
GWIS = 'https://api2.effis.emergency.copernicus.eu/statistics/v2/gwis/'
ISO3 = {'France': 'FRA', 'Spain': 'ESP', 'Portugal': 'PRT', 'Italy': 'ITA', 'Greece': 'GRC', 'Germany': 'DEU', 'Poland': 'POL', 'Romania': 'ROU',
        'Bulgaria': 'BGR', 'Croatia': 'HRV', 'Sweden': 'SWE', 'Finland': 'FIN', 'Turkey': 'TUR', 'United Kingdom': 'GBR', 'Ireland': 'IRL',
        'Albania': 'ALB', 'North Macedonia': 'MKD', 'Serbia': 'SRB', 'Bosnia and Herzegovina': 'BIH', 'Montenegro': 'MNE', 'Cyprus': 'CYP',
        'Hungary': 'HUN', 'Austria': 'AUT', 'Norway': 'NOR', 'Latvia': 'LVA', 'Lithuania': 'LTU', 'Estonia': 'EST', 'Ukraine': 'UKR'}
def feux(L):
    SRC = 'Copernicus EMS, EFFIS et GWIS (feux de plus de 30 ha environ)'
    year = dt.date.today().year
    def cumul(q):
        d = json.loads(get(GWIS + q, timeout=60))
        c = d.get('banfcumulative') or []
        c = [x for x in c if x.get('area_ha') is not None]
        return c[-1] if c else None
    def fetch():
        out = {}
        for en, iso in ISO3.items():
            try: out[en] = cumul(f'weekly?country={iso}&year={year}')
            except Exception: pass
        try: out['__world'] = cumul(f'weeklyaoi?aoi=WORLD&year={year}')
        except Exception: pass
        if not any(out.values()): raise ConnectionError('EFFIS injoignable')
        return out
    D = cached(f'feux-{year}.json', 24, fetch)
    for en, c in D.items():
        if not c: continue
        area, avg = num(c.get('area_ha')), num(c.get('area_ha_avg'))
        if en == '__world':
            add('mo', 'feu', 'Monde', f"{fr(area / 1e6, 1)} M ha" if area >= 1e6 else f"{fr(area)} ha", f"brûlés dans le monde depuis le 1er janvier {year}.",
                (f"Moyenne à cette date : {fr(avg / 1e6, 1)} M ha. " if avg >= 1e6 else f"Moyenne à cette date : {fr(avg)} ha. " if avg else '') + "Estimation par satellite, système mondial GWIS.",
                SRC, str(year), th='climat', pol='no' if avg and area > avg * 1.1 else 'info')
            continue
        P = L['pays'].get(en)
        if not P or area < 1000 or P.get('scales') not in ('eu', 'both'): continue
        ratio = area / avg if avg else None
        add('eu', 'feu', P['fr'], f"{fr(area)} ha", f"brûlés par les feux de forêt depuis le 1er janvier {year}.",
            (f"{fr(ratio, 1)} fois la moyenne à cette date. " if ratio else '') + "Seuls les feux d'environ 30 ha et plus sont cartographiés.",
            SRC, str(year), P['eu'], P.get('eu_id'), th='climat', pol='no' if ratio and ratio > 1.2 else 'info')

# ---------------------------------------------------------------- main
# ---------------------------------------------------------------- outils data.gouv
DG = 'https://www.data.gouv.fr/api/1/datasets/r/'  # lien stable vers la dernière version d'un fichier
def table(raw):
    """CSV (éventuellement gzip) → lignes. Séparateur et encodage détectés."""
    if raw[:2] == b'\x1f\x8b':  # décompression plafonnée (protection contre une « bombe » gzip)
        raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read(400_000_000 + 1)
        if len(raw) > 400_000_000: raise ValueError('fichier décompressé trop gros')
    try:
        txt = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        txt = raw.decode('cp1252', errors='replace')
    head = txt.split('\n', 1)[0]
    sep = max((';', ',', '\t', '|'), key=head.count)  # séparateur le plus fréquent dans l'en-tête
    return csv.DictReader(io.StringIO(txt), delimiter=sep)
class Incoherent(ValueError):
    """Données reçues mais invraisemblables : la fiche est retirée, sans ressortir l'ancienne récolte."""
def date_any(v):
    """Date lue dans les formats rencontrés : 2026-12-09, 09/12/2026, 2026/12/09, 09-12-2026, 20261209, 09/12/26 (+ heure éventuelle)."""
    v = str(v or '').strip().strip('"').split(' ')[0].split('T')[0]
    try:
        if len(v) == 8 and v.isdigit():
            return dt.date(int(v[:4]), int(v[4:6]), int(v[6:]))
        for sep in ('/', '-', '.'):
            if sep in v:
                a, b, c = v.split(sep)[:3]
                if len(a) == 4: return dt.date(int(a), int(b), int(c))
                y = int(c); y += 2000 if y < 50 else 1900 if y < 100 else 0
                return dt.date(y, int(b), int(a))
    except (ValueError, TypeError):
        pass
    return None
def dep_of(code):
    code = str(code or '').zfill(5)
    return code[:3] if code.startswith('97') else code[:2]
def pct(a, b):
    return (a / b - 1) * 100 if b else 0.0
def signe(x):
    return ('+' if x >= 0 else '−') + fr(abs(x)) + ' %'

# ---------------------------------------------------------------- TERRITOIRES : sols artificialisés (Cerema)
ENAF = DG + 'b258feec-f8ff-4e0a-93b3-baf1fe46ef66'
def artificialisation(L):
    def fetch():
        nat, dep = collections.Counter(), collections.defaultdict(collections.Counter)
        for r in table(get(ENAF, timeout=240)):
            d = r.get('iddep') or ''
            for y in range(11, 30):
                k = f'naf{y:02d}art{y+1:02d}'
                if k not in r: break
                v = num(r[k]) / 1e4  # m² → ha
                nat[str(2000 + y)] += v; dep[d][str(2000 + y)] += v
        return {'nat': nat, 'dep': dep}
    c = cached('enaf.json', 24 * 30, fetch)
    SRC = "Cerema, consommation d'espaces NAF (fichiers fonciers)"
    nat = {int(k): v for k, v in c['nat'].items()}
    ys = sorted(nat); last = ys[-1]
    ref = [y for y in ys if 2011 <= y <= 2020]; rec = [y for y in ys if y >= 2021]
    if not ref or not rec: raise ValueError('séries incomplètes')
    mini = nat[last] <= min(nat.values())
    add('fr', 'sol', 'France entière', fr(nat[last]) + ' ha',
        f"d'espaces naturels, agricoles et forestiers urbanisés en {last}" + (", au plus bas depuis 2011." if mini else "."),
        f"Dernière année encore provisoire. En {ys[0]}, c'était {fr(nat[ys[0]])} ha. Un terrain de football fait 0,7 ha.",
        SRC, f'bilan {last}', th='territoires', pol='go' if mini else 'no')
    a, b = sum(nat[y] for y in rec) / len(rec), sum(nat[y] for y in ref) / len(ref)
    p = pct(a, b)
    add('fr', 'sol', 'France entière', signe(p), "rythme d'urbanisation des sols naturels depuis 2021, comparé à 2011-2020.",
        f"La loi Climat et résilience de 2021 fixait −50 % pour 2021-2031. Moyenne récente : {fr(a)} ha par an.",
        SRC, f'2021-{last}', th='territoires', pol='go' if p <= -50 else 'no')
    deps = []
    for d, v in c['dep'].items():
        v = {int(k): x for k, x in v.items()}
        b = sum(v.get(y, 0) for y in ref) / len(ref)
        if d in L['dep'] and b >= 30:
            a = sum(v.get(y, 0) for y in rec) / len(rec)
            deps.append((pct(a, b), d, a, b))
    deps.sort()
    for p, d, a, b in deps[:5] + [x for x in deps[-3:] if x not in deps[:5]]:
        D = L['dep'][d]
        add('fr', 'sol', D['n'], signe(p), "rythme d'urbanisation des sols naturels depuis 2021, comparé à 2011-2020.",
            f"{fr(a)} ha par an en moyenne, contre {fr(b)} ha auparavant. Objectif national : −50 %.",
            SRC, f'2021-{last}', D['xy'], th='territoires', pol='go' if p <= -50 else 'no')

# ---------------------------------------------------------------- CLIMAT : catastrophes naturelles reconnues (Géorisques, GASPAR)
GASPAR = 'https://files.georisques.fr/GASPAR/gaspar.zip'
CATNAT_MIN = 1000  # lignes valides attendues au minimum
def catnat(L):
    def fetch():
        z = zipfile.ZipFile(io.BytesIO(get(GASPAR, timeout=240, cap=300_000_000)))
        noms = [n for n in z.namelist() if 'catnat' in n.lower() and '.csv' in n.lower()]
        if not noms: raise ValueError('pas de fichier catnat dans le zip : ' + ', '.join(z.namelist())[:150])
        name = max(noms, key=lambda n: z.getinfo(n).file_size)  # le plus gros si plusieurs
        if z.getinfo(name).file_size > 400_000_000: raise ValueError('fichier catnat anormalement gros')
        today = dt.date.today(); since = today - dt.timedelta(days=90)
        ytd, communes, deps, risques = collections.Counter(), set(), collections.Counter(), collections.Counter()
        lus = ok = 0; exemple = None
        for r in table(z.read(name)):
            lus += 1
            k = {str(kk).lower().strip().strip('"'): vv for kk, vv in r.items() if kk}
            if exemple is None: exemple = k
            com = next((v for kk, v in k.items() if 'commune' in kk and 'cod' in kk), '')
            pub = date_any(next((v for kk, v in k.items() if 'pub' in kk and kk.endswith('jo') and v), None)
                           or next((v for kk, v in k.items() if 'pub' in kk and 'arr' in kk and v), None))
            lib = next((v for kk, v in k.items() if 'lib_risque' in kk), '') or ''
            if not pub or not com: continue
            ok += 1
            if (pub.month, pub.day) <= (today.month, today.day): ytd[str(pub.year)] += 1
            if pub >= since:
                communes.add(com); deps[dep_of(com)] += 1; risques[lib.strip()] += 1
        if ok < CATNAT_MIN:  # la base compte plus de 250 000 arrêtés : sinon le format a changé, on ne publie pas un faux zéro
            raise Incoherent(f"{name} : {ok}/{lus} lignes lues ; colonnes {','.join(exemple or [])[:170]}")
        return {'ytd': ytd, 'n90': len(communes), 'deps': deps, 'risques': risques, 'asof': today.isoformat()}
    c = cached('catnat-v2.json', 24 * 7, fetch)  # nouveau nom : l'ancien cache contenait un faux zéro
    SRC = 'Géorisques, base GASPAR (arrêtés CatNat)'
    y = dt.date.fromisoformat(c['asof']).year
    now = c['ytd'].get(str(y), 0)
    past = [c['ytd'].get(str(a), 0) for a in range(y - 10, y)]
    moy = sum(past) / len(past)
    if not moy: raise Incoherent('moyenne décennale nulle : données incohérentes')
    if now < 0.3 * moy:  # GASPAR est saisi avec retard par les préfectures : un chiffre si bas dit « base incomplète », pas « année calme »
        raise Incoherent('base GASPAR incomplète pour l\'année en cours : ' + ', '.join(f"{a} = {c['ytd'].get(str(a), 0)}" for a in range(y, y - 4, -1)) + f" ; moyenne {round(moy)}")
    add('fr', 'catnat', 'France entière', fr(now), "reconnaissances de catastrophe naturelle publiées depuis le 1er janvier, commune par commune.",
        f"Moyenne des dix années précédentes à la même date : {fr(moy)}. La reconnaissance ouvre l'indemnisation des sinistrés.",
        SRC, f"au {dfr(c['asof'])}", th='climat', pol='info')
    top = ', '.join(f"{(k or 'autre').split('-')[0].strip().lower()} ({fr(v)})" for k, v in Counter_top(c['risques'], 3))
    if c['n90']:
        add('fr', 'catnat', 'France entière', fr(c['n90']), "communes reconnues en catastrophe naturelle ces trois derniers mois.",
            f"Principaux aléas : {top}.", SRC, f"au {dfr(c['asof'])}", th='climat', pol='info')
    for d, n in Counter_top(c['deps'], 6):
        if d not in L['dep']: continue
        D = L['dep'][d]
        add('fr', 'catnat', D['n'], fr(n), "reconnaissances de catastrophe naturelle ces trois derniers mois dans le département.",
            "Inondations, sécheresse des sols argileux, tempêtes : chaque arrêté concerne une commune et un épisode.",
            SRC, f"au {dfr(c['asof'])}", D['xy'], th='climat', pol='info')
def Counter_top(d, n):
    return sorted(((k, v) for k, v in d.items() if v), key=lambda kv: -kv[1])[:n]

# ---------------------------------------------------------------- TERRITOIRES : plans climat des intercommunalités (ADEME)
PCAET = 'https://data.ademe.fr/data-fair/api/v1/datasets/pcaet-(v2)-demarches-partie-1-entete/values_agg?'
def plans_climat(L):
    def fetch():
        q = urllib.parse.urlencode({'field': 'Demarche_etat', 'metric': 'sum', 'metric_field': 'Population_couverte', 'agg_size': 20})
        return {a['value']: [a['total'], a['metric']] for a in json.loads(get(PCAET + q))['aggs']}
    c = cached('pcaet.json', 24 * 7, fetch)
    SRC = 'ADEME, Territoires & Climat (PCAET)'
    act = c.get('Mise en oeuvre') or c.get('Mise en œuvre') or [0, 0]
    autres = sum(v[0] for k, v in c.items() if k not in ('Mise en oeuvre', 'Mise en œuvre'))
    add('fr', 'plan', 'France entière', fr(act[0]), "plans climat-air-énergie d'intercommunalités en cours d'application.",
        f"Ils couvrent {fr(act[1] / 1e6, 1)} millions d'habitants. {fr(autres)} autres sont en préparation ou en consultation.",
        SRC, 'registre à jour', th='territoires', pol='go')

# ---------------------------------------------------------------- MOBILITÉ : aménagements cyclables (Géovélo, OpenStreetMap)
VELO_FR, VELO_DEP = DG + '35962a9b-7344-49a8-980f-3cc7c21eb9b8', DG + '93d39bb6-0aa0-4d79-95ea-f8ffb369feb4'
SUR = ('pistes cyclables', 'voies vertes')
def cyclable(L):
    def fetch():
        nat, dep = collections.defaultdict(lambda: [0.0, 0.0, 0.0]), collections.defaultdict(lambda: [0.0, 0.0])
        for r in table(get(VELO_FR)):
            if r.get('geocode_country') != 'FR_METRO': continue
            v = nat[r['annee']]; km = num(r.get('numerateur'))
            v[0] += km; v[2] = num(r.get('denominateur'))
            if r.get('type_amenagement') in SUR: v[1] += km
        for r in table(get(VELO_DEP)):
            if r.get('type_amenagement') in SUR:
                dep[f"{r.get('geocode_departement')}|{r['annee']}"][0] += num(r.get('numerateur'))
        return {'nat': nat, 'dep': {k: v[0] for k, v in dep.items()}}
    c = cached('velo.json', 24 * 30, fetch)
    SRC = 'Géovélo, OpenStreetMap, tableau de bord des mobilités durables'
    ys = sorted(c['nat']); y, p = ys[-1], ys[-2] if len(ys) > 1 else None
    tot, sur, pop = c['nat'][y]
    add('fr', 'velo', 'France hexagonale', fr(tot / pop * 1000, 1) + ' km', "d'aménagements cyclables pour 1 000 habitants.",
        f"{fr(tot)} km au total, dont {fr(sur)} km de pistes et voies vertes séparées des voitures.", SRC, f'au 1er janv. {y}', th='mobilite', pol='go')
    if p:
        g = sur - c['nat'][p][1]
        add('fr', 'velo', 'France hexagonale', ('+' if g >= 0 else '−') + fr(abs(g)) + ' km', f"de pistes et voies vertes en un an ({p} → {y}).",
            "Mesuré dans OpenStreetMap : une partie de la hausse vient d'une cartographie plus complète.", SRC, f'au 1er janv. {y}', th='mobilite', pol='go' if g > 0 else 'no')
        gains = []
        for k, km in c['dep'].items():
            d, a = k.split('|')
            if a == y and d in L['dep']: gains.append((km - c['dep'].get(f'{d}|{p}', km), d, km))
        for g, d, km in sorted(gains, reverse=True)[:6]:
            if g <= 0: break
            D = L['dep'][d]
            add('fr', 'velo', D['n'], '+' + fr(g) + ' km', "de pistes cyclables et voies vertes en un an dans le département.",
                f"{fr(km)} km au total au 1er janvier {y}. Source participative, à lire comme une tendance.", SRC, f'au 1er janv. {y}', D['xy'], th='mobilite', pol='go')

# ---------------------------------------------------------------- MOBILITÉ : compteurs vélo de Paris (Ville de Paris, ODbL)
# Passages horaires sur ~100 compteurs permanents, 13 mois glissants, publiés avec quelques jours de retard et parfois des trous.
# Un seul jour dépend trop de la météo : on compare 4 semaines aux mêmes jours de la semaine un an plus tôt (-364 j),
# compteur par compteur et jour par jour, seulement quand les deux jours sont complets (24 relevés).
PARIS_VELO = 'https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptage-velo-donnees-compteurs/records?'
JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']
def jours_velo(d0, d1):
    q = {'select': 'sum(sum_counts) as t, count(*) as n', 'group_by': "id_compteur, date_format(date,'yyyy-MM-dd') as j",
         'where': f"date>=date'{d0}' and date<date'{d1}'", 'limit': '-1', 'timezone': 'Europe/Paris'}
    r = json.loads(get(PARIS_VELO + urllib.parse.urlencode(q)))
    return {f"{x['id_compteur']}|{x['j']}": x['t'] for x in (r.get('results') or [])
            if x.get('n') == 24 and isinstance(x.get('t'), (int, float)) and x.get('id_compteur') and x.get('j')}
def compteurs_velo(L):
    def fetch():
        today = dt.date.today()
        A = jours_velo(str(today - dt.timedelta(days=40)), str(today))
        par_jour = collections.Counter(k.split('|')[1] for k in A)
        if not par_jour: return None
        plein = max(par_jour.values())
        fin = max(j for j, n in par_jour.items() if n >= 0.9 * plein)  # dernier jour publié en entier
        f = dt.date.fromisoformat(fin); d0 = f - dt.timedelta(days=27)
        B_ = jours_velo(str(d0 - dt.timedelta(days=364)), str(f - dt.timedelta(days=363)))
        ta = tb = 0; jours, compteurs = set(), set()
        for k, v in A.items():
            c, j = k.split('|'); jd = dt.date.fromisoformat(j)
            if not d0 <= jd <= f: continue
            w = B_.get(f"{c}|{jd - dt.timedelta(days=364)}")
            if w is None: continue
            ta += v; tb += w; jours.add(j); compteurs.add(c)
        dernier = sum(v for k, v in A.items() if k.endswith('|' + fin))
        return {'ta': ta, 'tb': tb, 'jours': len(jours), 'compteurs': len(compteurs), 'd0': str(d0), 'fin': fin,
                'dernier': dernier, 'n_dernier': par_jour[fin]}
    c = cached('velo-paris.json', 6, fetch)
    if not c or c['jours'] < 18 or c['compteurs'] < 50 or c['tb'] <= 0: return  # trop de trous : pas de comparaison honnête
    evo = (c['ta'] / c['tb'] - 1) * 100
    if abs(evo) > 60: return  # écart invraisemblable : panne de compteurs plutôt que changement de pratique
    f = dt.date.fromisoformat(c['fin']); d0 = dt.date.fromisoformat(c['d0'])
    SRC = 'Ville de Paris, comptage vélo (ODbL)'
    add('fr', 'velo', 'Paris', ('+' if evo >= 0 else '−') + fr(abs(evo)) + ' %',
        "de passages de vélos sur les compteurs de Paris en 4 semaines, par rapport aux mêmes jours de l'an dernier.",
        f"{fr(c['ta'] / 1e6, 1)} million{'s' if c['ta'] >= 2e6 else ''} de passages du {d0.day} {MOIS[d0.month-1]} au {f.day} {MOIS[f.month-1]}, sur {c['compteurs']} compteurs "
        f"relevés les deux années. {JOURS[f.weekday()].capitalize()} {f.day} {MOIS[f.month-1]} : {fr(c['dernier'])} passages.",
        SRC, f"au {f.day} {MOIS[f.month-1]} {f.year}", L['com'].get('75056'), th='mobilite', pol='go' if evo > 0 else 'info')

# ---------------------------------------------------------------- VIVANT : atlas de la biodiversité communale (OFB)
ABC = DG + 'dd9361b1-c815-4c0c-838b-ef47e9b9a355'
def atlas_biodiversite(L):
    def fetch():
        rows = [{k: r.get(k) for k in ('code_geographique', 'libelle_geographique', 'nom', 'annee_debut', 'avancement')} for r in table(get(ABC))]
        return rows
    rows = cached('abc.json', 24 * 7, fetch)
    SRC = 'OFB, Atlas de la biodiversité communale'
    communes = {r['code_geographique'] for r in rows if r['code_geographique']}
    projets = {r['nom'] for r in rows if r['nom']}
    fini = {r['nom'] for r in rows if (r['avancement'] or '').lower().startswith('fini')}
    add('fr', 'atlas', 'France entière', fr(len(communes)), "communes couvertes par un Atlas de la biodiversité communale.",
        f"{fr(len(projets))} atlas, dont {fr(len(fini))} terminé{'s' if len(fini) > 1 else ''} : inventaires de la faune, de la flore et des milieux, menés avec les habitants.",
        SRC, 'recensement OFB', th='vivant', pol='go')
    y = dt.date.today().year
    recents = [r for r in rows if str(r['annee_debut'] or '')[:4].isdigit() and int(str(r['annee_debut'])[:4]) >= y - 2]
    vus = set()
    for r in sorted(recents, key=lambda r: str(r['annee_debut']), reverse=True):
        if r['nom'] in vus or r['code_geographique'] not in L['com']: continue
        vus.add(r['nom'])
        add('fr', 'atlas', r['libelle_geographique'] or r['nom'], str(r['annee_debut'])[:4], f"lancement de « {r['nom']} ».",
            "Un atlas recense espèces et milieux pour mieux les protéger dans les choix d'aménagement.",
            SRC, 'recensement OFB', L['com'][r['code_geographique']], th='vivant', pol='go')
        if len(vus) >= 10: break

# ---------------------------------------------------------------- VIOLENCES : victimes enregistrées (SSMSI), à l'échelle nationale seulement
SSMSI = DG + '75753852-aca0-4c53-bfd4-a29513358d2f'
VIOL = {'Violences physiques intrafamiliales': "victimes de violences physiques intrafamiliales enregistrées par la police et la gendarmerie en {y}.",
        'Violences sexuelles': "victimes de violences sexuelles enregistrées par la police et la gendarmerie en {y}."}
def violences(L):
    def fetch():
        s = collections.Counter()
        for r in table(get(SSMSI)):
            if r.get('indicateur') in VIOL: s[f"{r['indicateur']}|{r['annee']}"] += num(r.get('nombre'))
        return s
    c = cached('ssmsi.json', 24 * 7, fetch)
    SRC = "SSMSI, délinquance enregistrée (ministère de l'Intérieur)"
    for ind, txt in VIOL.items():
        ys = sorted(int(k.split('|')[1]) for k in c if k.startswith(ind + '|'))
        if len(ys) < 2: continue
        y = ys[-1]; n, p = c[f'{ind}|{y}'], c[f'{ind}|{y-1}']
        add('fr', 'ecoute', 'France entière', fr(n), txt.format(y=y),
            f"Aide : 3919 (femmes), 119 (enfants). Urgence : 17. {signe(pct(n, p))} en un an, en partie parce que les plaintes augmentent.",
            SRC, f'bilan {y}', th='violences', pol='no')
    add('fr', 'ecoute', 'France entière', '11 000', "places d'hébergement réservées aux femmes victimes de violences.",
        "Aide : 3919, gratuit et anonyme, 24 h sur 24. Urgence : 17. Deux fois plus de places qu'en 2017.",
        "DIHAL, hébergement des femmes victimes de violences", 'juin 2024', th='violences', pol='go')

# ---------------------------------------------------------------- ATTENTION DU PUBLIC : lectures Wikipédia (Wikimedia)
WIKI = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{p}/all-access/user/{a}/daily/{s}/{e}'
ARTICLES = [('fr', 'fr.wikipedia', 'Réchauffement climatique', 'Wikipédia en français', 'climat'),
            ('fr', 'fr.wikipedia', 'Biodiversité', 'Wikipédia en français', 'vivant'),
            ('fr', 'fr.wikipedia', 'Transition énergétique', 'Wikipédia en français', 'energie'),
            ('mo', 'en.wikipedia', 'Climate change', 'Wikipédia en anglais', 'climat')]
def wikipedia(L):
    def fetch():
        e = dt.date.today() - dt.timedelta(days=1); s = e - dt.timedelta(days=60)
        out = {}
        for sc, proj, art, place, th in ARTICLES:
            url = WIKI.format(p=proj, a=urllib.parse.quote(art.replace(' ', '_'), safe=''), s=s.strftime('%Y%m%d00'), e=e.strftime('%Y%m%d00'))
            items = json.loads(get(url)).get('items', [])
            if len(items) > 20: out[art] = [[i['timestamp'][:8], i['views']] for i in items]
        return out
    c = cached('wikipedia.json', 6, fetch)
    for sc, proj, art, place, th in ARTICLES:
        s = c.get(art)
        if not s: continue
        (d, v), med = s[-1], statistics.median(x[1] for x in s[:-1])
        iso = f'{d[:4]}-{d[4:6]}-{d[6:8]}'
        add(sc, 'lecture', place, fr(v), f"lectures de l'article « {art} » le {dfr(iso)}.",
            f"Médiane des deux mois précédents : {fr(med)} par jour. Un signe de curiosité du public, pas une opinion.",
            'Wikimedia, statistiques de consultation', dfr(iso), th=th, pol='info')

# ---------------------------------------------------------------- MOBILITÉ : points de recharge ouverts au public (base nationale IRVE)
IRVE = 'https://proxy.transport.data.gouv.fr/resource/consolidation-transport-irve-statique'
class _Cap(io.RawIOBase):
    """Lit un flux HTTP en refusant d'aller au-delà d'une taille plafond."""
    def __init__(self, r, cap): self.r, self.left = r, cap
    def readable(self): return True
    def readinto(self, b):
        if self.left <= 0: raise ValueError('réponse trop volumineuse')
        n = self.r.readinto(memoryview(b)[:min(len(b), self.left)]) or 0
        self.left -= n; return n
def stream_csv(url, cap=600_000_000, timeout=300):
    """Gros CSV (plus de 40 Mo) lu ligne à ligne, sans tout charger en mémoire."""
    assert url.startswith('https://'), url
    host = urllib.parse.urlparse(url).hostname
    if host in DEAD: raise ConnectionError(f'{host} injoignable')
    r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=timeout)
    txt = io.TextIOWrapper(io.BufferedReader(_Cap(r, cap)), encoding='utf-8-sig', errors='replace', newline='')
    head = txt.readline()
    sep = ';' if head.count(';') > head.count(',') else ','
    fields = next(csv.reader([head], delimiter=sep))
    return csv.DictReader(txt, fieldnames=fields, delimiter=sep)
def bornes(L):
    def fetch():
        today = dt.date.today(); an, mois = today - dt.timedelta(days=365), today - dt.timedelta(days=30)
        tot = rap = n1 = n30 = 0; dep = collections.Counter()
        for r in stream_csv(IRVE):
            tot += 1
            p = num(r.get('puissance_nominale'))
            if p > 2000: p /= 1000  # certains opérateurs déclarent en watts
            if p >= 150: rap += 1
            d = date_any(r.get('date_mise_en_service'))
            if d and an <= d <= today:
                n1 += 1; n30 += d >= mois
                com = r.get('code_insee_commune') or r.get('consolidated_code_insee_commune') or ''
                if com: dep[dep_of(com)] += 1
        return {'tot': tot, 'rap': rap, 'n1': n1, 'n30': n30, 'dep': dep, 'asof': today.isoformat()}
    c = cached('irve.json', 24 * 7, fetch)
    SRC = 'Base nationale consolidée IRVE (transport.data.gouv.fr)'
    w = f"au {dfr(c['asof'])}"
    add('fr', 'borne', 'France entière', fr(c['tot']), "points de recharge pour voitures électriques ouverts au public.",
        f"Dont {fr(c['rap'])} rapides (150 kW et plus). L'État vise 400 000 points ouverts au public en 2030.", SRC, w, th='mobilite', pol='go')
    if c['n1']:
        add('fr', 'borne', 'France entière', '+' + fr(c['n1']), "points de recharge mis en service ces 12 derniers mois.",
            f"Dont {fr(c['n30'])} ces 30 derniers jours. La base dépend des déclarations des opérateurs, parfois tardives.", SRC, w, th='mobilite', pol='go')
    for d, n in Counter_top(c['dep'], 6):
        if d not in L['dep']: continue
        D = L['dep'][d]
        add('fr', 'borne', D['n'], '+' + fr(n), "points de recharge publics mis en service en un an dans le département.",
            "Voirie, parkings, commerces, aires d'autoroute : tout point accessible au public est compté.", SRC, w, D['xy'], th='mobilite', pol='go')

# ---------------------------------------------------------------- MOBILITÉ : voitures électriques, ventes et parc (SDES, tableau de bord des mobilités durables)
VP_NEUF, VP_NEUF_DEP, VP_PARC = DG + 'b5fcc8bd-d8a1-46f0-a22d-d4ebf821f453', DG + '479f9016-3fb2-404f-a37e-d81ffcea0f72', DG + 'b34a6b36-2908-4ed3-99f9-85051a0299a6'
def _elec(v): return str(v or '').lower().replace('é', 'e').startswith('electrique')
def voitures(L):
    def fetch():
        neuf, parc, dep = {}, {}, {}
        for r in table(get(VP_NEUF)):
            if r.get('geocode_country') == 'FR_METRO' and _elec(r.get('type_energie')): neuf[r['annee']] = [num(r['numerateur']), num(r['denominateur'])]
        for r in table(get(VP_PARC)):
            if r.get('geocode_country') == 'FR_METRO' and _elec(r.get('carburant')): parc[r['annee']] = [num(r['numerateur']), num(r['denominateur'])]
        for r in table(get(VP_NEUF_DEP)):
            if _elec(r.get('type_energie')): dep[f"{r.get('geocode_departement')}|{r['annee']}"] = [num(r['numerateur']), num(r['denominateur'])]
        return {'neuf': neuf, 'parc': parc, 'dep': dep}
    c = cached('voitures.json', 24 * 30, fetch)
    SRC = 'SDES, immatriculations et parc (tableau de bord des mobilités durables)'
    if c['neuf']:
        ys = sorted(c['neuf']); y = ys[-1]; n, t = c['neuf'][y]; v = n / t * 100
        p = c['neuf'][ys[-2]][0] / c['neuf'][ys[-2]][1] * 100 if len(ys) > 1 else None
        add('fr', 'voiture', 'France hexagonale', fr(v, 1) + ' %', f"des voitures neuves immatriculées en {y} sont 100 % électriques.",
            f"{fr(n)} voitures. " + (f"{fr(p, 1)} % en {ys[-2]}, " if p else '') + f"{fr(c['neuf'][ys[0]][0] / c['neuf'][ys[0]][1] * 100, 1)} % en {ys[0]}.",
            SRC, f'bilan {y}', th='mobilite', pol='go' if p is None or v > p else 'no')
        deps = sorted(((n / t * 100, k.split('|')[0], n) for k, (n, t) in c['dep'].items() if k.endswith('|' + y) and t >= 5000 and k.split('|')[0] in L['dep']), reverse=True)
        for v, d, n in deps[:5]:
            D = L['dep'][d]
            add('fr', 'voiture', D['n'], fr(v, 1) + ' %', f"des voitures neuves immatriculées en {y} dans le département sont électriques.",
                f"{fr(n)} voitures. Les voitures de société comptent là où vit ou travaille leur utilisateur.", SRC, f'bilan {y}', D['xy'], th='mobilite', pol='go')
    if c['parc']:
        ys = sorted(c['parc']); y = ys[-1]; n, t = c['parc'][y]
        prev = (f" Un an plus tôt : {fr(c['parc'][ys[-2]][0] / c['parc'][ys[-2]][1] * 100, 1)} %." if len(ys) > 1 else '')
        add('fr', 'voiture', 'France hexagonale', fr(n / t * 100, 1) + ' %', f"des voitures en circulation sont électriques au 1er janvier {y}.",
            f"{fr(n)} voitures sur {fr(t / 1e6, 1)} millions : le parc change bien plus lentement que les ventes.{prev}",
            SRC, f'au 1er janv. {y}', th='mobilite', pol='info')

# ---------------------------------------------------------------- EUROPE ET MONDE : part des voitures neuves électriques (AIE, via Our World in Data)
OWID_EV = 'https://ourworldindata.org/grapher/electric-car-sales-share.csv?v=1&csvType=full&useColumnShortNames=false'
def ev_monde(L):
    def fetch():
        out = {}
        rows = list(csv.reader(io.StringIO(get(OWID_EV).decode('utf-8-sig'))))
        for r in rows[1:]:
            if len(r) >= 4 and r[2].isdigit() and r[3]:
                if r[0] not in out or int(r[2]) > out[r[0]][0]: out[r[0]] = [int(r[2]), num(r[3])]
        return out
    c = cached('ev-monde.json', 24 * 7, fetch)
    SRC = 'AIE, Global EV Outlook (via Our World in Data)'
    CTX = "Électriques à batterie et hybrides rechargeables, selon l'Agence internationale de l'énergie."
    for s, n_top, n_bas in (('eu', 6, 3), ('mo', 5, 3)):
        vals = sorted(((v, y, c_) for c_, (y, v) in c.items() if c_ in L['pays'] and L['pays'][c_]['scales'] in (s, 'both')), reverse=True)
        for v, y, c_ in vals[:n_top] + [x for x in vals[-n_bas:] if x not in vals[:n_top]]:
            P = L['pays'][c_]
            add(s, 'voiture', P['fr'], fr(v) + ' %', f"des voitures neuves vendues en {y} sont électriques.", CTX, SRC, str(y), P[s], P[s + '_id'],
                th='mobilite', pol='go' if v >= 20 else 'no')
    for name, s, place in (('World', 'mo', 'Monde'), ('European Union (27)', 'eu', 'Union européenne'), ('Europe', 'eu', 'Europe')):
        if name in c:
            y, v = c[name]
            add(s, 'voiture', place, fr(v) + ' %', f"des voitures neuves vendues en {y} sont électriques.", CTX, SRC, str(y), th='mobilite', pol='go' if v >= 20 else 'no')
            if s == 'eu': break

# ---------------------------------------------------------------- SOLUBLE(S) : l'onglet Podcast et les liens « pour aller plus loin »
EPISODES = 'https://csoluble.media/data/episodes.csv'
MOTS = {  # mots repérés dans le titre, les thèmes et la catégorie d'un épisode
    'energie': ('énergie', 'solaire', 'électricité', 'renouvelable', 'éolien', 'nucléaire'),
    'eau': ("l'eau", ' eau', 'rivière', 'sécheresse', 'nappe'),
    'climat': ('climat', 'réchauffement', 'giec', 'canicule', 'chaleur'),
    'territoires': ('territoire', 'urbanisme', 'artificialisation', 'collectivité', 'mairie'),
    'logement': ('logement', 'rénovation', 'habitat', 'immobilier'),
    'reemploi': ('réemploi', 'réparation', 'déchet', 'recyclage', 'seconde main', 'économie circulaire'),
    'vivant': ('biodiversité', 'espèce', 'abeille', 'forêt', 'arbre', 'océan'),
    'mobilite': ('vélo', 'mobilité', 'transport', 'train', 'voiture', 'covoiturage'),
    'violences': ('violence', 'féminicide', 'harcèlement', 'agression'),
    'egalite': ('égalité femmes', 'égalité entre', 'féminis', 'parité', 'sexisme', 'droits des femmes', 'menstruel'),
    'alimentation': ('alimentation', 'agricult', ' bio ', 'biologique', 'cantine', 'paysan', 'manger', 'ferme'),
    'air': ("pollution de l'air", "qualité de l'air", 'pollution atmosphérique'),
}
EPI = {}  # thème → épisodes (du plus récent au plus ancien)
LISTE_EPS = []  # épisodes pour le lecteur de l'onglet Podcast (data.json → « episodes »)
ACAST_RSS = 'https://feeds.acast.com/public/shows/solubles'
# Adresses acceptées pour chaque lien d'épisode : tout le reste est écarté (même règle côté navigateur)
import re as _re
URL_OK = {
    'img': _re.compile(r'^https://csoluble\.media/wp-content/uploads/[A-Za-z0-9\-._~/%]+\.(?:webp|jpe?g|png)$', _re.I),
    'a': _re.compile(r'^https://sphinx\.acast\.com/[A-Za-z0-9\-._~/%]+\.mp3$'),
    'sp': _re.compile(r'^https://open\.spotify\.com/episode/[A-Za-z0-9]+$'),
    'ap': _re.compile(r'^https://podcasts\.apple\.com/[A-Za-z0-9\-._~/%?=&]+$'),
    'dz': _re.compile(r'^https://(?:(?:www\.)?deezer\.com/[A-Za-z0-9\-._~/%?=&]+|link\.deezer\.com/s/[A-Za-z0-9]+)$'),
    'yt': _re.compile(r'^https://(?:youtu\.be|www\.youtube\.com)/[A-Za-z0-9\-._~/%?=&]+$'),
    'p': _re.compile(r'^https://csoluble\.media/[A-Za-z0-9\-._~/%]*$')}
def url_sure(cle, u):
    u = urllib.parse.quote((u or '').strip(), safe=':/?=&%#-._~')  # accents (Apple) encodés
    u = u.split('?')[0] if cle in ('sp', 'yt') and 'si=' in u else u  # pas de jeton de suivi dans les liens partagés
    return u if URL_OK[cle].match(u) else None
def audio_acast():
    """Page de l'épisode sur csoluble.media → fichier audio, d'après le flux RSS public d'Acast."""
    import xml.etree.ElementTree as ET
    def fetch():
        root = ET.fromstring(get(ACAST_RSS, timeout=60, cap=20_000_000))
        m = {}
        for it in root.iter('item'):
            enc = it.find('enclosure')
            if enc is None or not enc.get('url'): continue
            u = enc.get('url').split('?')[0]
            m[(it.findtext('link') or '').strip().rstrip('/') + '/'] = u  # par lien (pas toujours la page csoluble.media)
            m['t:' + cle_titre(it.findtext('title'))] = u                 # et par titre
            try:  # enfin par jour de publication, seulement s'il n'y a qu'un épisode ce jour-là
                import email.utils
                j = 'd:' + email.utils.parsedate_to_datetime(it.findtext('pubDate')).date().isoformat()
                m[j] = None if j in m else u
            except (TypeError, ValueError):
                pass
        return {k: v for k, v in m.items() if v}
    return cached('acast-v2.json', 6, fetch)
def cle_titre(t):
    import unicodedata
    t = unicodedata.normalize('NFKD', str(t or '').lower())
    return ''.join(c for c in t if c.isalnum())[:60]
def minutes(d):
    try:
        parts = [int(x) for x in str(d).split(':')]
        sec = sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
        return f'{round(sec / 60)} min' if sec else ''
    except ValueError:
        return ''
EPS_TOUS = {}  # identifiant → épisode
def court(r):
    t = (r.get('seo_title_yoast') or r.get('title') or '').split(' - Avec')[0]
    return t[:70]
def podcast(L):
    CH = ('id', 'title', 'date', 'guest', 'category', 'themes', 'link_page', 'seo_title_yoast', 'questionprincipale', 'actionsconcretes', 'resumeia2lignes', 'genre',
          'duration', 'link_image', 'link_spotify', 'link_apple', 'link_deezer', 'link_youtube')
    rows = cached('episodes-v2.json', 6, lambda: [{k: r.get(k) for k in CH} for r in table(get(EPISODES))
                                               if (r.get('link_page') or '').startswith('https://csoluble.media/') and (r.get('date') or '')[:4].isdigit()])
    rows.sort(key=lambda r: r['date'], reverse=True)
    EPI.clear(); EPS_TOUS.clear()
    EPS_TOUS.update({r.get('id'): r for r in rows})
    for r in rows:
        titre = ' ' + (r.get('title') or '').lower() + ' '
        autres = ' ' + ' '.join([r.get('category') or ''] + (r.get('themes') or '').split(',')[:4]).lower() + ' '
        # un thème compte s'il est dans le titre, ou à la fois dans la catégorie et les premiers mots-clés
        score = {t: 2 * any(m in titre for m in mots) + sum(m in autres for m in mots) for t, mots in MOTS.items()}
        ths = [t for t, v in sorted(score.items(), key=lambda kv: -kv[1]) if v >= 2]
        r['_th'] = ths
        for t in ths: EPI.setdefault(t, []).append(r)
    SRC = 'Soluble(s), le podcast'
    try:
        audio = audio_acast()
    except Exception as e:  # sans le flux Acast, la liste reste, sans lecture sur place
        audio = {}; print('Acast :', type(e).__name__, e, file=sys.stderr)
    LISTE_EPS.clear()
    for r in rows[:60]:
        n = (r.get('id') or '').replace('ep', '')
        x = {'id': r.get('id'), 'n': n if n.isdigit() else '', 't': (r.get('title') or '')[:160], 'g': (r.get('guest') or '')[:80], 'd': r['date'][:10],
             'dur': minutes(r.get('duration')), 'th': r.get('_th') or ['societe'], 'q': (r.get('questionprincipale') or r.get('resumeia2lignes') or '').strip()[:220]}
        page = (r.get('link_page') or '').rstrip('/') + '/'
        for cle, v in (('p', page), ('img', r.get('link_image')), ('a', audio.get(page) or audio.get('t:' + cle_titre(r.get('title'))) or audio.get('d:' + r['date'][:10])), ('sp', r.get('link_spotify')),
                       ('ap', r.get('link_apple')), ('dz', r.get('link_deezer')), ('yt', r.get('link_youtube'))):
            u = url_sure(cle, v)
            if u: x[cle] = u
        if x.get('p') and x['t']: LISTE_EPS.append(x)
    for r in rows[:60]:
        q = (r.get('questionprincipale') or r.get('resumeia2lignes') or court(r)).strip()
        a = (r.get('actionsconcretes') or '').strip()
        n = (r.get('id') or '').replace('ep', '')
        add('po', 'micro', r.get('guest') or 'Soluble(s)', f'ÉP. {n}' if n.isdigit() else 'ÉPISODE', q,
            ('À faire : ' + a) if a else court(r), SRC, dfr(r['date']), th=(r['_th'] or ['societe'])[0], pol='go', u=r['link_page'])
    g = collections.Counter(r.get('genre') for r in rows)
    if g['F'] + g['H']:
        add('po', 'parite', 'Soluble(s)', fr(g['F'] / (g['F'] + g['H']) * 100) + ' %', "des invités du podcast sont des femmes.",
            f"{fr(g['F'])} femmes et {fr(g['H'])} hommes sur {fr(len(rows))} épisodes. Le podcast s'applique la règle qu'il observe ailleurs.",
            SRC, "à ce jour", th='egalite', pol='go' if g['F'] >= g['H'] * 0.9 else 'no')
# Liens choisis à la main : un signal n'a de lien que si un épisode traite précisément du même sujet.
# (type de signal, échelles concernées, épisodes du plus précis au moins précis)
LIENS = [('secheresse', 'fr', ['ep129', 'ep58']), ('nappe', 'fr', ['ep129', 'ep58']), ('riviere', 'fr', ['ep58', 'ep129']),
         ('feu', 'fr eu mo', ['ep131']), ('catnat', 'fr', ['ep95']), ('temperature', 'fr eu mo', ['ep128', 'ep133']),
         ('co2', 'fr eu mo', ['ep48']), ('voiture', 'fr eu mo', ['ep122', 'ep16']), ('borne', 'fr', ['ep122']),
         ('train', 'fr eu', ['ep3']), ('solaire', 'fr', ['ep8']), ('eolien', 'fr', ['ep8']),
         ('enr', 'fr', ['ep8', 'ep59']), ('sobriete', 'fr', ['ep8']), ('atlas', 'fr', ['ep69']), ('espece', 'fr', ['ep69']), ('champ', 'fr', ['ep88', 'ep125']),
         ('air', 'fr', ['ep117']), ('crue', 'fr', ['ep95', 'ep112']), ('ecowatt', 'fr', ['ep8', 'ep59']), ('vigilance', 'fr', ['ep95', 'ep112'])]
def lier_episodes():
    """Ajoute « Sur ce sujet dans Soluble(s) » aux signaux qui ont un épisode précis (liste LIENS)."""
    par_id = {r.get('id'): r for eps in EPI.values() for r in eps}
    par_id.update(EPS_TOUS)
    regles = {k: (sc.split(), ids) for k, sc, ids in LIENS}
    for e in EV:
        if e['s'] == 'po' or 'u' in e: continue
        if e['k'] == 'ecoute':  # violences : l'épisode dépend du type de violence
            ids = ['ep132', 'ep23'] if 'sexuelles' in e['t'] else ['ep46', 'ep51'] if 'hébergement' in e['t'] else ['ep46', 'ep94']
        elif e['k'] in regles and e['s'] in regles[e['k']][0]:
            ids = regles[e['k']][1]
        else:
            continue
        ids = [i for i in ids if i in par_id]
        if not ids: continue
        r = par_id[ids[int(e['id'], 16) % len(ids)]]
        e['u'], e['ut'] = r['link_page'][:300], court(r)

# ---------------------------------------------------------------- ÉGALITÉ : femmes élues (Répertoire national des élus)
RNE = {'maires': DG + '2876a346-d50c-4911-934e-19ee07b0e503', 'deputes': DG + '1ac42ff4-1336-44f8-a221-832039dbc142',
       'senateurs': DG + 'b78f8945-509f-4609-a4a7-3048b8370479'}
def elues(L):
    def fetch():
        out = {}
        for k, url in RNE.items():
            n, f, dep = 0, 0, collections.defaultdict(lambda: [0, 0])
            for r in table(get(url)):
                sexe = next((v for kk, v in r.items() if kk and 'sexe' in kk.lower()), '')
                if sexe not in ('F', 'M'): continue
                n += 1; f += sexe == 'F'
                if k == 'maires':
                    d = next((v for kk, v in r.items() if kk and kk.lower().startswith('code du d')), '') or ''
                    dep[d][0] += 1; dep[d][1] += sexe == 'F'
            out[k] = {'n': n, 'f': f, 'dep': dep}
        return out
    c = cached('elues.json', 24 * 7, fetch)
    SRC = "Répertoire national des élus (ministère de l'Intérieur)"
    m = c['maires']
    if m['n']:
        add('fr', 'parite', 'France entière', fr(m['f'] / m['n'] * 100) + ' %', "des maires sont des femmes.",
            f"{fr(m['f'])} maires sur {fr(m['n'])}. Depuis mars 2026, toutes les listes municipales sont paritaires ; les fauteuils de maire, non.",
            SRC, 'répertoire à jour', th='egalite', pol='no' if m['f'] / m['n'] < 0.4 else 'go')
    for k, txt in (('deputes', "des députés sont des femmes."), ('senateurs', "des sénateurs sont des femmes.")):
        v = c.get(k) or {}
        if v.get('n'):
            add('fr', 'parite', 'France entière', fr(v['f'] / v['n'] * 100) + ' %', txt, f"{fr(v['f'])} sur {fr(v['n'])} élus en fonction.",
                SRC, 'répertoire à jour', th='egalite', pol='no' if v['f'] / v['n'] < 0.4 else 'go')
    deps = sorted(((f / n * 100, d, f, n) for d, (n, f) in m['dep'].items() if n >= 50 and d in L['dep']), reverse=True)
    for p, d, f, n in deps[:4] + [x for x in deps[-3:] if x not in deps[:4]]:
        D = L['dep'][d]
        add('fr', 'parite', D['n'], fr(p) + ' %', "des maires du département sont des femmes.", f"{fr(f)} maires sur {fr(n)} communes.",
            SRC, 'répertoire à jour', D['xy'], th='egalite', pol='no' if p < 40 else 'go')

# ---------------------------------------------------------------- ÉGALITÉ, EUROPE ET MONDE : femmes au Parlement (Banque mondiale, d'après l'UIP)
WB_PARL = 'https://api.worldbank.org/v2/country/all/indicator/SG.GEN.PARL.ZS?format=json&mrnev=1&per_page=400'
WB_NOMS = {'Russian Federation': 'Russia', 'Egypt, Arab Rep.': 'Egypt', 'Iran, Islamic Rep.': 'Iran', 'Korea, Rep.': 'South Korea',
           'Turkiye': 'Turkey', 'Venezuela, RB': 'Venezuela', 'Slovak Republic': 'Slovakia', 'Viet Nam': 'Vietnam', 'Czech Republic': 'Czechia',
           'Congo, Dem. Rep.': 'Democratic Republic of Congo', 'Yemen, Rep.': 'Yemen', 'Syrian Arab Republic': 'Syria', 'Lao PDR': 'Laos',
           'Kyrgyz Republic': 'Kyrgyzstan', 'Gambia, The': 'Gambia', 'Bahamas, The': 'Bahamas', "Cote d'Ivoire": "Cote d'Ivoire"}
def parlements(L):
    def fetch():
        data = json.loads(get(WB_PARL))
        return {WB_NOMS.get(r['country']['value'], r['country']['value']): [r['date'], r['value']] for r in data[1] if r.get('value') is not None}
    c = cached('parlements.json', 24 * 7, fetch)
    SRC = "Banque mondiale, d'après l'Union interparlementaire"
    for s, n_top, n_bas in (('eu', 5, 3), ('mo', 5, 3)):
        vals = sorted(((v, y, k) for k, (y, v) in c.items() if k in L['pays'] and L['pays'][k]['scales'] in (s, 'both')), reverse=True)
        for v, y, k in vals[:n_top] + [x for x in vals[-n_bas:] if x not in vals[:n_top]]:
            P = L['pays'][k]
            add(s, 'parite', P['fr'], fr(v) + ' %', "des sièges du Parlement national sont occupés par des femmes.",
                "Chambre basse ou unique. La parité, c'est 50 %.", SRC, str(y), P[s], P[s + '_id'], th='egalite', pol='go' if v >= 40 else 'no')
    if 'World' in c:
        y, v = c['World']
        add('mo', 'parite', 'Monde', fr(v) + ' %', "des sièges des parlements du monde sont occupés par des femmes.",
            "Moyenne mondiale, chambre basse ou unique. La parité, c'est 50 %.", SRC, str(y), th='egalite', pol='no')

# ---------------------------------------------------------------- ALIMENTATION : agriculture biologique (Agence Bio)
BIO = DG + '63bafa6f-af79-41f4-b16f-3b79be36a410'
def agriculture_bio(L):
    def fetch():
        nat, dep = collections.defaultdict(lambda: [0.0, 0.0, 0.0]), {}
        for r in table(get(BIO)):
            y = r.get('annee'); d = (r.get('codedepartement') or '').strip()
            if not y: continue
            v = nat[y]; sb, c1, ne = num(r.get('surfbio')), num(r.get('surfc1')), num(r.get('nb_exp'))
            v[0] += sb; v[1] += c1; v[2] += ne
            dep[f'{d}|{y}'] = sb
        return {'nat': nat, 'dep': dep}
    c = cached('bio.json', 24 * 30, fetch)
    SRC = 'Agence Bio, surfaces et opérateurs certifiés'
    ys = sorted(c['nat']); y, p = ys[-1], ys[-2]
    sb, c1, ne = c['nat'][y]; sbp, c1p, nep = c['nat'][p]
    add('fr', 'champ', 'France entière', fr(sb / 1e6, 2) + ' M ha', f"cultivés en bio en {y}, conversion comprise.",
        f"{signe(pct(sb, sbp))} sur un an. {fr(ne)} fermes bio ({signe(pct(ne, nep))}).", SRC, f'bilan {y}', th='alimentation',
        pol='go' if sb >= sbp else 'no')
    pic = max(ys, key=lambda a: c['nat'][a][1])
    add('fr', 'champ', 'France entière', fr(c1) + ' ha', f"entrés en conversion bio en {y} (première année).",
        f"Contre {fr(c['nat'][pic][1])} ha en {pic}, l'année record. Les conversions disent si le bio continue de gagner du terrain.",
        SRC, f'bilan {y}', th='alimentation', pol='go' if c1 >= c1p else 'no')
    var = []
    for k, v in c['dep'].items():
        d, a = k.split('|')
        if a == y and d in L['dep'] and f'{d}|{p}' in c['dep']: var.append((v - c['dep'][f'{d}|{p}'], d, v))
    var.sort(reverse=True)
    for g, d, v in var[:4] + [x for x in var[-3:] if x not in var[:4]]:
        D = L['dep'][d]
        add('fr', 'champ', D['n'], ('+' if g >= 0 else '−') + fr(abs(g)) + ' ha', f"de surfaces bio en un an dans le département ({p} → {y}).",
            f"{fr(v)} ha cultivés en bio en {y}, conversion comprise.", SRC, f'bilan {y}', D['xy'], th='alimentation', pol='go' if g >= 0 else 'no')

# ---------------------------------------------------------------- VIVANT : alertes de perte de forêt tropicale (Global Forest Watch, UMD/GLAD et WUR) — clé gratuite
GFW = 'https://data-api.globalforestwatch.org/dataset/gadm__integrated_alerts__iso_daily_alerts/latest/query/json?'
GFW_PAYS = {'BRA': 'Brésil', 'BOL': 'Bolivie', 'COD': 'RD Congo', 'IDN': 'Indonésie', 'PER': 'Pérou', 'COL': 'Colombie', 'MYS': 'Malaisie',
            'PRY': 'Paraguay', 'VEN': 'Venezuela', 'MEX': 'Mexique', 'NIC': 'Nicaragua', 'CMR': 'Cameroun', 'AGO': 'Angola', 'MOZ': 'Mozambique',
            'COG': 'Congo', 'GAB': 'Gabon', 'CIV': "Côte d'Ivoire", 'GHA': 'Ghana', 'LAO': 'Laos', 'MMR': 'Birmanie', 'PNG': 'Papouasie-Nouvelle-Guinée',
            'ARG': 'Argentine', 'ECU': 'Équateur', 'GUY': 'Guyana', 'SUR': 'Suriname', 'GUF': 'Guyane', 'MDG': 'Madagascar', 'CAF': 'Centrafrique'}
GFW_EN = {'BRA': 'Brazil', 'IDN': 'Indonesia', 'COL': 'Colombia', 'PER': 'Peru', 'PRY': 'Paraguay'}  # pays placés sur la carte du monde
def deforestation(L):
    cle = os.environ.get('GFW_KEY', '').strip().strip('"\'')
    if not cle: return  # clé Global Forest Watch pas encore créée : la source est simplement absente
    import re as _r
    if not _r.fullmatch(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}', cle):  # jamais la clé elle-même dans le diagnostic
        raise ValueError(f"le secret GFW_KEY n'a pas la forme d'une clé (36 caractères attendus, {len(cle)} reçus)")
    today = dt.date.today()
    y = today.year if today >= dt.date(today.year, 2, 1) else today.year - 1
    fin = today - dt.timedelta(days=7) if y == today.year else dt.date(y, 12, 31)  # les derniers jours ne sont pas encore confirmés
    def somme(d0, d1):
        sql = ("SELECT iso, SUM(alert_area__ha) AS ha FROM data WHERE gfw_integrated_alerts__date >= '%s' AND gfw_integrated_alerts__date <= '%s' "
               "AND gfw_integrated_alerts__confidence IN ('high', 'highest') AND is__umd_regional_primary_forest_2001 = true GROUP BY iso") % (d0, d1)
        import hashlib
        empreinte = hashlib.sha256(cle.encode()).hexdigest()[:8]  # pour reconnaître la clé sans jamais l'afficher
        d, msg, code = None, '', 0
        for url, entetes in ((GFW + urllib.parse.urlencode({'sql': sql}), {'x-api-key': cle}),
                             (GFW + urllib.parse.urlencode({'sql': sql, 'x-api-key': cle}), {})):  # l'API accepte aussi la clé en paramètre
            req = urllib.request.Request(url, headers={**entetes, 'User-Agent': UA, 'Accept': 'application/json'})
            try:
                with urllib.request.urlopen(req, timeout=120) as r: d = json.loads(r.read(5_000_000))
                break
            except urllib.error.HTTPError as e:  # on garde le message du serveur pour comprendre la panne
                code = e.code
                try: msg = json.loads(e.read(2000)).get('message', '')
                except Exception: msg = ''
                if e.code != 403: break
        if d is None:
            raise ConnectionError(f"Global Forest Watch HTTP {code} (clé {empreinte}) : {str(msg)[:120]}")
        return {x['iso']: num(x.get('ha')) for x in d.get('data') or [] if x.get('iso')}
    def fetch():
        un_an = lambda d: d.replace(year=d.year - 1) if not (d.month == 2 and d.day == 29) else d.replace(year=d.year - 1, day=28)
        return {'cur': somme(dt.date(y, 1, 1).isoformat(), fin.isoformat()),
                'prev': somme(dt.date(y - 1, 1, 1).isoformat(), un_an(fin).isoformat())}
    D = cached('gfw.json', 24, fetch)
    tot, prev = sum(D['cur'].values()), sum(D['prev'].values())
    if not 1e4 < tot < 5e7: raise Incoherent(f'alertes forêt : {tot} ha')
    SRC = 'Global Nature Watch (ex-Global Forest Watch), alertes intégrées (UMD/GLAD, WUR)'
    periode = f"depuis le 1er janvier {y}" if y == today.year else f"en {y}"
    top = sorted(D['cur'].items(), key=lambda kv: -kv[1])[:3]
    noms = ', '.join(GFW_PAYS.get(k, k) for k, _ in top)
    comparable = prev and 1 / 3 < tot / prev < 3  # la couche a changé de méthode en 2025 : pas de comparaison à travers ce saut
    comp = f" {signe(pct(tot, prev))} par rapport à la même période de {y - 1}." if comparable else ''
    ha = lambda v: fr(v / 1e6, 2) + ' M ha' if v >= 1e6 else fr(v) + ' ha'
    add('mo', 'foret', 'Monde (tropiques)', ha(tot), f"de forêts tropicales primaires touchés par des perturbations repérées par satellite {periode}.",
        f"Coupes, feux, tempêtes… : alertes de confiance haute, pas toutes définitives.{comp} Pays les plus touchés : {noms}.", SRC, f"jusqu'au {dfr(fin.isoformat())}",
        th='vivant', pol='no')
    for iso, v in top + [kv for kv in D['cur'].items() if kv[0] in GFW_EN and kv not in top]:
        P = L['pays'].get(GFW_EN.get(iso, ''))
        if not P or not P.get('mo') or v < 1000: continue
        pv = D['prev'].get(iso, 0)
        add('mo', 'foret', P['fr'], ha(v), f"de forêt primaire touchés par des perturbations repérées par satellite {periode}.",
            (f"{signe(pct(v, pv))} par rapport à la même période de {y - 1}. " if pv and 1 / 3 < v / pv < 3 else '') + "Coupes, feux, tempêtes… : alertes de confiance haute.",
            SRC, f"jusqu'au {dfr(fin.isoformat())}", P['mo'], P.get('mo_id'), th='vivant', pol='no' if not pv or v >= pv or not 1 / 3 < v / pv < 3 else 'go')

# ---------------------------------------------------------------- EAU : petits cours d'eau à sec (Observatoire national des étiages, OFB, via Hub'Eau)
# ---------------------------------------------------------------- EAU : qualité de l'eau du robinet (contrôle sanitaire des ARS, Hub'Eau)
# Les résultats arrivent avec 4 à 6 semaines de retard : on fait le bilan du mois M-2 (en décembre : octobre).
QEP = 'https://hubeau.eaufrance.fr/api/v1/qualite_eau_potable/resultats_dis?'
PAS_PESTICIDE = ('perfluoro', 'pfas', 'acrylamide', 'benzo', 'hap', 'hydrocarbure', 'vinyl', 'épichlor', 'epichlor', 'microcystine', 'bromate')
def limite(txt):
    m = re.match(r'\s*<=?\s*([\d.,]+)\s*(\S+)', txt or '')
    return (float(m.group(1).replace(',', '.')), m.group(2)) if m else (None, None)
def eau_robinet(L):
    today = dt.date.today()
    y, m = (today.year, today.month - 2) if today.month > 2 else (today.year - 1, today.month + 10)
    d0 = dt.date(y, m, 1); d1 = (d0 + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
    base = {'date_min_prelevement': str(d0), 'date_max_prelevement': str(d1)}
    def compte(**q):
        return json.loads(get(QEP + urllib.parse.urlencode({**base, **q, 'size': 1, 'fields': 'code_parametre'})))['count']
    def fetch():
        tot = {'pest': compte(code_parametre='6276'), 'no3': compte(code_parametre='1340'), 'pfas': compte(code_parametre='8847')}
        if tot['no3'] < 1000: raise Incoherent(f"eau du robinet : {tot['no3']} analyses de nitrates seulement en {d0:%Y-%m}")
        champs = 'code_prelevement,code_parametre,libelle_parametre,resultat_numerique,limite_qualite_parametre,code_commune,code_departement'
        q = {**base, 'conformite_limites_pc_prelevement': 'N', 'fields': champs, 'size': 20000}
        lignes, page = [], 1
        while True:
            r = json.loads(get(QEP + urllib.parse.urlencode({**q, 'page': page}), timeout=180))
            lignes += r.get('data') or []
            if r['count'] > 150_000: raise Incoherent(f"eau du robinet : {r['count']} lignes non conformes, anormal")
            if not r.get('next') or page >= 8: break
            page += 1
        dep = {}
        for x in lignes:
            v, unite = limite(x.get('limite_qualite_parametre'))
            val, lib = x.get('resultat_numerique'), (x.get('libelle_parametre') or '')
            if v is None or not isinstance(val, (int, float)) or val <= v: continue
            if x.get('code_parametre') == '1340': cat = 'no3'
            elif x.get('code_parametre') in ('8847', '9268'): cat = 'pfas'
            elif unite == 'µg/L' and v in (0.1, 0.5) and not any(k in lib.lower() for k in PAS_PESTICIDE): cat = 'pest'
            else: continue
            dep.setdefault(cat, []).append([x.get('code_prelevement'), x.get('code_commune'), x.get('code_departement'), lib])
        return {'tot': tot, 'dep': dep, 'mois': f'{d0:%Y-%m}'}
    c = cached(f'eau-robinet-{d0:%Y-%m}.json', 24 * 7, fetch)
    mois = f"{MOIS_LONG[d0.month - 1]} {d0.year}"
    SRC = "Ministère de la Santé (ARS), contrôle sanitaire de l'eau potable, via Hub'Eau"
    w = f'{MOIS[d0.month-1]} {d0.year}'
    NOTE = "Un dépassement n'impose pas toujours de restriction : l'ARS décide au cas par cas."
    QUOI = {'pest': ('pesticides', 'pest', "la limite de qualité pour les pesticides (0,1 µg/L par substance)"),
            'no3': ('nitrates', 'no3', "la limite de 50 mg/L de nitrates"),
            'pfas': ('PFAS', 'pfas', "la limite pour la somme de 20 PFAS (0,1 µg/L)")}
    for cat, (nom, k, lim) in QUOI.items():
        rows = c['dep'].get(cat) or []
        prel = {r[0] for r in rows}; communes = {r[1] for r in rows if r[1]}
        if not prel: continue
        top = collections.Counter(r[3] for r in rows).most_common(1)[0][0] if cat == 'pest' else None
        add('fr', 'eau', 'France', fr(len(prel)), f"prélèvement{'s' if len(prel) > 1 else ''} d'eau du robinet au-dessus de {lim} en {mois}.",
            f"{fr(len(communes))} commune{'s' if len(communes) > 1 else ''} concernée{'s' if len(communes) > 1 else ''}, sur {fr(c['tot'][k])} prélèvements analysés."
            + (f" Surtout : {top[0].lower() + top[1:]}." if top else '') + ' ' + NOTE, SRC, w, th='eau', pol='no')
        par_dep = collections.Counter()
        for p_, com, dp, _ in {(r[0], r[1], r[2], '') for r in rows}: par_dep[dp] += 1
        for dp, n in par_dep.most_common(3 if cat == 'pest' else 2):
            if dp not in L['dep'] or n < 5: continue
            D = L['dep'][dp]
            add('fr', 'eau', D['n'], fr(n), f"prélèvement{'s' if n > 1 else ''} d'eau du robinet au-dessus de la limite pour les {nom} en {mois}.",
                f"Contrôle sanitaire de l'ARS. {NOTE}", SRC, w, D['xy'], th='eau', pol='no')

ONDE = 'https://hubeau.eaufrance.fr/api/v1/ecoulement/observations.csv'
def etiages(L):
    def fetch():
        q = urllib.parse.urlencode({'date_observation_min': (dt.date.today() - dt.timedelta(days=40)).isoformat(), 'size': 20000,
                                    'fields': 'code_station,code_departement,date_observation,code_ecoulement'})
        return [[r.get('code_departement') or '', (r.get('date_observation') or '')[:10], r.get('code_ecoulement') or '']
                for r in table(get(f'{ONDE}?{q}', timeout=120))]
    rows = cached('onde.json', 12, fetch)
    if len(rows) < 200: raise ValueError(f"Onde : {len(rows)} observations seulement")
    SRC = "OFB, Observatoire national des étiages Onde (Hub'Eau)"
    par = collections.defaultdict(list)
    for d, j, c in rows:
        if d in L['dep'] and j and c: par[d].append((j, c))
    deps, tot, sec, jours = [], 0, 0, []
    for d, obs in par.items():
        j = max(o[0] for o in obs); der = [c for jj, c in obs if jj == j]  # la dernière tournée du département
        n, s_ = len(der), sum(1 for c in der if c in ('2', '3'))  # 2 : écoulement non visible, 3 : à sec
        if n < 15: continue  # trop peu de stations ce jour-là pour en tirer une part
        tot += n; sec += s_; jours.append(j); deps.append((s_ / n * 100, d, s_, n, j))
    if tot < 300: raise ValueError('Onde : trop peu de relevés récents')
    j0, j1 = min(jours), max(jours)
    fj = lambda iso: dfr(iso)
    part = sec / tot * 100
    add('fr', 'secheresse', 'France entière', fr(part) + ' %', "des petits cours d'eau observés étaient à sec ou sans courant visible, lors des derniers relevés.",
        f"{fr(sec)} stations sur {fr(tot)}, dans {len(deps)} départements, " + (f"entre le {fj(j0)} et le {fj(j1)}. " if j0 != j1 else f"le {fj(j1)}. ") + "Des ruisseaux de tête de bassin, que les autres réseaux de mesure suivent peu.",
        SRC, f"relevés jusqu'au {fj(j1)}", th='eau', pol='no' if part >= 15 else 'info')
    for v, d, s_, n, j in sorted(deps, reverse=True)[:8]:
        if v < 25: break
        D = L['dep'][d]
        add('fr', 'secheresse', D['n'], fr(v) + ' %', "des petits cours d'eau observés dans le département étaient à sec ou sans courant visible.",
            f"{s_} stations sur {n}, relevé du {fj(j)} par les agents de l'OFB.", SRC, fj(j), D['xy'], th='eau', pol='no')

# ---------------------------------------------------------------- ALIMENTATION : ventes de pesticides (BNVD, via Hub'Eau, OFB et BRGM)
PHYTO = 'https://hubeau.eaufrance.fr/api/v1/vente_achat_phyto/ventes/substances.csv'
def pesticides(L):
    def fetch():
        out = {}
        for y in range(2015, dt.date.today().year):
            q = urllib.parse.urlencode({'type_territoire': 'National', 'annee_min': y, 'annee_max': y, 'size': 20000,
                                        'fields': 'libelle_substance,quantite,classification,fonction'})
            rows = table(get(f'{PHYTO}?{q}', timeout=120))
            tot = cmr = gly = 0.0; herb = collections.defaultdict(float); subst = collections.defaultdict(float)
            for r in rows:
                v = num(r.get('quantite')); tot += v; subst[r.get('libelle_substance') or ''] += v
                if 'CMR' in (r.get('classification') or ''): cmr += v
                if (r.get('libelle_substance') or '').lower() == 'glyphosate': gly += v
                if (r.get('fonction') or '').startswith('Herbicide'): herb[r.get('libelle_substance') or ''] += v
            if tot <= 0: continue  # année pas encore publiée
            out[str(y)] = {'tot': tot, 'cmr': cmr, 'gly': gly, 'gly_1er': bool(herb) and max(herb, key=herb.get).lower() == 'glyphosate',
                           'soufre': subst.get('soufre', 0.0)}
        return out
    D = cached('pesticides.json', 24 * 30, fetch)
    ys = sorted(D)
    if len(ys) < 3: raise ValueError('ventes de pesticides : trop peu d\'années')
    y, p = ys[-1], ys[-2]; C, P = D[y], D[p]
    if not 20e6 < C['tot'] < 200e6: raise Incoherent(f"ventes de pesticides {C['tot']} kg")
    SRC = "BNVD, ventes de pesticides (Hub'Eau, OFB et BRGM)"
    t = lambda kg: fr(kg / 1000) + ' t'
    add('fr', 'pesticide', 'France entière', t(C['tot']), f"de substances actives de pesticides vendues en {y}.",
        f"{signe(pct(C['tot'], P['tot']))} sur un an. Le soufre, autorisé en bio, pèse {fr(C['soufre'] / C['tot'] * 100)} % de ce total.",
        SRC, f'bilan {y}', th='alimentation', pol='no' if C['tot'] > P['tot'] else 'go')
    pic = max(ys, key=lambda a: D[a]['cmr'])
    add('fr', 'pesticide', 'France entière', t(C['cmr']), f"de pesticides classés cancérogènes, mutagènes ou toxiques pour la reproduction (CMR) vendus en {y}.",
        f"{signe(pct(C['cmr'], P['cmr']))} sur un an. Record depuis 2015 : {t(D[pic]['cmr'])} en {pic}.",
        SRC, f'bilan {y}', th='alimentation', pol='no' if C['cmr'] > P['cmr'] else 'go')
    if C['gly'] > 0:
        pic = max(ys, key=lambda a: D[a]['gly'])
        add('fr', 'pesticide', 'France entière', t(C['gly']), f"de glyphosate vendues en {y}" + (", premier herbicide vendu en France." if C['gly_1er'] else "."),
            f"{signe(pct(C['gly'], P['gly']))} sur un an. Record depuis 2015 : {t(D[pic]['gly'])} en {pic}.",
            SRC, f'bilan {y}', th='alimentation', pol='no' if C['gly'] > P['gly'] else 'go')

# ---------------------------------------------------------------- FAITS ANNUELS saisis à la main (sources publiques, mis à jour une fois par an)
def faits_annuels(L):
    add('fr', 'foret', 'France hexagonale', '39 Mt', "de CO₂ absorbées chaque année par les forêts sur la dernière décennie, contre 63 Mt en 2005-2013.",
        "Le puits de carbone forestier a fondu de près de 40 %. L'inventaire 2026 note qu'il ne se dégrade plus.",
        'IGN, inventaire forestier national', 'édition 2026', th='climat', pol='no')

# ---------------------------------------------------------------- VERSION TEXTE : référencement, accessibilité, moteurs et IA
SITE_URL = 'https://direct.csoluble.media/'
ECHELLES = [('fr', 'France'), ('eu', 'Europe'), ('mo', 'Monde'), ('po', 'Le podcast Soluble(s)')]
NOMS_THEMES = [('energie', 'Énergie'), ('eau', 'Eau'), ('air', 'Air'), ('climat', 'Climat'), ('territoires', 'Territoires'), ('logement', 'Logement'),
               ('reemploi', 'Réemploi'), ('vivant', 'Vivant'), ('mobilite', 'Mobilité'), ('alimentation', 'Alimentation'),
               ('egalite', 'Égalité'), ('violences', 'Violences'), ('societe', 'Société')]
POL_NOMS = {'go': 'Ça avance', 'no': 'Reste à faire', 'info': 'Constat'}
REGLES = ["Chaque fait vient d'une donnée publique, avec sa source et sa date, sans retouche.",
          "Vert : ce qui avance. Rouge : ce qui reste à faire. Blanc : un constat. On montre le rouge autant que le vert.",
          "Un chiffre trop long ou invraisemblable n'est jamais tronqué : le fait est écarté.",
          "Espèces menacées jamais montrées ; observations floutées à 10 km, 50 km pour les groupes sensibles.",
          "Violences : chiffres nationaux uniquement. Élus : des parts de femmes, aucun nom. Logement : aucune adresse.",
          "Aucun cookie sans un geste du visiteur : Google Analytics seulement s'il l'accepte (refus aussi simple que l'accord), Acast seulement s'il lance l'écoute d'un épisode."]
TETE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{titre}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index, follow, max-snippet:-1">
<link rel="canonical" href="{url}etat.html">
<link rel="alternate" type="text/markdown" href="etat.md">
<link rel="icon" href="favicon-32.png" sizes="32x32" type="image/png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Soluble(s)">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{titre}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}etat.html">
<meta property="og:image" content="{url}og.png">
<meta property="article:modified_time" content="{gen}">
<meta name="twitter:card" content="summary_large_image">
<meta name="author" content="Simon Icard, Soluble(s)">
<link rel="stylesheet" href="etat.css">
<script type="application/ld+json">{ld}</script>
</head>
<body><div class="wrap">
<p><a href="./">← La carte en direct</a></p>
<h1>L'état de la transition, <em>en direct</em></h1>
<p class="lead">{n} faits vérifiables, tirés de données publiques, sur ce qui avance et ce qui reste à faire, en France, en Europe et dans le monde. Et {n_ep} épisodes du podcast Soluble(s) pour aller vers les solutions.</p>
<p class="meta">Mis à jour le <time datetime="{gen}">{maj}</time> (heure de Paris). Nouvelle mise à jour toutes les 15 minutes. Une publication de <a href="https://csoluble.media/">Soluble(s)</a>, le podcast des solutions.</p>
<nav aria-label="Sommaire"><ul>"""

# Pages par thème : une adresse stable par sujet, pour les recherches (« sécheresse en direct », « parité élus chiffres »…)
LIB_THEMES = {
    'energie': ('Transition énergétique', "l'électricité, les renouvelables, le biométhane, les nouvelles installations et le signal Écowatt"),
    'eau': ('Eau, sécheresse et crues', "les rivières, les nappes phréatiques, les restrictions d'eau et la vigilance crues"),
    'air': ("Qualité de l'air", "l'indice ATMO du jour dans les communes et les polluants en cause"),
    'climat': ('Climat', "les températures, le CO2, la banquise, les feux, les catastrophes naturelles et la vigilance météo"),
    'territoires': ('Territoires et sols', "l'artificialisation des sols, les plans climat et les forêts"),
    'logement': ('Logement et rénovation', "les diagnostics énergétiques des logements et les passoires thermiques"),
    'reemploi': ('Réemploi et réparation', "la réparation, le réemploi et l'économie circulaire"),
    'vivant': ('Biodiversité', "les espèces observées et les atlas de biodiversité des communes"),
    'mobilite': ('Mobilité durable', "le vélo, le train, le covoiturage, la voiture électrique et la recharge"),
    'alimentation': ('Alimentation et agriculture bio', "l'agriculture biologique et les cantines face aux objectifs EGalim"),
    'egalite': ('Égalité femmes-hommes', "la place des femmes parmi les élus et dans les parlements, et l'index d'égalité dans les entreprises"),
    'violences': ('Violences : chiffres et aides', "les violences enregistrées et les places d'hébergement, avec les numéros d'aide"),
    'societe': ('Société', "l'intérêt du public pour la transition et la vie démocratique")}
PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{titre}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<link rel="canonical" href="{canon}">
<link rel="icon" href="../favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Soluble(s)">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{titre}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{url}og.png">
<meta property="article:modified_time" content="{gen}">
<meta name="twitter:card" content="summary_large_image">
<meta name="author" content="Simon Icard, Soluble(s)">
<link rel="stylesheet" href="../etat.css">
<script type="application/ld+json">{ld}</script>
</head>
<body><div class="wrap">
<p><a href="../">← La carte en direct</a> · <a href="../etat.html">Tous les faits</a></p>
"""
PIED = ('<footer><p><a href="https://csoluble.media/">Soluble(s), le podcast des solutions</a> · '
        '<a href="mailto:podcast&#64;csoluble&#46;media?subject=En%20direct%20%C2%B7%20Erreur">Signaler une erreur</a> · '
        '<a href="../mentions.html">Mentions légales et données personnelles</a> · <a href="../llms.txt">llms.txt</a></p></footer></div></body></html>')
def publier_pages(out, pages_th, maj, h):
    ev, gen = out['events'], out['generated']
    def ld_txt(x): return json.dumps(x, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e')
    def fil(nom, url): return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'En direct de la transition', 'item': SITE_URL},
        {'@type': 'ListItem', 'position': 2, 'name': nom, 'item': url}]}
    def ecrire(dossier, txt):
        d = os.path.join(SITE, dossier); os.makedirs(d, exist_ok=True)
        tmp = os.path.join(d, 'index.html.tmp'); open(tmp, 'w', encoding='utf-8').write(txt); os.replace(tmp, os.path.join(d, 'index.html'))
    autres = lambda moi: '<nav aria-label="Autres thèmes"><p class="meta">Autres thèmes : ' + ' · '.join(
        f'<a href="../{tk}/">{h(LIB_THEMES[tk][0])}</a>' for tk, _ in pages_th if tk != moi) + ' · <a href="../podcast/">Les épisodes</a></p></nav>'
    for tk, _ in pages_th:
        lib, sujet = LIB_THEMES[tk]
        url = f'{SITE_URL}{tk}/'
        lst = [e for e in ev if e['th'] == tk and e['s'] != 'po']
        titre = f"{lib} : les chiffres en direct, en France et dans le monde · Soluble(s)"
        desc = (f"{len(lst)} faits vérifiables sur {sujet}, tirés de données publiques et mis à jour toutes les 15 minutes : "
                f"ce qui avance, ce qui reste à faire. Mise à jour : {maj}.")
        ld = {'@context': 'https://schema.org', '@graph': [
            {'@type': 'WebPage', '@id': url, 'url': url, 'name': titre, 'description': desc, 'inLanguage': 'fr-FR', 'dateModified': gen,
             'isPartOf': {'@id': SITE_URL + '#site'}, 'about': lib, 'breadcrumb': fil(lib, url),
             'author': {'@id': 'https://csoluble.media/simon-icard/#person'}, 'publisher': {'@id': 'https://csoluble.media/#org'}},
            {'@type': 'Dataset', 'name': f'{lib} : faits sourcés en direct', 'description': desc, 'url': url, 'dateModified': gen,
             'inLanguage': 'fr-FR', 'isAccessibleForFree': True, 'keywords': [lib, 'transition écologique', 'données publiques', 'en direct'],
             'creator': {'@type': 'Organization', '@id': 'https://csoluble.media/#org', 'name': 'Soluble(s)', 'url': 'https://csoluble.media/'},
             'isBasedOn': sorted({e['src'] for e in lst})[:30], 'isPartOf': {'@id': SITE_URL + '#donnees'},
             'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': SITE_URL + 'data.json'}]}]}
        H = [PAGE.format(titre=h(titre), desc=h(desc), canon=url, url=SITE_URL, gen=gen, ld=ld_txt(ld)),
             f'<h1>{h(lib)}, <em>en direct</em></h1>',
             f'<p class="lead">{len(lst)} faits vérifiables sur {h(sujet)}, tirés de données publiques. En vert ce qui avance, en rouge ce qui reste à faire.</p>',
             f'<p class="meta">Mis à jour le <time datetime="{gen}">{maj}</time> (heure de Paris), toutes les 15 minutes. Une publication de <a href="https://csoluble.media/">Soluble(s)</a>.</p>',
             autres(tk)]
        for sc, nom in ECHELLES[:3]:
            l2 = [e for e in lst if e['s'] == sc]
            if not l2: continue
            H.append(f'<section id="{sc}"><h2>{h(nom)}</h2><ul class="sig">')
            for e in l2:
                lien = f'<p><a href="{h(e["u"])}">Sur ce sujet dans Soluble(s) : {h(e.get("ut") or "écouter")}</a></p>' if e.get('u') else ''
                H.append(f'<li id="{e["id"]}"><p class="tag {e["pol"]}">{POL_NOMS[e["pol"]]} · {h(e["p"])}</p><p class="big">{h(e["b"])}</p>'
                         f'<p>{h(e["t"])}</p><p class="ctx">{h(e["c"])}</p><p class="src">Source : {h(e["src"])} · {h(e["w"])}</p>{lien}</li>')
            H.append('</ul></section>')
        eps = EPI.get(tk, [])[:6]
        if eps:
            H.append('<section id="podcast"><h2>Pour aller vers les solutions</h2><ul class="sig">' + ''.join(
                f'<li><p><a href="{h(r["link_page"])}">{h(r.get("title") or "")}</a></p><p class="src">Soluble(s) · {dfr(r["date"])}</p></li>' for r in eps) + '</ul></section>')
        H.append(PIED)
        ecrire(tk, '\n'.join(H))
    # page des épisodes : un sommaire qui renvoie vers les pages de csoluble.media (les pages de référence)
    url = SITE_URL + 'podcast/'
    titre = "Soluble(s), le podcast des solutions : tous les derniers épisodes · En direct de la transition"
    desc = (f"Les {len(LISTE_EPS)} derniers épisodes de Soluble(s), le podcast de journalisme de solutions de Simon Icard : "
            "une question, des solutions concrètes, à écouter sur Spotify, Apple Podcasts, Deezer ou YouTube.")
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'CollectionPage', '@id': url, 'url': url, 'name': titre, 'description': desc, 'inLanguage': 'fr-FR', 'dateModified': gen,
         'isPartOf': {'@id': SITE_URL + '#site'}, 'breadcrumb': fil('Les épisodes', url),
         'mainEntity': {'@type': 'ItemList', 'itemListElement': [
             {'@type': 'ListItem', 'position': i + 1, 'item': {'@type': 'PodcastEpisode', 'url': x['p'], 'name': x['t'], 'datePublished': x['d'],
                                                              **({'episodeNumber': int(x['n'])} if x['n'] else {}),
                                                              'partOfSeries': {'@type': 'PodcastSeries', 'name': 'Soluble(s)', 'url': 'https://csoluble.media/'}}}
             for i, x in enumerate(LISTE_EPS)]}}]}
    plat = [('sp', 'Spotify'), ('ap', 'Apple Podcasts'), ('dz', 'Deezer'), ('yt', 'YouTube')]
    H = [PAGE.format(titre=h(titre), desc=h(desc), canon=url, url=SITE_URL, gen=gen, ld=ld_txt(ld)),
         '<h1>Soluble(s), <em>le podcast</em></h1>',
         '<p class="lead">Une question, des solutions concrètes, des actions à portée de main. Les derniers épisodes, avec leurs liens d\'écoute.</p>',
         '<p class="meta">S\'abonner : <a href="https://podcasts.apple.com/fr/podcast/soluble-s/id1640003869">Apple Podcasts</a> · '
         '<a href="https://open.spotify.com/show/11CYdR9d0vEWmaD5DHZsaH">Spotify</a> · <a href="https://deezer.com/show/4512867">Deezer</a> · '
         '<a href="https://www.youtube.com/@podcastsoluble.s">YouTube</a> · <a href="https://csoluble.media/link">toutes les plateformes</a></p>',
         autres(''), '<ul class="sig">']
    for x in LISTE_EPS:
        meta = ' · '.join(v for v in ((f"Épisode {x['n']}" if x['n'] else ''), dfr(x['d']), x['dur'], x['g']) if v)
        liens = ' · '.join(f'<a href="{h(x[k])}">{n}</a>' for k, n in plat if x.get(k))
        H.append(f'<li><p class="tag go">{h(meta)}</p><p><a href="{h(x["p"])}"><strong>{h(x["t"])}</strong></a></p>'
                 + (f'<p class="ctx">{h(x["q"])}</p>' if x['q'] else '') + (f'<p class="src">Écouter sur : {liens}</p>' if liens else '') + '</li>')
    H += ['</ul>', PIED]
    ecrire('podcast', '\n'.join(H))

def publier_widget(out):
    """widget.json (~15 Ko) pour l'encadré des pages épisodes de csoluble.media :
    pour chaque épisode, son thème ; pour chaque thème, un fait national du moment et l'adresse de sa page."""
    nat = ('France entière', 'France hexagonale', 'France')
    faits = {}
    for tk, _ in NOMS_THEMES:
        if tk == 'violences': continue  # pas de chiffre de violences dans un encadré promotionnel
        lst = [e for e in out['events'] if e['th'] == tk and e['s'] == 'fr' and len(e['b']) + len(e['t']) < 120]
        lst.sort(key=lambda e: (e['p'] not in nat, e['k'] in ('lecture', 'micro')))  # national d'abord ; Wikipédia en dernier recours
        if lst:
            e = lst[0]
            faits[tk] = {'lib': LIB_THEMES[tk][0], 'b': e['b'], 't': e['t'], 'p': e['p'], 'pol': e['pol'], 'src': e['src'][:80],
                         'u': f'{SITE_URL}{tk}/'}
    eps = {}
    for r in EPS_TOUS.values():
        chemin = urllib.parse.urlparse(r.get('link_page') or '').path.rstrip('/') + '/'
        th = next((t for t in (r.get('_th') or []) if t in faits), None)
        if chemin != '/' and th: eps[chemin] = th
    w = {'generated': out['generated'], 'ep': eps, 'th': faits}
    tmp = os.path.join(SITE, 'widget.json.tmp')
    json.dump(w, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, os.path.join(SITE, 'widget.json'))

def publier_textes(out):
    import html
    h = html.escape
    quand = to_paris(out['generated'].replace('Z', '+00:00'))
    maj = f"{quand.day} {MOIS_LONG[quand.month - 1]} {quand.year} à {quand.hour}h{quand.minute:02d}"
    ev = out['events']; n = sum(e['s'] != 'po' for e in ev); n_ep = len(ev) - n
    groupes = [(sc, nom, [(tk, tn, [e for e in ev if e['s'] == sc and e['th'] == tk]) for tk, tn in NOMS_THEMES]) for sc, nom in ECHELLES]
    sources = sorted({e['src'] for e in ev})
    titre = f"L'état de la transition, en direct : {n} faits sourcés · Soluble(s)"
    desc = (f"{n} faits vérifiables sur la transition écologique et sociale, en France, en Europe et dans le monde, tirés de données "
            f"publiques et mis à jour toutes les 15 minutes. Dernière mise à jour : {maj}.")
    ld = {'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebPage', '@id': SITE_URL + 'etat.html', 'url': SITE_URL + 'etat.html', 'name': titre, 'description': desc, 'inLanguage': 'fr-FR',
         'dateModified': out['generated'], 'isPartOf': {'@id': SITE_URL + '#site'}, 'mainEntity': {'@id': SITE_URL + '#donnees'},
         'author': {'@id': 'https://csoluble.media/simon-icard/#person'}, 'publisher': {'@id': 'https://csoluble.media/#org'}},
        {'@type': 'Dataset', '@id': SITE_URL + '#donnees', 'name': 'En direct de la transition : signaux sourcés', 'description': desc,
         'url': SITE_URL + 'etat.html', 'dateModified': out['generated'], 'inLanguage': 'fr-FR', 'isAccessibleForFree': True,
         'creator': {'@type': 'Organization', '@id': 'https://csoluble.media/#org', 'name': 'Soluble(s)', 'url': 'https://csoluble.media/'},
         'author': {'@type': 'Person', '@id': 'https://csoluble.media/simon-icard/#person', 'name': 'Simon Icard', 'url': 'https://csoluble.media/simon-icard/',
                    'jobTitle': 'Journaliste, créateur et producteur du podcast Soluble(s)'},
         'spatialCoverage': ['France', 'Europe', 'Monde'], 'variableMeasured': [t for _, t in NOMS_THEMES[:11]],
         'isBasedOn': sources[:60], 'usageInfo': SITE_URL + 'llms.txt',
         'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': SITE_URL + 'data.json'},
                          {'@type': 'DataDownload', 'encodingFormat': 'text/markdown', 'contentUrl': SITE_URL + 'etat.md'}]}]}
    # le JSON-LD ne peut pas contenir « </script> » : on neutralise les chevrons
    ld_txt = json.dumps(ld, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e')
    H = [TETE.format(titre=h(titre), desc=h(desc), url=SITE_URL, gen=out['generated'], ld=ld_txt, n=n, n_ep=n_ep, maj=maj)]
    H += [f'<li><a href="#{sc}">{h(nom)}</a></li>' for sc, nom, _ in groupes] + ['<li><a href="#methode">Méthode</a></li><li><a href="#sources">Sources</a></li></ul></nav>']
    pages_th = [(tk, tn) for tk, tn in NOMS_THEMES if sum(e['th'] == tk and e['s'] != 'po' for e in ev) >= 2]
    H.append('<nav aria-label="Par thème"><p class="meta">Par thème : ' + ' · '.join(f'<a href="{tk}/">{h(LIB_THEMES[tk][0])}</a>' for tk, _ in pages_th)
             + ' · <a href="podcast/">Les épisodes du podcast</a></p></nav>')
    M = ["# L'état de la transition, en direct (Soluble(s))", '', f"{n} faits vérifiables tirés de données publiques. Mis à jour le {maj} (heure de Paris), toutes les 15 minutes.",
         f"Carte interactive : {SITE_URL} · Données brutes : {SITE_URL}data.json", '']
    for sc, nom, themes in groupes:
        if not any(l for _, _, l in themes): continue
        H.append(f'<section id="{sc}"><h2>{h(nom)}</h2>'); M += [f'## {nom}', '']
        for tk, tn, lst in themes:
            if not lst: continue
            H.append(f'<h3 id="{sc}-{tk}">{h(tn)}</h3><ul class="sig">'); M += [f'### {tn}', '']
            for e in lst:
                lien = ''
                if e.get('u'):
                    lib = "Écouter l'épisode" if sc == 'po' else 'Sur ce sujet dans Soluble(s) : ' + (e.get('ut') or 'écouter')
                    lien = f'<p><a href="{h(e["u"])}">{h(lib)}</a></p>'
                H.append(f'<li id="{e["id"]}"><p class="tag {e["pol"]}">{POL_NOMS[e["pol"]]} · {h(e["p"])}</p><p class="big">{h(e["b"])}</p>'
                         f'<p>{h(e["t"])}</p><p class="ctx">{h(e["c"])}</p><p class="src">Source : {h(e["src"])} · {h(e["w"])}</p>{lien}</li>')
                M.append(f"- **{e['b']}** {e['t']} — {e['p']}. {e['c']} *({POL_NOMS[e['pol']]} · source : {e['src']}, {e['w']})*"
                         + ((f" [Écouter l'épisode]({e['u']})" if sc == 'po' else f" [Sur ce sujet dans Soluble(s) : {e.get('ut') or 'écouter'}]({e['u']})") if e.get('u') else ''))
            H.append('</ul>'); M.append('')
        H.append('</section>')
    H.append('<section id="methode"><h2>Méthode et règles</h2><ul>' + ''.join(f'<li>{h(r)}</li>' for r in REGLES) + '</ul>'
             "<p>Pour citer un fait : « Soluble(s), En direct de la transition, d'après [source], [date] », avec le lien vers cette page.</p></section>")
    H.append('<section id="contact"><h2>Une erreur, une idée ?</h2><p>Un fait vous semble faux ? <a href="mailto:podcast&#64;csoluble&#46;media?subject=En%20direct%20%C2%B7%20Erreur">Signalez-le</a> en indiquant le fait et votre source : il sera vérifié et corrigé. Une donnée publique, une source ou une solution à montrer ? <a href="mailto:podcast&#64;csoluble&#46;media?subject=En%20direct%20%C2%B7%20Proposition">Proposez-la</a>.</p></section>')
    H.append('<section id="sources"><h2>Sources utilisées</h2><ul>' + ''.join(f'<li>{h(x)}</li>' for x in sources) + '</ul>'
             "<p>Chaque fait garde la licence de sa source d'origine (Licence Ouverte, CC BY 4.0, ODbL ou domaine public selon les cas).</p></section>")
    H.append('<footer><p><a href="https://csoluble.media/">Soluble(s), le podcast des solutions</a> · <a href="mailto:podcast&#64;csoluble&#46;media?subject=En%20direct%20%C2%B7%20Erreur">Signaler une erreur</a> · <a href="mentions.html">Mentions légales et données personnelles</a> · <a href="llms.txt">llms.txt</a> · <a href="data.json">data.json</a></p></footer></div></body></html>')
    M += ['## Méthode et règles', ''] + [f'- {r}' for r in REGLES] + ['', "Citer : « Soluble(s), En direct de la transition, d'après [source], [date] ».", '',
          '## Signaler une erreur ou proposer', '', "Un fait vous semble faux, ou vous avez une donnée, une source ou une solution à proposer : écrire à podcast [at] csoluble.media, objet « En direct ».", '',
          '## Sources utilisées', ''] + [f'- {x}' for x in sources] + ['']
    L = ["# En direct de la transition (Soluble(s))", '',
         "> Carte en direct de la transition écologique et sociale : des faits vérifiables, tirés de données publiques ouvertes, sur ce qui avance (vert) et ce qui reste à faire (rouge), en France, en Europe et dans le monde. Mise à jour toutes les 15 minutes. Publiée par Soluble(s), podcast de journalisme de solutions.", '',
         f"État au {maj} (heure de Paris) : {n} faits. Chaque fait porte sa source et sa date ; il garde la licence de sa source d'origine. Merci de citer « Soluble(s), En direct de la transition » et la source d'origine.", '',
         "## Lire les données", '',
         f"- [Tous les faits en Markdown]({SITE_URL}etat.md) : la version la plus simple à lire pour une IA, regroupée par échelle et par thème.",
         f"- [Version texte accessible]({SITE_URL}etat.html) : la même chose en HTML, avec données structurées schema.org (Dataset).",
         f"- [Données brutes JSON]({SITE_URL}data.json) : champs id, s (fr, eu, mo, po), th (thème), k (type), pol (go = ça avance, no = reste à faire, info = constat), p (lieu), b (chiffre), t (texte), c (contexte), src (source), w (date de la donnée), u (lien vers un épisode), generated (heure de fabrication), errors (sources momentanément indisponibles), diag (raison technique de chaque panne).",
         '', "## Règles éditoriales", ''] + [f'- {r}' for r in REGLES] + ['',
         "## Soluble(s)", '', "- [Le podcast Soluble(s)](https://csoluble.media/) : des solutions concrètes, épisode par épisode.",
         "- [Liste des épisodes (CSV)](https://csoluble.media/data/episodes.csv)", '',
         "## Corrections", '', "Une erreur dans un fait ? Le signaler à podcast [at] csoluble.media, objet « En direct · Erreur », avec la source : il est vérifié et corrigé.", '',
         "## Optionnel", '', f"- [Sources et licences]({SITE_URL}etat.html#sources)", f"- [Mentions légales et données personnelles]({SITE_URL}mentions.html)", f"- [Méthode]({SITE_URL}etat.html#methode)", '']
    i = L.index('## Optionnel')  # la section « Optionnel » reste la dernière (convention llms.txt)
    L[i:i] = ['## Par thème', ''] + [f"- [{LIB_THEMES[tk][0]}]({SITE_URL}{tk}/) : {LIB_THEMES[tk][1]}" for tk, _ in pages_th] + [
        f"- [Les épisodes du podcast Soluble(s)]({SITE_URL}podcast/) : titres, dates, durées, liens d'écoute", '']
    publier_pages(out, pages_th, maj, h)
    jour = out['generated'][:10]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + ''.join(f'<url><loc>{SITE_URL}{u}</loc><lastmod>{jour}</lastmod><changefreq>hourly</changefreq></url>\n'
                         for u in ['', 'etat.html'] + [f'{tk}/' for tk, _ in pages_th] + ['podcast/', 'mentions.html'])
               + '</urlset>\n')
    robots = f"# Moteurs de recherche et IA bienvenus : ces données sont publiques et sourcées.\nUser-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n"
    for nom, txt in (('etat.html', '\n'.join(H)), ('etat.md', '\n'.join(M)), ('llms.txt', '\n'.join(L)), ('sitemap.xml', sitemap), ('robots.txt', robots)):
        tmp = os.path.join(SITE, nom + '.tmp')
        open(tmp, 'w', encoding='utf-8').write(txt)
        os.replace(tmp, os.path.join(SITE, nom))
    # la page d'accueil (carte) lie chaque page thème, en vrais liens lus par les moteurs (panneau Sources)
    liens = ' · '.join(f'<a href="{tk}/">{h(LIB_THEMES[tk][0])}</a>' for tk, _ in pages_th) + ' · <a href="podcast/">Les épisodes</a>'
    try:
        idx = os.path.join(SITE, 'index.html'); s_ = open(idx, encoding='utf-8').read()
        i, j = s_.find('<!--themes-->'), s_.find('<!--/themes-->')
        if 0 <= i < j:
            open(idx + '.tmp', 'w', encoding='utf-8').write(s_[:i + 13] + liens + s_[j:]); os.replace(idx + '.tmp', idx)
    except OSError:
        pass
    # page 404 à la charte (servie sur n'importe quelle adresse : chemins absolus)
    p404 = ('<!DOCTYPE html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'self\'; font-src \'self\'; img-src \'self\'; base-uri \'none\'; form-action \'none\'">\n'
            '<meta name="referrer" content="no-referrer">\n<meta name="robots" content="noindex">\n<title>Page introuvable · En direct de la transition · Soluble(s)</title>\n'
            '<link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png">\n<link rel="stylesheet" href="/etat.css">\n</head>\n<body><div class="wrap">\n'
            '<h1>Cette page <em>n\'existe pas</em></h1>\n<p class="lead">L\'adresse a peut-être changé. Tout le reste est là.</p>\n'
            '<ul><li><a href="/">La carte en direct</a></li><li><a href="/etat.html">Tous les faits, en texte</a></li><li><a href="/jour/">Le récap du soir</a></li>'
            '<li><a href="/podcast/">Les épisodes de Soluble(s)</a></li></ul>\n<p class="meta">Par thème : '
            + ' · '.join(f'<a href="/{tk}/">{h(LIB_THEMES[tk][0])}</a>' for tk, _ in pages_th) + '</p>\n'
            '<footer><p><a href="https://csoluble.media/">Soluble(s), le podcast des solutions</a> · <a href="/mentions.html">Mentions légales</a></p></footer>\n'
            '</div></body></html>\n')
    open(os.path.join(SITE, '404.html.tmp'), 'w', encoding='utf-8').write(p404); os.replace(os.path.join(SITE, '404.html.tmp'), os.path.join(SITE, '404.html'))

# ================================================================ v21 (10 déc. 2026) : nouvelles sources
# ---------------------------------------------------------------- MOBILITÉ : covoiturage du quotidien (Registre de preuve de covoiturage, via le SDES)
COVOIT_FR, COVOIT_DEP = DG + 'f5ac404a-935f-43fd-a363-7fa5f01a355e', DG + '444cdcad-6874-4d16-8902-3c5eb8e523ac'
def covoiturage(L):
    def fetch():
        nat, dep = {}, {}
        for r in table(get(COVOIT_FR)):
            if r.get('geocode_country') == 'FR_METRO' and str(r.get('annee', '')).isdigit(): nat[r['annee']] = num(r.get('valeur'))
        for r in table(get(COVOIT_DEP)):
            d = str(r.get('geocode_departement') or '').zfill(2)
            if str(r.get('annee', '')).isdigit(): dep[f"{d}|{r['annee']}"] = num(r.get('valeur'))
        return {'nat': nat, 'dep': dep}
    c = cached('covoiturage.json', 24 * 30, fetch)
    SRC = 'Registre de preuve de covoiturage (tableau de bord des mobilités durables)'
    CTX = "Trajets réservés sur une plateforme de covoiturage du quotidien. Le covoiturage entre voisins ou collègues, sans application, n'est pas compté."
    ys = sorted(c['nat'])
    if not ys: raise ValueError('covoiturage : aucune année nationale')
    y, v = ys[-1], c['nat'][ys[-1]]
    if v < 1e6: raise Incoherent(f'covoiturage : {v} trajets en {y}, invraisemblable')
    p = c['nat'].get(str(int(y) - 1))
    add('fr', 'covoit', 'France hexagonale', fr(v / 1e6, 1) + ' millions', f"de trajets en covoiturage du quotidien en {y}.",
        (f"{signe(pct(v, p))} par rapport à {int(y) - 1} ({fr(p / 1e6, 1)} millions). " if p else '') + CTX,
        SRC, f'bilan {y}', th='mobilite', pol='go' if not p or v >= p else 'no')
    rows = [(n, k.split('|')[0]) for k, n in c['dep'].items() if k.endswith('|' + y) and k.split('|')[0] in L['dep']]
    for n, d in sorted(rows, reverse=True)[:5]:
        D, prev = L['dep'][d], c['dep'].get(f"{d}|{int(y) - 1}")
        add('fr', 'covoit', D['n'], fr(n), f"trajets en covoiturage du quotidien au départ du département en {y}.",
            (f"{signe(pct(n, prev))} en un an. " if prev else '') + "Les aides locales au covoiturage pèsent beaucoup sur ces chiffres.",
            SRC, f'bilan {y}', D['xy'], th='mobilite', pol='go' if not prev or n >= prev else 'no')
    hausses = sorted(((pct(n, c['dep'][f"{d}|{int(y) - 1}"]), d, n) for n, d in rows
                      if c['dep'].get(f"{d}|{int(y) - 1}", 0) >= 5000), reverse=True)
    for g, d, n in hausses[:3]:
        if g <= 0: break
        D = L['dep'][d]
        add('fr', 'covoit', D['n'], signe(g), f"de trajets en covoiturage du quotidien en {y} par rapport à {int(y) - 1}.",
            f"{fr(n)} trajets au départ du département. " + CTX, SRC, f'bilan {y}', D['xy'], th='mobilite', pol='go')

# ---------------------------------------------------------------- EAU : vigilance crues en direct (Vigicrues)
VIGICRUES = 'https://www.vigicrues.gouv.fr/services/1/InfoVigiCru.geojson/'
CRUE_NIV = {2: ('Jaune', "risque de crue ou de montée rapide des eaux, sans dommages importants attendus : vigilance pour les activités exposées."),
            3: ('Orange', "risque de crue génératrice de débordements importants, avec des effets possibles sur les personnes et les biens."),
            4: ('Rouge', "risque de crue majeure : menace directe et généralisée pour la sécurité des personnes et des biens.")}
def crues(L):
    d = json.loads(get(VIGICRUES, timeout=120))
    feats = d.get('features') or []
    if len(feats) < 100: raise Incoherent(f'vigicrues : {len(feats)} tronçons seulement')
    quand = d.get('DtHrInfoVigiCru') or ''
    try: w = f"{jour(quand)}, {hh(quand)}"
    except ValueError: raise ValueError(f'vigicrues : date illisible {quand!r}')
    SRC = 'Vigicrues, vigilance crues (Service central Vigicrues, ministère de la Transition écologique)'
    niv = [(int(num((f.get('properties') or {}).get('NivInfViCr'))), f) for f in feats]
    alerte = sorted(((n, f) for n, f in niv if n in CRUE_NIV), key=lambda x: -x[0])
    if not alerte:
        add('fr', 'crue', 'France entière', 'Vert', f"sur les {fr(len(feats))} tronçons de rivière surveillés par l'État : aucune vigilance crue.",
            "La carte de vigilance crues est mise à jour au moins deux fois par jour, et plus souvent en cas de crue.", SRC, w, th='eau', pol='info')
        return
    cpt = collections.Counter(n for n, _ in alerte)
    detail = ', '.join(f"{cpt[k]} en {CRUE_NIV[k][0].lower()}" for k in (4, 3, 2) if cpt[k])
    add('fr', 'crue', 'France entière', fr(len(alerte)), f"tronçons de rivière en vigilance crue sur {fr(len(feats))} surveillés par l'État.",
        f"Dont {detail}. Consignes et prévisions sur vigicrues.gouv.fr.", SRC, w, th='eau', pol='no' if cpt[3] or cpt[4] else 'info')
    for n, f in alerte[:20]:
        pr, g = f.get('properties') or {}, f.get('geometry') or {}
        pts = [p for line in (g.get('coordinates') or []) for p in line] if g.get('type') == 'MultiLineString' else (g.get('coordinates') or [])
        if not pts: continue
        lon, lat = pts[len(pts) // 2][:2]
        xy = proj_fr(L, lon, lat)
        if not in_fr(xy): continue
        couleur, sens = CRUE_NIV[n]
        add('fr', 'crue', str(pr.get('lbentcru') or 'Cours d\'eau')[:60], couleur, f"Vigilance crue {couleur.lower()} : {sens}",
            "Suivez les consignes des autorités et les prévisions sur vigicrues.gouv.fr.", SRC, w, xy, th='eau', pol='no' if n >= 3 else 'info')

# ---------------------------------------------------------------- AIR : indice ATMO du jour par commune (Atmo France et observatoires régionaux)
ATMO_POLLEN = 'https://data.atmo-france.org/geoserver/ind_pol/ows?'
POLLENS = {'code_aul': "l'aulne", 'code_boul': 'le bouleau', 'code_oliv': "l'olivier", 'code_gram': 'les graminées',
           'code_arm': "l'armoise", 'code_ambr': "l'ambroisie"}
def pollen(L):
    """Indice pollen communal d'Atmo France : rien à montrer hors saison, la source reste alors silencieuse."""
    today = to_paris(dt.datetime.now(dt.timezone.utc).isoformat()).date()
    q = {'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'TypeNames': 'ind_pol:ind_pol', 'outputformat': 'csv',
         'propertyName': 'code_zone,code_qual,' + ','.join(POLLENS),
         'CQL_FILTER': f"date_ech='{today.isoformat()}' AND type_zone='commune'"}
    rows = list(table(get(ATMO_POLLEN + urllib.parse.urlencode(q), timeout=120)))
    if len(rows) < 1000: raise ValueError(f'indice pollen : {len(rows)} communes seulement')
    SRC = 'Atmo France et observatoires régionaux (AASQA), indice pollen'
    w = dfr(today.isoformat())
    haut, taxons, par_dep, n_dep = 0, collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
    for r in rows:
        d = dep_of(r.get('code_zone'))
        q_ = int(num(r.get('code_qual')))
        n_dep[d] += 1
        if q_ >= 4:
            haut += 1
            pire = max(POLLENS, key=lambda k: num(r.get(k)))
            taxons[pire] += 1; par_dep[d][pire] += 1
    if not haut: return  # hors saison ou journée calme : pas de fiche
    tx = POLLENS[taxons.most_common(1)[0][0]]
    add('fr', 'pollen', 'France entière', fr(haut), "communes en risque pollinique élevé ou plus aujourd'hui.",
        f"Sur {fr(len(rows))} communes suivies. Pollen le plus en cause : {tx}.", SRC, w, th='air', pol='no')
    deps = sorted(((sum(c.values()) / n_dep[d] * 100, d, c) for d, c in par_dep.items() if d in L['dep'] and n_dep[d] >= 20), reverse=True)
    for v, d, c in deps[:8]:
        if v < 30: break
        D = L['dep'][d]
        add('fr', 'pollen', D['n'], fr(v) + ' %', "des communes du département en risque pollinique élevé ou plus aujourd'hui.",
            f"Pollen le plus en cause : {POLLENS[c.most_common(1)[0][0]]}.", SRC, w, D['xy'], th='air', pol='no')

ATMO = 'https://data.atmo-france.org/geoserver/ind/ows?'
ATMO_QUAL = {1: 'bon', 2: 'moyen', 3: 'dégradé', 4: 'mauvais', 5: 'très mauvais', 6: 'extrêmement mauvais'}
ATMO_POLL = {'code_pm25': 'les particules fines (PM2,5)', 'code_pm10': 'les particules (PM10)', 'code_no2': "le dioxyde d'azote",
             'code_o3': "l'ozone", 'code_so2': 'le dioxyde de soufre'}
def air(L):
    today = to_paris(dt.datetime.now(dt.timezone.utc).isoformat()).date()
    rows, jour_ = [], None
    for jj in (today, today - dt.timedelta(days=1)):
        q = {'service': 'WFS', 'version': '2.0.0', 'request': 'GetFeature', 'TypeNames': 'ind_atmo_2021', 'outputformat': 'csv',
             'propertyName': 'code_zone,code_qual,code_no2,code_o3,code_pm10,code_pm25,code_so2,source',
             'CQL_FILTER': f"date_ech='{jj.isoformat()}' AND type_zone='commune'"}
        rows = list(table(get(ATMO + urllib.parse.urlencode(q), timeout=120)))
        if len(rows) > 1000: jour_ = jj; break
    if not jour_: raise ValueError(f'indice ATMO : {len(rows)} communes seulement')
    SRC = 'Atmo France et observatoires régionaux (AASQA), indice ATMO'
    w = dfr(jour_.isoformat())
    qual = collections.Counter(); sources = set(); mauvais = collections.defaultdict(list)
    for r in rows:
        q_ = int(num(r.get('code_qual')))
        if q_ not in ATMO_QUAL: continue
        qual[q_] += 1; sources.add(r.get('source') or '')
        if q_ >= 3:
            pire = max(ATMO_POLL, key=lambda k: num(r.get(k)))
            mauvais[dep_of(r.get('code_zone'))].append((q_, pire))
    tot = sum(qual.values())
    if tot < 1000: raise Incoherent(f'indice ATMO : {tot} communes lisibles')
    bon = qual[1] + qual[2]; bad = tot - bon
    add('fr', 'air', 'France', fr(bon / tot * 100, 1) + ' %', f"des communes suivies ont un air bon ou moyen {'aujourd’hui' if jour_ == today else 'hier'}, selon l'indice ATMO.",
        f"{fr(tot)} communes, {len(sources)} observatoires régionaux. Dégradé ou pire : {fr(bad)} communes. Tous les observatoires ne publient pas chaque jour dans le flux national.",
        SRC, w, th='air', pol='info' if bad / tot < 0.05 else 'no')
    for d, lst in sorted(mauvais.items(), key=lambda kv: -len(kv[1]))[:6]:
        if d not in L['dep'] or len(lst) < 3: continue
        D = L['dep'][d]
        pire = collections.Counter(p for _, p in lst).most_common(1)[0][0]
        niv = ATMO_QUAL[max(q_ for q_, _ in lst)]
        quand = "aujourd'hui" if jour_ == today else 'hier'
        add('fr', 'air', D['n'], fr(len(lst)), f"communes du département avec un air dégradé ou pire {quand}" + (f" (jusqu'à « {niv} »)." if niv != 'dégradé' else '.'),
            f"Polluant en cause le plus souvent : {ATMO_POLL[pire]}. Conseils du jour auprès de l'observatoire régional de la qualité de l'air.",
            SRC, w, D['xy'], th='air', pol='no')

# ---------------------------------------------------------------- ALIMENTATION : cantines et objectifs EGalim (ma cantine, ministère de l'Agriculture)
CANTINES_REG = DG + '01655eed-967c-4158-a87c-6d450d371511'
def cantines(L):
    def fetch():
        out = {}
        for r in table(get(CANTINES_REG)):
            y = str(r.get('date_mesure') or '')[:4]
            code = str(r.get('geocode_region') or '').zfill(2)
            if y.isdigit(): out[f'{code}|{y}'] = [num(r.get('numerateur')), num(r.get('denominateur')), r.get('libelle_region') or code]
        return out
    c = cached('cantines.json', 24 * 30, fetch)
    SRC = "ma cantine, ministère de l'Agriculture (via Ecolab)"
    ys = sorted({k.split('|')[1] for k in c})
    if not ys: raise ValueError('cantines : aucune année')
    y = ys[-1]
    n = sum(v[0] for k, v in c.items() if k.endswith('|' + y)); t = sum(v[1] for k, v in c.items() if k.endswith('|' + y))
    if t < 1000: raise Incoherent(f'cantines : {t} déclarations en {y}')
    p = None
    if len(ys) > 1:
        n0 = sum(v[0] for k, v in c.items() if k.endswith('|' + ys[-2])); t0 = sum(v[1] for k, v in c.items() if k.endswith('|' + ys[-2]))
        p = n0 / t0 * 100 if t0 else None
    v = n / t * 100
    add('fr', 'cantine', 'France', fr(v) + ' %', f"des cantines qui déclarent leurs achats atteignent les objectifs de la loi EGalim ({y}).",
        f"Objectif : 50 % de produits durables et de qualité, dont 20 % de bio. {fr(t)} cantines ont déclaré"
        + (f" ; {fr(p)} % un an plus tôt." if p is not None else '.'), SRC, f'bilan {y}', th='alimentation', pol='no' if v < 50 else 'go')
    regs = sorted(((v_[0] / v_[1] * 100, k.split('|')[0], v_[2]) for k, v_ in c.items() if k.endswith('|' + y) and v_[1] >= 100 and k.split('|')[0] in L['reg']),
                  reverse=True)
    for val, code, nom in regs[:3] + [r for r in regs[-2:] if r not in regs[:3]]:
        add('fr', 'cantine', nom, fr(val) + ' %', f"des cantines déclarantes de la région respectent les objectifs EGalim ({y}).",
            "50 % de produits durables dont 20 % de bio. Seules les cantines qui déclarent leurs achats sur ma cantine sont comptées.",
            SRC, f'bilan {y}', L['reg'][code], 'R' + code, th='alimentation', pol='no' if val < 50 else 'go')

# ---------------------------------------------------------------- ÉGALITÉ : index d'égalité professionnelle (Egapro, ministère du Travail)
EGAPRO = 'https://egapro.travail.gouv.fr/api/stats'
NAF = {'A': 'agriculture', 'B': 'industries extractives', 'C': 'industrie manufacturière', 'D': "énergie", 'E': "eau et déchets",
       'F': 'construction', 'G': 'commerce', 'H': 'transports', 'I': 'hébergement et restauration', 'J': 'information et communication',
       'K': 'finance et assurance', 'L': 'immobilier', 'M': 'activités scientifiques et techniques', 'N': 'services administratifs et de soutien',
       'O': 'administration publique', 'P': 'enseignement', 'Q': 'santé et action sociale', 'R': 'arts et spectacles', 'S': 'autres services'}
def egapro(L):
    def fetch():
        an = dt.date.today().year; ans = {}
        for y in range(an - 5, an + 1):
            r = json.loads(get(f'{EGAPRO}?year={y}'))
            if r.get('avg'): ans[str(y)] = round(num(r['avg']), 2)
        if not ans: return {}
        y = max(ans); sect = {}
        for s in NAF:
            r = json.loads(get(f'{EGAPRO}?year={y}&section_naf={s}'))
            if r.get('avg') and num(r.get('count')) >= 200: sect[s] = [round(num(r['avg']), 2), int(num(r['count']))]
        return {'ans': ans, 'sect': sect}
    c = cached('egapro.json', 24 * 30, fetch)
    SRC = "Index de l'égalité professionnelle (Egapro, ministère du Travail)"
    ys = sorted(c['ans']); y = ys[-1]; v = c['ans'][y]
    if not 50 <= v <= 100: raise Incoherent(f'egapro : moyenne {v}')
    add('fr', 'salaire', 'France', fr(v, 1) + '/100', f"note moyenne des entreprises à l'index d'égalité femmes-hommes ({y}).",
        (f"{fr(c['ans'][ys[0]], 1)} en {ys[0]}. " if len(ys) > 1 else '') + "Note publiée chaque année par les entreprises d'au moins 50 salariés. "
        "Critiquée pour sa bienveillance, elle doit évoluer avec la directive européenne sur la transparence des salaires.",
        SRC, f'déclarations {y}', th='egalite', pol='info')
    for s, (val, n) in sorted(c['sect'].items(), key=lambda kv: kv[1][0])[:2]:
        add('fr', 'salaire', 'France', fr(val, 1) + '/100', f"note moyenne du secteur « {NAF[s]} » à l'index d'égalité femmes-hommes, parmi les plus basses ({y}).",
            f"{fr(n)} entreprises du secteur. Moyenne tous secteurs : {fr(v, 1)}/100.", SRC, f'déclarations {y}', th='egalite', pol='no')

# ---------------------------------------------------------------- EUROPE ET MONDE : électricité du dernier mois connu (Ember, données mensuelles)
EMBER_MOIS = 'https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_monthly_global.csv'
def ember_mois(L):
    def fetch():
        rows = stream_csv(EMBER_MOIS, cap=900_000_000)
        cols = {k.lower().strip(): k for k in (rows.fieldnames or [])}
        def col(*noms, contient=None):
            for n in noms:
                if n in cols: return cols[n]
            if contient:
                for k, v in cols.items():
                    if all(m in k for m in contient): return v
            return None
        # Format « large » d'Ember (relevé le 10 déc. 2026) : une ligne par zone, mois et filière
        A, D, F = col('area', 'country', 'entity'), col('date'), col('electricity source', 'variable')
        PART = col('share of generation (%)', contient=('share', '%'))
        TWH = col('generation (twh)', contient=('generation', 'twh'))
        if not (A and D and F and (PART or TWH)):
            raise ValueError('Ember : colonnes inattendues ' + ', '.join(cols))
        out, twh = {}, {}
        for r in rows:
            f, d, a = r.get(F) or '', str(r.get(D) or '')[:7], r.get(A) or '?'
            if len(d) != 7: continue
            if PART and f in ('Renewables', 'Clean', 'Solar', 'Wind') and str(r.get(PART) or '').strip():
                out.setdefault(a, {}).setdefault(d, {})[f] = round(num(r.get(PART)), 1)
            elif not PART and TWH and (f in ('Renewables', 'Clean', 'Solar', 'Wind') or 'total' in f.lower()):
                twh.setdefault(a, {}).setdefault(d, {})['Total' if 'total' in f.lower() else f] = num(r.get(TWH))
        for a, m in twh.items():  # pas de colonne de part : on la calcule à partir des TWh
            for d, v in m.items():
                if v.get('Total'):
                    out.setdefault(a, {})[d] = {k: round(x / v['Total'] * 100, 1) for k, x in v.items() if k != 'Total'}
        # on ne garde que les 14 derniers mois de chaque zone : de quoi comparer à l'an passé
        return {a: dict(sorted(m.items())[-14:]) for a, m in out.items()}
    c = cached('ember-mois-v2.json', 24 * 7, fetch)
    if 'World' not in c: raise ValueError(f'Ember : pas de ligne « World » ({len(c)} zones)')
    SRC = 'Ember, données mensuelles sur l’électricité'
    def mois(d): y, m = d.split('-'); return f"{MOIS_LONG[int(m) - 1]} {y}"
    for zone, s, place in (('World', 'mo', 'Monde'), ('EU', 'eu', 'Union européenne')):
        m = c.get(zone) or {}
        if not m: continue
        d = max(m); cur = m[d]; avant = m.get(f"{int(d[:4]) - 1}{d[4:]}", {})
        if 'Renewables' not in cur: continue
        v, p = cur['Renewables'], avant.get('Renewables')
        add(s, 'enr', place, fr(v, 1) + ' %', f"de l'électricité produite en {mois(d)} venait des renouvelables.",
            (f"{fr(p, 1)} % en {mois(f'{int(d[:4]) - 1}{d[4:]}')}. " if p is not None else '')
            + (f"Solaire : {fr(cur['Solar'], 1)} %. " if 'Solar' in cur else '') + (f"Éolien : {fr(cur['Wind'], 1)} %." if 'Wind' in cur else ''),
            SRC, mois(d), th='energie', pol='go' if p is None or v >= p else 'no')
    # classement du solaire : seulement les pays publiés pour le même mois, le plus récent couvert par la plupart
    derniers = collections.Counter(max(m) for z, m in c.items() if z in L['pays'] and m)
    if not derniers: return
    dref = max(d for d, n in derniers.items() if n >= max(derniers.values()) / 2)
    pays = [(m[dref]['Solar'], zone, dref) for zone, m in c.items() if zone in L['pays'] and 'Solar' in m.get(dref, {})]
    for v, zone, d in sorted(pays, reverse=True)[:6]:
        P = L['pays'][zone]
        for s in ('eu', 'mo'):
            if P['scales'] in (s, 'both'):
                add(s, 'solaire', P['fr'], fr(v, 1) + ' %', f"de l'électricité du pays venait du soleil en {mois(d)}.",
                    f"Classement des pays publiés pour {mois(d)}. La part solaire varie beaucoup selon la saison.", SRC, mois(d), P[s], P[s + '_id'], th='energie', pol='go')
                break

# ---------------------------------------------------------------- ÉNERGIE : Écowatt, la météo de l'électricité (RTE) — clé gratuite, facultative
RTE_TOKEN = 'https://digital.iservices.rte-france.com/token/oauth/'
RTE_ECOWATT = 'https://digital.iservices.rte-france.com/open_api/ecowatt/{v}/signals'
ECOWATT = {0: ('Vert +', 'go', "Électricité très peu carbonée : bon moment pour les usages qu'on peut décaler."),
           1: ('Vert', 'go', "Pas de tension sur le réseau électrique."),
           2: ('Orange', 'no', "Réseau tendu : décaler le lave-linge, le four ou la recharge, baisser un peu le chauffage."),
           3: ('Rouge', 'no', "Réseau très tendu : des coupures sont possibles si la consommation ne baisse pas.")}
_RTE_JETON = {}
def rte_jeton(ident, secret):
    """Jeton OAuth du portail Data RTE, gardé pendant le passage (une seule demande pour toutes les API RTE)."""
    if 'tok' not in _RTE_JETON:
        import base64
        auth = base64.b64encode(f'{ident}:{secret}'.encode()).decode()
        req = urllib.request.Request(RTE_TOKEN, data=b'', method='POST', headers={'Authorization': 'Basic ' + auth, 'User-Agent': UA,
                                                                                    'Content-Type': 'application/x-www-form-urlencoded'})
        with urllib.request.urlopen(req, timeout=60) as r: _RTE_JETON['tok'] = json.loads(r.read(100_000))['access_token']
    return _RTE_JETON['tok']

def ecowatt(L):
    ident, secret = os.environ.get('RTE_ID', '').strip(), os.environ.get('RTE_SECRET', '').strip()
    if not ident or not secret: return  # clé RTE pas encore créée : la source est simplement absente
    def fetch():
        tok = rte_jeton(ident, secret)
        err = None
        for v in ('v5', 'v4'):
            try:
                req = urllib.request.Request(RTE_ECOWATT.format(v=v), headers={'Authorization': 'Bearer ' + tok, 'User-Agent': UA})
                with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read(2_000_000)).get('signals') or []
            except urllib.error.HTTPError as e: err = e
        raise err
    sig = cached('ecowatt.json', 1, fetch)  # RTE limite le nombre d'appels : une récolte par heure suffit
    SRC = 'RTE, Écowatt'
    jours = sorted(sig, key=lambda s: s.get('jour', ''))
    if not jours: raise ValueError('Écowatt : aucun jour reçu')
    j0 = jours[0]; dv = int(num(j0.get('dvalue')))
    if dv not in ECOWATT: raise Incoherent(f'Écowatt : valeur {dv}')
    nom, pol, sens = ECOWATT[dv]
    heures = sorted({int(num(h.get('pas'))) for h in (j0.get('values') or []) if int(num(h.get('hvalue'))) == 0})
    plages = []
    for hr in heures:  # heures consécutives regroupées : « de 11h à 16h et de 22h à 24h »
        if plages and hr == plages[-1][1] + 1: plages[-1][1] = hr
        else: plages.append([hr, hr])
    if len(heures) >= 18: plage = " Électricité très peu carbonée presque toute la journée."
    elif plages:
        morceaux = [f"de {a}h à {b + 1}h" for a, b in plages[:3]]
        plage = " Électricité la plus décarbonée " + (', '.join(morceaux[:-1]) + ' et ' + morceaux[-1] if len(morceaux) > 1 else morceaux[0]) + '.'
    else: plage = ''
    suite = ', '.join(f"{ECOWATT.get(int(num(j.get('dvalue'))), ('?',))[0].lower()} le {dfr(j['jour'][:10])}" for j in jours[1:4] if j.get('jour'))
    add('fr', 'ecowatt', 'France', nom, f"Signal Écowatt du jour. {sens}",
        (plage.strip() + ' ' if plage else '') + (f"Ensuite : {suite}." if suite else ''), SRC, dfr(j0.get('jour', '')[:10]), th='energie', pol=pol)

# ---------------------------------------------------------------- ÉNERGIE : prévisions de production solaire et éolienne pour demain (RTE, Generation Forecast)
RTE_PREVI = 'https://digital.iservices.rte-france.com/open_api/generation_forecast/v3/forecasts'
PREVI = {'SOLAR': ('soleil', 'solaire'), 'WIND_ONSHORE': ('vent à terre', 'eolien'), 'WIND_OFFSHORE': ('vent en mer', 'eolien')}
def previsions(L):
    ident, secret = os.environ.get('RTE_ID', '').strip(), os.environ.get('RTE_SECRET', '').strip()
    if not ident or not secret: return
    now = to_paris(dt.datetime.now(dt.timezone.utc).isoformat())
    demain = (now + dt.timedelta(days=1)).date()
    off = now.strftime('%z'); off = off[:3] + ':' + off[3:]
    def fetch():
        tok = rte_jeton(ident, secret); out = {}
        # la prévision « D-1 » de demain n'est publiée qu'en fin de journée : on prend la « D-2 » en attendant
        notes = []
        for prod in PREVI:
            for typ in ('D-1', 'D-2'):
                q = urllib.parse.urlencode({'production_type': prod, 'type': typ,
                                            'start_date': f"{now.date().isoformat()}T00:00:00{off}",
                                            'end_date': f"{(now.date() + dt.timedelta(days=2)).isoformat()}T00:00:00{off}"})
                req = urllib.request.Request(f'{RTE_PREVI}?{q}', headers={'Authorization': 'Bearer ' + tok, 'User-Agent': UA})
                try:
                    with urllib.request.urlopen(req, timeout=60) as r: d = json.loads(r.read(5_000_000))
                except urllib.error.HTTPError as e:
                    if e.code in (400, 404):  # type non disponible pour cette filière
                        notes.append(f"{prod} {typ} : HTTP {e.code}"); continue
                    raise
                vals = []
                for f in d.get('forecasts') or []:
                    for v in f.get('values') or []:
                        if v.get('start_date') and v.get('value') is not None: vals.append([v['start_date'], num(v['value'])])
                jours_ = sorted({to_paris(t).date().isoformat()[5:] for t, _ in vals})
                notes.append(f"{prod} {typ} : {len(vals)} val. {','.join(jours_)}")
                if any(to_paris(t).date() == demain for t, _ in vals):
                    out[prod] = vals; break
                out.setdefault(prod, vals)
        out['_notes'] = notes
        return out
    c = cached('previsions-rte-v3.json', 3, fetch)
    SRC = 'RTE, prévisions de production (Generation Forecast)'
    def pic(prod):
        vs = [(v, t) for t, v in c.get(prod, []) if to_paris(t).date() == demain]
        return max(vs) if vs else None
    sol = pic('SOLAR')
    if not sol and not pic('WIND_ONSHORE'):
        raise ValueError("prévisions RTE : rien pour demain (" + ' ; '.join(c.get('_notes') or []) + ')')
    jour_d = f"{'1er' if demain.day == 1 else demain.day} {MOIS_LONG[demain.month - 1]}"
    if sol and sol[0] > 0:
        v, t = sol
        if not 0 < v < 80000: raise Incoherent(f'prévision solaire {v} MW')
        add('fr', 'solaire', 'France', fr(v / 1000, 1) + ' GW', f"d'électricité solaire attendus demain vers {hh(t)}, au plus fort : le bon moment pour lancer lave-linge, lave-vaisselle ou recharge.",
            f"Prévision de RTE pour le {jour_d}. Décaler ses usages vers ces heures soulage le réseau aux heures de pointe, le matin et le soir.",
            SRC, f"prévision pour le {jour_d}", th='energie', pol='go')
    vent = [p for p in (pic('WIND_ONSHORE'), pic('WIND_OFFSHORE')) if p]
    if vent:
        v = sum(p[0] for p in vent); t = vent[0][1]
        if not 0 <= v < 80000: raise Incoherent(f'prévision éolienne {v} MW')
        h_ = hh(t); h_ = 'minuit' if h_ in ('0h', '0h00') else h_
        add('fr', 'eolien', 'France', fr(v / 1000, 1) + ' GW', f"d'électricité éolienne attendus demain au plus fort, vers {h_}.",
            f"Prévision de RTE pour le {jour_d}, éolien terrestre et en mer.", SRC, f"prévision pour le {jour_d}", th='energie', pol='go' if v >= 5000 else 'info')

# ---------------------------------------------------------------- CLIMAT : vigilance météo du jour (Météo-France) — clé gratuite, facultative
MF_VIGI = 'https://public-api.meteofrance.fr/public/DPVigilance/v1/cartevigilance/encours'
MF_PHENO = {1: 'vent violent', 2: 'pluie-inondation', 3: 'orages', 4: 'crues', 5: 'neige-verglas', 6: 'canicule',
            7: 'grand froid', 8: 'avalanches', 9: 'vagues-submersion'}
MF_COUL = {3: 'Orange', 4: 'Rouge'}
def vigilance_meteo(L):
    cle = os.environ.get('METEOFRANCE_KEY', '').strip()
    if not cle: return  # clé Météo-France pas encore créée : la source est simplement absente
    def fetch():
        req = urllib.request.Request(MF_VIGI, headers={'apikey': cle, 'User-Agent': UA, 'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read(5_000_000))
    d = cached('vigilance-meteo.json', 0.5, fetch)
    periods = ((d.get('product') or {}).get('periods')) or []
    j = next((p for p in periods if str(p.get('echeance', '')).upper() == 'J'), periods[0] if periods else None)
    if not j: raise ValueError(f"vigilance : format inattendu {list(d)[:5]}")
    doms = (j.get('timelaps') or {}).get('domain_ids') or []
    if len(doms) < 50: raise Incoherent(f'vigilance : {len(doms)} départements seulement')
    SRC = 'Météo-France, vigilance météorologique'
    debut = j.get('begin_validity_time') or ''
    w = dfr(debut[:10]) if len(debut) >= 10 else "aujourd'hui"
    par_dep = {}
    for dm in doms:
        code = str(dm.get('domain_id') or '')
        dep = code[:3] if code.startswith('97') else code[:2]  # départements côtiers : « 3310 » = Gironde, bord de mer
        if dep not in L['dep']: continue
        for ph in dm.get('phenomenon_items') or []:
            c = int(num(ph.get('phenomenon_max_color_id')))
            if c >= 2: par_dep.setdefault(dep, {})[int(num(ph.get('phenomenon_id')))] = max(c, par_dep.get(dep, {}).get(int(num(ph.get('phenomenon_id'))), 0))
    forts = {dep: ph for dep, ph in par_dep.items() if max(ph.values()) >= 3}
    jaunes = len(par_dep) - len(forts)
    if not forts:
        add('fr', 'vigilance', 'France', 'Aucun', "département en vigilance météo orange ou rouge aujourd'hui.",
            (f"{jaunes} département{'s' if jaunes > 1 else ''} en vigilance jaune. " if jaunes else 'Tout le pays est au vert. ')
            + "Carte mise à jour au moins deux fois par jour par Météo-France.", SRC, w, th='climat', pol='info')
        return
    rouges = sum(1 for ph in forts.values() if max(ph.values()) == 4)
    add('fr', 'vigilance', 'France', fr(len(forts)), f"départements en vigilance météo orange ou rouge aujourd'hui.",
        (f"Dont {rouges} en rouge. " if rouges else '') + f"{jaunes} en jaune. Consignes sur vigilance.meteofrance.fr.", SRC, w, th='climat', pol='no')
    for dep, ph in sorted(forts.items(), key=lambda kv: -max(kv[1].values()))[:15]:
        D, c = L['dep'][dep], max(ph.values())
        quoi = ', '.join(MF_PHENO.get(p, 'phénomène') for p, v in sorted(ph.items(), key=lambda x: -x[1]) if v >= 3)
        add('fr', 'vigilance', D['n'], MF_COUL[c], f"Vigilance météo {MF_COUL[c].lower()} : {quoi}.",
            "Orange : phénomène dangereux attendu, suivez les consignes des autorités. Rouge : phénomène exceptionnel, vigilance absolue.",
            SRC, w, D['xy'], th='climat', pol='no')

# ---------------------------------------------------------------- MÉTÉO-FRANCE : températures des grandes villes et risque d'avalanche
MF_API = 'https://public-api.meteofrance.fr/public/'
def mf_get(api, chemins, cap=8_000_000):
    """Appel authentifié (clé dans l'en-tête apikey). On essaie la version explicite puis le chemin sans version."""
    cle = os.environ.get('METEOFRANCE_KEY', '').strip()
    err = None
    for c in chemins:
        req = urllib.request.Request(MF_API + api + c, headers={'apikey': cle, 'User-Agent': UA, 'Accept': '*/*'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read(cap + 1)
                if len(data) > cap: raise ValueError('réponse Météo-France trop volumineuse')
                return data
        except urllib.error.HTTPError as e:
            err = ValueError(f"Météo-France {api}{c.split('?')[0]} : HTTP {e.code}")
            if e.code in (401, 403): break  # clé refusée : inutile d'essayer un autre chemin
    raise err

# Stations de référence (fiches climatologiques 1991-2020 publiées par Météo-France, Licence Ouverte 2.0)
MF_VILLES = {'75114001': 'Paris (Montsouris)', '13054001': 'Marseille (Marignane)', '69029001': 'Lyon (Bron)', '31069001': 'Toulouse (Blagnac)',
             '06088001': 'Nice', '44020001': 'Nantes (Bouguenais)', '34154001': 'Montpellier', '67124001': 'Strasbourg (Entzheim)',
             '33281001': 'Bordeaux (Mérignac)', '59343001': 'Lille (Lesquin)', '35281001': 'Rennes', '29075001': 'Brest (Guipavas)',
             '63113001': 'Clermont-Ferrand', '21473001': 'Dijon', '38384001': 'Grenoble (Saint-Geoirs)', '66136001': 'Perpignan'}
FICHE = 'https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/REF_STATION/FICHECLIM_{}.data'
def fiche_clim(txt):
    """Normales mensuelles de Tx, Tn et records mensuels de Tx, Tn d'une fiche climatologique (.data)."""
    lignes = txt.splitlines(); out = {}
    def valeurs(i):
        for l in lignes[i + 1:i + 4]:
            cel = [c.strip() for c in l.split(';')]
            if len(cel) >= 13 and cel[0] in ('', 'Date'):
                if cel[0] == 'Date': return None
                try: return [float(c) for c in cel[1:13]]
                except ValueError: return None
        return None
    for i, l in enumerate(lignes):
        t = l.strip().lower()
        if t.startswith('température maximale (moyenne'): out['tx'] = valeurs(i)
        elif t.startswith('température minimale (moyenne'): out['tn'] = valeurs(i)
        elif t.startswith('la température la plus élevée'): out['rx'] = valeurs(i + 1)
        elif t.startswith('la température la plus basse'): out['rn'] = valeurs(i + 1)
    if not out.get('tx') or not out.get('tn'): raise Incoherent('fiche climatologique sans normales de température')
    return out
def normale_du_jour(mens, d):
    """Interpolation linéaire entre les milieux de mois (une normale de mois s'applique au 15)."""
    m = d.month - 1
    if d.day >= 15: a, b, k = m, (m + 1) % 12, (d.day - 15) / 30
    else: a, b, k = (m - 1) % 12, m, (d.day + 15) / 30
    return mens[a] + (mens[b] - mens[a]) * k
def deg(v):
    return ('−' if v < 0 else '') + fr(abs(v), 1) + ' °C'
def temperatures_villes(L):
    if not os.environ.get('METEOFRANCE_KEY', '').strip(): return
    def lire_fiches():
        out = {}
        for st in MF_VILLES:
            try:
                b = get(FICHE.format(st))
                try: txt = b.decode('utf-8')
                except UnicodeDecodeError: txt = b.decode('latin-1')
                out[st] = fiche_clim(txt)
            except Exception as e:
                print('fiche climatologique illisible :', st, e, file=sys.stderr)
        if len(out) < len(MF_VILLES) // 2: raise Incoherent(f'fiches climatologiques : {len(out)} lues sur {len(MF_VILLES)}')
        return out
    fiches = cached('fiches-clim.json', 24 * 30, lire_fiches)
    def fetch():
        out, pannes = {}, []
        for st in MF_VILLES:
            dep = st[:2] if not st.startswith('97') else st[:3]
            try:
                rows = json.loads(mf_get('DPPaquetObs', [f'/v2/paquet/horaire?id-departement={int(dep)}&format=json',
                                                         f'/paquet/horaire?id-departement={int(dep)}&format=json']))
            except Exception as e:
                pannes.append(str(e)); continue
            if isinstance(rows, dict): rows = rows.get('features') or rows.get('data') or []
            mes = []
            for r in rows:
                r = r.get('properties', r) if isinstance(r, dict) else {}
                if str(r.get('geo_id_insee')) != st: continue
                vals = [r.get(k) for k in ('t', 'tx', 'tn')]
                if all(isinstance(v, (int, float)) for v in vals[:1]):
                    mes.append((r.get('validity_time', ''), *[v - 273.15 if isinstance(v, (int, float)) else None for v in vals]))
            if len(mes) >= 18: out[st] = mes
        if not out: raise ValueError('observations Météo-France : aucune station lue' + (f' ({pannes[0]})' if pannes else ''))
        return out
    obs = cached('obs-villes.json', 1, fetch)
    SRC = 'Météo-France, observations et fiches climatologiques'
    cards = []
    for st, mes in obs.items():
        f = fiches.get(st)
        if not f: continue
        mes.sort(); fin = mes[-1][0]
        d = to_paris(fin).date() if fin else dt.date.today()
        tmax = max(max(t, tx if tx is not None else t) for _, t, tx, tn in mes)
        tmin = min(min(t, tn if tn is not None else t) for _, t, tx, tn in mes)
        nx, nn = normale_du_jour(f['tx'], d), normale_du_jour(f['tn'], d)
        if not (-40 < tmin <= tmax < 50): continue  # capteur en panne
        ex, en = tmax - nx, tmin - nn
        rx, rn = (f.get('rx') or [None] * 12)[d.month - 1], (f.get('rn') or [None] * 12)[d.month - 1]
        haut = rx is not None and tmax > rx
        quoi, ecart, val, norm, rec = (('maximale', ex, tmax, nx, rx) if haut or abs(ex) >= abs(en) else ('minimale', en, tmin, nn, rn))
        cards.append((abs(ecart), st, quoi, ecart, val, norm, rec, fin))
    for _, st, quoi, ecart, val, norm, rec, fin in sorted(cards, reverse=True)[:6]:
        if abs(ecart) < 3: break  # écart ordinaire : pas de fiche
        mois = MOIS_LONG[to_paris(fin).month - 1]
        record = ''
        if rec is not None and ((quoi == 'maximale' and val > rec) or (quoi == 'minimale' and val < rec)):
            record = f" Au-delà du record de {mois} de la station ({deg(rec)}), selon ces mesures brutes."
        t = to_paris(fin)
        add('fr', 'temperature', MF_VILLES[st], ('+' if ecart > 0 else '−') + fr(abs(ecart), 1) + ' °C',
            f"{'au-dessus' if ecart > 0 else 'en dessous'} de la normale pour la température {quoi} des dernières 24 heures.",
            f"{quoi.capitalize()} relevée : {deg(val)} ; normale de saison (1991-2020) : {deg(norm)}. Mesure brute, pas encore validée.{record}",
            SRC, f"{t.day} {MOIS[t.month-1]}, {t.hour}h", L['com'].get(st[:5]), th='climat', pol='no' if ecart > 0 else 'info')

MF_RISQUE = {1: 'faible', 2: 'limité', 3: 'marqué', 4: 'fort', 5: 'très fort'}
def avalanches(L):
    if not os.environ.get('METEOFRANCE_KEY', '').strip(): return
    def fetch():
        g = json.loads(mf_get('DPBRA', ['/v1/liste-massifs', '/liste-massifs']))
        massifs = {}
        for f in g.get('features') or []:
            p = f.get('properties') or {}
            if isinstance(p.get('code'), int): massifs[p['code']] = [p.get('title') or '', p.get('mountain') or '', p.get('lon_center'), p.get('lat_center')]
        if len(massifs) < 20: raise Incoherent(f'avalanches : {len(massifs)} massifs seulement')
        out, pannes = {}, 0
        for code in massifs:
            try:
                x = mf_get('DPBRA', [f'/v1/massif/BRA?id-massif={code}&format=xml', f'/massif/BRA?id-massif={code}&format=xml'], cap=2_000_000)
            except Exception:
                pannes += 1; continue
            m = re.search(rb'<RISQUE [^>]*RISQUEMAXI="(\d)"', x)
            v = re.search(rb'DATEVALIDITE="([0-9T:-]{19})"', x)
            if m and v: out[code] = [int(m.group(1)), v.group(1).decode()]
        return {'massifs': massifs, 'bra': out, 'pannes': pannes}
    c = cached('avalanches.json', 2, fetch)
    massifs, bra = c['massifs'], c['bra']
    if not bra: return  # hors saison (bulletins de début novembre à début juin) : rien à dire
    today = dt.date.today()
    frais = {k: v for k, v in bra.items() if dt.date.fromisoformat(v[1][:10]) >= today}
    if len(frais) < 10: return  # bulletins périmés : intersaison
    SRC = "Météo-France, bulletins d'estimation du risque d'avalanche"
    eleves = {k: v for k, v in frais.items() if v[0] >= 3}
    jour = dt.date.fromisoformat(max(v[1] for v in frais.values())[:10])
    w = f"pour le {jour.day} {MOIS[jour.month-1]}"
    if eleves:
        forts = sum(1 for v in eleves.values() if v[0] >= 4)
        add('fr', 'avalanche', 'Alpes, Pyrénées, Corse', fr(len(eleves)), f"massifs sur {len(frais)} en risque d'avalanche marqué ou plus (3 sur 5 ou plus).",
            (f"Dont {forts} en risque fort ou très fort. " if forts else '') + "Dès 3 sur 5, « marqué », un seul skieur peut déclencher une avalanche sur de nombreuses pentes.",
            SRC, w, th='climat', pol='no')
    else:
        add('fr', 'avalanche', 'Alpes, Pyrénées, Corse', fr(len(frais)), "massifs suivis : aucun en risque d'avalanche marqué ou plus.",
            "Le risque reste faible à limité. Il se lit massif par massif sur meteofrance.com/meteo-montagne.", SRC, w, th='climat', pol='info')
    for code, (r, _) in sorted(eleves.items(), key=lambda kv: -kv[1][0])[:8]:
        if r < 4: break
        nom, mont, lon, lat = massifs.get(code) or massifs.get(str(code)) or ['', '', None, None]
        xy = proj_fr(L, lon, lat) if isinstance(lon, (int, float)) and isinstance(lat, (int, float)) else None
        add('fr', 'avalanche', f"{nom} ({mont})" if mont else nom, f"{r}/5", f"de risque d'avalanche, niveau « {MF_RISQUE[r]} ».",
            "Échelle européenne de 1 à 5. Avant toute sortie hors-piste, lire le bulletin complet du massif.", SRC, w, xy, th='climat', pol='no')

# ================================================================ v22 (10 déc. 2026) : le récap du soir
# Chaque passage met à jour /jour/ (récap du jour), /jour/AAAA-MM-JJ/ (archives), /jour/rss.xml et /jour/recap.json.
# recap.json porte les posts prêts à coller (X, Bluesky, Threads) : un script Google les envoie par mail à 17h50.
# Les textes sont des phrases modèles remplies avec les faits déjà contrôlés de la carte : rien n'est inventé.
JOURS_MAX = 3650  # dix ans : les récaps passés restent en ligne (quelques Ko par jour)
JOUR_EXCLUS_TH = {'violences'}                      # jamais dans le récap ni dans les posts
JOUR_EXCLUS_K = {'crue', 'vigilance', 'micro', 'parite'}  # alertes : la carte et les autorités, pas un post ; épisodes : bloc à part
TAG = {'go': 'Ça avance', 'no': 'Reste à faire', 'info': 'Constat'}
EMOJI = {'go': '🟢', 'no': '🔴', 'info': '⚪'}
NATION = {'France', 'France entière', 'France hexagonale'}
PREP = {'de', 'des', 'du', 'd', 'à', 'au', 'aux', 'en', 'sur', 'pour', 'par', 'dans', 'contre', 'entre', 'chez', 'avec', 'sans', 'au-dessus'}

def phrase(e, court=False):
    """Une phrase autonome à partir d'une fiche : « Bretagne : 32 % de l'électricité… »."""
    t = e['t'].strip()
    mot = t.split(' ')[0].split("'")[0].split('’')[0].lower()
    if t[:1].islower():
        liant = mot in PREP or not (e['b'].endswith(('%', '/100')) or e['b'][:1] in '+−-')
        s = f"{e['b']} {t}" if liant else f"{e['b']} : {t}"
    elif e['b'] and e['b'] not in t and not e['b'][:1].isalpha():
        s = f"{e['b']} : {t[0].lower() + t[1:] if t[1:2].islower() else t}"  # le chiffre ne doit jamais disparaître
    else:
        s = t
    s = s.replace('  ', ' ')
    if e['p'] not in NATION and e['p'] not in s:
        s = f"{e['p']} : {s[0].lower() + s[1:] if s[1:2].islower() else s}"
    return s if not court or len(s) <= 140 else ''

def choisir_jour(ev, today, hier=()):
    """5 faits : un chiffre du jour (vert), puis autant de rouge que de vert, et un constat. Frais d'abord, thèmes variés."""
    j1, j2 = jour(today.isoformat() + 'T12:00:00+00:00'), dfr(today.isoformat())
    frais = lambda e: e['w'].startswith(j1) or j2 in e['w']
    ok = [e for e in ev if e['s'] in ('fr', 'eu', 'mo') and e['th'] not in JOUR_EXCLUS_TH and e['k'] not in JOUR_EXCLUS_K
          and e['pol'] in TAG and phrase(e, court=True)]
    rnd = random.Random(today.toordinal())
    rnd.shuffle(ok)
    # priorité : frais, puis national (France, Union européenne, Monde), puis le reste ; le mélange du jour départage
    # les types de faits déjà montrés la veille passent après les autres : les sujets tournent d'un soir à l'autre
    rang = lambda e: (1 if e['k'] in hier else 0, 0 if frais(e) else 1,
                      0 if (e['p'] in NATION or e['s'] != 'fr' and e['p'] in ('Monde', 'Union européenne')) else 1)
    ok.sort(key=rang)
    pris, themes = [], set()
    def prendre(pol, n, echelles=('fr', 'eu', 'mo')):
        for e in ok:
            if len([x for x in pris if x['pol'] == pol and x['s'] in echelles]) >= n: return
            if e['pol'] == pol and e['s'] in echelles and e not in pris and e['th'] not in themes:
                pris.append(e); themes.add(e['th'])
    prendre('go', 1, ('fr',))   # le chiffre du jour : une avancée en France
    prendre('no', 1, ('fr',))
    prendre('go', 2)
    prendre('no', 2)
    prendre('info', 1)
    return pris

def posts_jour(faits, url, date_long):
    go = [e for e in faits if e['pol'] == 'go']; no = [e for e in faits if e['pol'] == 'no']
    def ligne(e): return f"{EMOJI[e['pol']]} {phrase(e)}"
    def tenir(lignes, tete, pied, maxi, lien_compte):
        # on retire les dernières lignes (les deux premières, un vert et un rouge, restent), puis on raccourcit si besoin
        def taille(txt): return len(txt) - len(url) + lien_compte + (sum(1 for ch in txt if ord(ch) >= 0x1F000) if maxi == 280 else 0)
        lignes = list(lignes)
        while True:
            txt = tete + '\n\n' + '\n'.join(lignes) + '\n\n' + pied
            if taille(txt) <= maxi or len(lignes) <= 2: break
            lignes.pop()
        while taille(txt) > maxi and lignes:
            k = max(range(len(lignes)), key=lambda i: len(lignes[i]))
            if len(lignes[k]) < 40: break
            lignes[k] = lignes[k][:len(lignes[k]) - (taille(txt) - maxi) - 1].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'
            txt = tete + '\n\n' + '\n'.join(lignes) + '\n\n' + pied
        return txt
    base = [ligne(e) for e in (go[:1] + no[:1] + go[1:2] + no[1:2])]
    tete = f"La transition, ce {date_long} :"
    pied = f"Chiffres publics, sources en lien, autant de rouge que de vert 👇\n{url}"
    return {
        'x': tenir(base[:2], tete, f"Sources et carte en direct 👇\n{url}", 280, 23),  # X compte tout lien pour 23 signes
        'bluesky': tenir(base, tete, f"Sources et carte en direct 👇\n{url}", 300, len(url)),
        'threads': tenir([ligne(e) for e in faits], tete, pied + '\n\n#transitionécologique', 500, len(url)),
    }

JOUR_CSS = """@font-face{font-family:"Archivo Black";src:url(../fonts/archivo-black.woff2) format("woff2");font-display:swap}
@font-face{font-family:Archivo;src:url(../fonts/archivo-400.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:Archivo;src:url(../fonts/archivo-600.woff2) format("woff2");font-weight:600;font-display:swap}
:root{color-scheme:dark;--ink:#fff;--mute:#a8a8a8;--line:#262626;--go:#C1FF72;--no:#ED1D50}
*{box-sizing:border-box}
body{margin:0;background:#000;color:var(--ink);font:17px/1.55 Archivo,system-ui,sans-serif;-webkit-text-size-adjust:100%}
a{color:inherit}
a:focus-visible{outline:2px solid var(--go);outline-offset:3px}
.wrap{max-width:720px;margin:0 auto;padding:22px 18px 56px}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-bottom:18px;border-bottom:1px solid var(--line)}
.top img{height:22px;width:auto;display:block}
.live{font-weight:600;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute);text-decoration:none;display:flex;align-items:center;gap:8px}
.live::before{content:"";width:8px;height:8px;border-radius:50%;background:#fff;animation:p 2s infinite}
@keyframes p{50%{opacity:.25}}
@media (prefers-reduced-motion:reduce){.live::before{animation:none}}
.kick{margin:34px 0 6px;font-weight:600;font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--mute)}
h1{font-family:"Archivo Black",sans-serif;text-transform:uppercase;font-size:clamp(34px,9vw,58px);line-height:1;margin:0 0 14px;letter-spacing:-.005em}
h1 em{font-style:normal;color:var(--go)}
.lead{font-size:18px;color:#d8d8d8;max-width:34em;margin:0 0 30px}
.une{border-top:4px solid var(--go);padding:22px 0 26px;margin-bottom:8px}
.une .big{font-size:clamp(64px,19vw,128px)}
.tag{font-weight:600;font-size:12px;letter-spacing:.12em;text-transform:uppercase;margin:0 0 6px}
.go .tag{color:var(--go)}.no .tag{color:var(--no)}.info .tag{color:#fff}
.big{font-family:"Archivo Black",sans-serif;line-height:.95;font-size:clamp(44px,12vw,72px);margin:0 0 8px;word-break:break-word}
.go .big{color:var(--go)}.no .big{color:var(--no)}
.txt{font-size:19px;line-height:1.4;margin:0 0 8px;font-weight:600}
.ou{color:var(--mute);margin:0 0 8px}
.src{font-size:13px;color:var(--mute);margin:0}
.src a{color:var(--mute)}
.voir{display:inline-block;margin-top:10px;font-weight:600;font-size:14px;text-decoration:none;border-bottom:1px solid currentColor}
.faits{list-style:none;margin:0;padding:0;display:grid;gap:0}
.faits li{border-top:1px solid var(--line);padding:22px 0 24px;position:relative}
.faits li::before{content:"";position:absolute;left:0;top:-1px;width:56px;height:3px;background:#fff}
.faits li.go::before{background:var(--go)}.faits li.no::before{background:var(--no)}
.carte{margin:40px 0 8px;padding:24px 22px;background:#0d0d0d;border:1px solid var(--line);border-radius:4px}
.carte h2,.pod h2{font-family:"Archivo Black",sans-serif;text-transform:uppercase;font-size:22px;line-height:1.1;margin:0 0 10px}
.carte p{margin:0 0 16px;color:#d8d8d8}
.btn{display:inline-block;background:var(--go);color:#000;font-weight:600;text-decoration:none;padding:12px 18px;border-radius:999px}
.btn:hover{filter:brightness(1.08)}
.pod{margin:44px 0 0}
.pod p.sous{color:var(--mute);margin:0 0 18px}
.eps{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
@media (max-width:560px){.eps{grid-template-columns:1fr}.eps li a{display:grid;grid-template-columns:88px 1fr;gap:12px;align-items:start}}
.eps a{text-decoration:none;display:block}
.eps img{width:100%;height:auto;aspect-ratio:1;object-fit:cover;display:block;border-radius:3px;background:#151515}
.eps .n{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--mute);margin:8px 0 2px}
.eps .t{font-weight:600;font-size:15px;line-height:1.3;margin:0}
.eps a:hover .t{text-decoration:underline}
.tous{margin:16px 0 0;font-size:15px}
.tous a{color:var(--go)}
.partage{margin:40px 0 0;padding-top:22px;border-top:1px solid var(--line)}
.partage h2{font-family:"Archivo Black",sans-serif;text-transform:uppercase;font-size:22px;line-height:1.1;margin:0 0 14px}
.partage p{margin:0 0 12px}
.partage .sur{display:flex;flex-wrap:wrap;align-items:center;gap:8px;color:var(--mute);font-size:15px}
.btn-o{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border:1px solid #444;border-radius:999px;text-decoration:none;font-weight:600;font-size:15px}
.btn-o:hover{border-color:#fff}
.btn-o.mail{border-color:var(--go);color:var(--go)}
.arch{margin:44px 0 0;padding-top:16px;border-top:1px solid var(--line);font-size:15px;color:var(--mute)}
.arch a{color:var(--ink)}
footer{margin-top:28px;padding-top:14px;border-top:1px solid var(--line);color:var(--mute);font-size:14px}
footer a{color:var(--mute)}
"""

JOUR_PAGE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self' https://csoluble.media; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{titre}</title>
<meta name="description" content="{desc}">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<link rel="canonical" href="{canon}">
<link rel="alternate" type="application/rss+xml" title="Le récap du soir · Soluble(s)" href="{url}jour/rss.xml">
<link rel="icon" href="{b}favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{b}apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Soluble(s)">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="{titre}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{ogimg}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="article:published_time" content="{gen}">
<meta name="twitter:card" content="summary_large_image">
<meta name="author" content="Simon Icard, Soluble(s)">
<link rel="stylesheet" href="{b}jour/jour.css">
<script type="application/ld+json">{ld}</script>
</head>
<body><div class="wrap">
<header class="top"><a href="https://csoluble.media/"><img src="{b}logo-solubles.png" alt="Soluble(s)" width="146" height="22"></a>
<a class="live" href="{b}">En direct de la transition</a></header>
<main>
"""

PLATEFORMES = [('Spotify', 'https://open.spotify.com/show/11CYdR9d0vEWmaD5DHZsaH'), ('Apple Podcasts', 'https://podcasts.apple.com/fr/podcast/soluble-s/id1640003869'),
               ('Deezer', 'https://deezer.com/show/4512867'), ('YouTube', 'https://www.youtube.com/@podcastsoluble.s'),
               ('Toutes les plateformes', 'https://csoluble.media/link')]
MERCI = ("Merci d'avoir pris le temps de lire ce récap. Chaque soir, il rassemble des chiffres publics et sourcés "
         "pour voir ce qui avance et ce qui reste à faire. S'il vous a été utile, faites-le circuler : "
         "c'est la meilleure façon de soutenir un média indépendant.\n\nSimon Icard, Soluble(s)")

IMG_FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
def fige(t, w):
    """Une image partagée reste en ligne : « en ce moment » ou « aujourd'hui » y deviennent la date et l'heure du relevé."""
    if not w or not re.search(r"en ce moment|aujourd'hui", t): return t
    jour, _, heure = w.partition(', ')
    quand = f"le {jour} à {heure}" if heure else f"le {jour}"
    t = re.sub(r"(,?) en ce moment", lambda m: m.group(1) + " " + quand, t)
    return re.sub(r"aujourd'hui", f"le {jour}", t)
def image_partage(e, surtitre, chemin):
    """Image 1200×630 du chiffre du jour (cartes de lien X, Bluesky, Threads), à la charte. Sans Pillow : rien, et l'image fixe og.png reste."""
    vend = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.vendor')  # Pillow installé là par le workflow (version figée par empreinte)
    if os.path.isdir(vend) and vend not in sys.path: sys.path.append(vend)
    try: from PIL import Image, ImageDraw, ImageFont
    except ImportError: return False
    W, H, M = 1200, 630, 64
    VERT, ROUGE, BLANC, GRIS = (193, 255, 114), (237, 29, 80), (255, 255, 255), (150, 150, 150)
    pol_c = VERT if e.get('pol') == 'go' else ROUGE if e.get('pol') == 'no' else BLANC
    pol_t = {'go': 'ÇA AVANCE', 'no': 'RESTE À FAIRE'}.get(e.get('pol'), 'CONSTAT')
    f = lambda n, t: ImageFont.truetype(os.path.join(IMG_FONTS, n + '.ttf'), t)
    def propre(t, police=None):  # caractères absents des polices web (espaces fines, indices) : remplacés par des voisins lisibles
        return (t or '').replace('\u202f', ' ').replace('\u00a0', ' ').replace('\u2082', '2').replace('\u2084', '4').replace('\u2019', "'")
    img = Image.new('RGB', (W, H), (0, 0, 0)); d = ImageDraw.Draw(img)
    d.line([(24, 24), (24, 120)], fill=BLANC, width=3); d.line([(24, 24), (150, 24)], fill=BLANC, width=3)  # filets de la charte
    d.line([(W - 24, H - 24), (W - 24, H - 120)], fill=BLANC, width=3); d.line([(W - 24, H - 24), (W - 150, H - 24)], fill=BLANC, width=3)
    try:
        logo = Image.open(os.path.join(SITE, 'logo-solubles-hd.png')).convert('RGBA')
        logo = logo.resize((int(logo.width * 40 / logo.height), 40)); img.paste(logo, (M, 52), logo)
    except OSError:
        d.text((M, 52), 'Soluble(s).', font=f('archivo-black', 36), fill=BLANC)
    f1 = f('archivo-600', 24)
    d.text((W - M, 64), propre(surtitre.upper(), f1), font=f1, fill=GRIS, anchor='ra')
    f2 = f('archivo-black', 30)
    d.text((M, 150), propre(f"{pol_t} · {e.get('p', '')}".upper(), f2), font=f2, fill=pol_c)
    big = propre(e.get('b', ''), f('archivo-black', 10))
    taille = 170
    while taille > 70 and f('archivo-black', taille).getlength(big) > W - 2 * M: taille -= 6
    d.text((M, 200), big, font=f('archivo-black', taille), fill=pol_c)
    y = 200 + int(taille * 1.08)
    f3 = f('archivo-600', 38); mots, lignes, cur = propre(fige(e.get('t', ''), e.get('w', '')), f3).split(), [], ''
    for m in mots:
        essai = (cur + ' ' + m).strip()
        if f3.getlength(essai) <= W - 2 * M: cur = essai
        else: lignes.append(cur); cur = m
    if cur: lignes.append(cur)
    place = max(1, (H - 80 - y) // 48)
    if len(lignes) > place: lignes = lignes[:place]; lignes[-1] = lignes[-1].rstrip(' .,;:') + '…'
    for l in lignes: d.text((M, y), l, font=f3, fill=BLANC); y += 48
    f4 = f('archivo-600', 22)
    dom = 'direct.csoluble.media'; place_src = W - 2 * M - f4.getlength(dom) - 30
    src = propre(f"Source : {e.get('src', '')}")
    while f4.getlength(src) > place_src and len(src) > 12: src = src[:-2].rstrip(' ,;·(') + '…'  # coupe nette avant le nom du site
    d.text((M, H - 58), src, font=f4, fill=GRIS)
    d.text((W - M, H - 58), dom, font=f4, fill=VERT, anchor='ra')
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    img.save(chemin + '.tmp.png', 'PNG'); os.replace(chemin + '.tmp.png', chemin)
    return True

def publier_jour(out):
    import html
    h = html.escape
    ev = [e for e in out['events']]
    now = to_paris(out['generated'])
    today = now.date()
    chemin = os.path.join(CACHE, 'jours.json')
    try: hist = json.load(open(chemin, encoding='utf-8'))
    except (OSError, ValueError): hist = {}
    if not hist:  # cache perdu : on reprend l'historique publié sur le site, sinon les anciens récaps disparaîtraient
        try:
            h0 = json.loads(get(SITE_URL + 'jour/historique.json', timeout=30))
            if isinstance(h0, dict): hist = {k: v for k, v in h0.items() if len(k) == 10 and isinstance(v, dict) and 'faits' in v}
        except Exception:
            pass
    # correction des récaps passés : l'ancienne fiche fossile rapportait la production fossile à la consommation, sans heure
    for info in hist.values():
        for f in info.get('faits') or []:
            if f.get('t') == "de l'électricité consommée en France vient encore du gaz, du fioul et du charbon.":
                f['t'] = "de la consommation d'électricité en France équivalait, à l'heure du relevé, à la production des centrales au gaz, au fioul et au charbon."
    veille = [d for d in sorted(hist) if d < today.isoformat()]
    hier = {f.get('k') for f in hist[veille[-1]]['faits']} if veille else set()
    faits = choisir_jour(ev, today, hier)
    date_long = f"{'1er' if today.day == 1 else today.day} {MOIS_LONG[today.month - 1]}"
    url_j = f"{SITE_URL}jour/{today.isoformat()}/"
    pannes = len(out.get('errors') or [])
    ok = len(faits) >= 3 and any(e['pol'] == 'go' for e in faits) and any(e['pol'] == 'no' for e in faits) and pannes <= 6
    posts = posts_jour(faits, url_j, date_long) if ok else {}
    # mémoire des jours passés : dans le cache (persistant d'un passage à l'autre)
    garder = ('id', 'th', 'pol', 's', 'k', 'p', 'b', 't', 'c', 'src', 'w', 'u', 'ut')
    if faits:
        hist[today.isoformat()] = {'faits': [{k: e.get(k) for k in garder} for e in faits], 'gen': out['generated']}
    hist = dict(sorted(hist.items())[-JOURS_MAX:])
    tmp = chemin + '.tmp'; json.dump(hist, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False); os.replace(tmp, chemin)
    eps = [x for x in LISTE_EPS if x.get('img')][:3]
    jours = sorted(hist, reverse=True)
    themes_ok = [tk for tk, _ in NOMS_THEMES if sum(e['th'] == tk and e['s'] != 'po' for e in ev) >= 2]  # mêmes pages thèmes que la carte

    # image de partage du chiffre du jour (cartes de lien X, Bluesky, Threads) : les 14 derniers récaps, sinon l'image fixe
    img_ok = {}
    for d in jours[:14]:
        info = hist[d]
        if not info.get('faits'): continue
        y_, m_, j_ = map(int, d.split('-'))
        try:
            img_ok[d] = image_partage(info['faits'][0], f"Le récap du soir · {'1er' if j_ == 1 else j_} {MOIS_LONG[m_ - 1]} {y_}",
                                      os.path.join(SITE, 'jour', d, 'og.png'))
        except Exception as x:
            print('image de partage non faite :', type(x).__name__, str(x)[:120], file=sys.stderr)
    # le paramètre ?v= change quand le récap change : les réseaux rechargent alors l'image au lieu de garder l'ancienne
    ogimg = lambda d: (f"{SITE_URL}jour/{d}/og.png?v={re.sub(r'[^0-9]', '', hist[d]['gen'])[:12]}" if img_ok.get(d) else SITE_URL + 'og.png')
    if jours and img_ok.get(jours[0]):  # la carte elle-même partage aussi le chiffre du jour
        try:
            idx = os.path.join(SITE, 'index.html'); s_ = open(idx, encoding='utf-8').read()
            s2 = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{h(ogimg(jours[0]))}">', s_, count=1)
            s2 = re.sub(r'<meta property="og:image:alt" content="[^"]*">',
                        '<meta property="og:image:alt" content="Le chiffre du jour de la carte En direct de la transition, de Soluble(s).">', s2, count=1)
            if s2 != s_: open(idx + '.tmp', 'w', encoding='utf-8').write(s2); os.replace(idx + '.tmp', idx)
        except OSError:
            pass

    def page(d, b):
        info = hist[d]; fs = info['faits']
        y, m, j = map(int, d.split('-'))
        dl = f"{'1er' if j == 1 else j} {MOIS_LONG[m - 1]} {y}"
        canon = f"{SITE_URL}jour/{d}/"
        titre = f"La transition, le {dl} : ce qui avance, ce qui reste à faire · Soluble(s)"
        desc = ' '.join(phrase(e) for e in fs[:3])[:300]
        ld = {'@context': 'https://schema.org', '@type': 'NewsArticle', 'headline': f"La transition, le {dl}", 'description': desc,
              'datePublished': info['gen'], 'dateModified': info['gen'], 'inLanguage': 'fr-FR', 'url': canon, 'mainEntityOfPage': canon,
              'image': ogimg(d), 'isAccessibleForFree': True,
              'author': {'@type': 'Person', '@id': 'https://csoluble.media/simon-icard/#person', 'name': 'Simon Icard'},
              'publisher': {'@type': 'Organization', '@id': 'https://csoluble.media/#org', 'name': 'Soluble(s)', 'url': 'https://csoluble.media/'},
              'isBasedOn': sorted({e['src'] for e in fs}), 'isPartOf': {'@id': SITE_URL + '#site'}}
        ldt = json.dumps(ld, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e')
        H = [JOUR_PAGE.format(titre=h(titre), desc=h(desc), canon=canon, url=SITE_URL, gen=info['gen'], ld=ldt, b=b, ogimg=h(ogimg(d))),
             f'<p class="kick">Le récap du soir · {h(dl)}</p>',
             '<h1>Ce qui avance, <br><em>ce qui reste</em> à faire</h1>',
             '<p class="lead">Chaque soir, quelques chiffres publics tirés de la carte en direct de la transition. '
             'Vérifiés, sourcés, et autant de rouge que de vert.</p>']
        def fiche(e, une=False):
            lien = f'{b}#{h(e["id"])}'
            return (f'<p class="tag">{TAG[e["pol"]]} · {h(e["p"])}</p><p class="big">{h(e["b"])}</p>'
                    f'<p class="txt">{h(e["t"])}</p>' + (f'<p class="ou">{h(e["c"])}</p>' if e.get('c') and une else '')
                    + f'<p class="src">Source : {h(e["src"])} · {h(e["w"])}</p><a class="voir" href="{lien}">Voir sur la carte</a>')
        if fs:
            H.append(f'<section class="une {fs[0]["pol"]}" aria-label="Le chiffre du jour">{fiche(fs[0], True)}</section>')
            H.append('<ul class="faits">' + ''.join(f'<li class="{e["pol"]}">{fiche(e)}</li>' for e in fs[1:]) + '</ul>')
        if fs:  # partager, ou s'envoyer le récap par mail (liens simples : aucun script, aucun traceur)
            q = urllib.parse.quote
            for nb in (4, 3, 2, 1):  # un lien mailto trop long est tronqué par certaines messageries : on garde moins de faits
                corps = (f"Le récap du soir, {dl} : ce qui avance, ce qui reste à faire.\n\n"
                         + ''.join(f"• {phrase(e)}\n" for e in fs[:nb])
                         + f"\nTout le récap, avec les sources : {canon}\nLa carte en direct : {SITE_URL}\n\n"
                         + "Suivre Soluble(s), le podcast des solutions :\n" + ''.join(f"{n} : {u}\n" for n, u in PLATEFORMES)
                         + f"\n{MERCI}\n")
                mail = f"mailto:?subject={q(f'Le récap du soir · {dl} · Soluble(s)')}&body={q(corps)}"
                if len(mail) <= 2000: break
            acc = f"Le récap du soir de la transition, {dl} : ce qui avance, ce qui reste à faire. Des chiffres publics et sourcés, par Soluble(s)."
            res = [('X', f"https://x.com/intent/tweet?text={q(acc)}&url={q(canon)}"),
                   ('Bluesky', f"https://bsky.app/intent/compose?text={q(acc + ' ' + canon)}"),
                   ('Threads', f"https://www.threads.com/intent/post?text={q(acc)}&url={q(canon)}"),
                   ('LinkedIn', f"https://www.linkedin.com/sharing/share-offsite/?url={q(canon)}"),
                   ('WhatsApp', f"https://wa.me/?text={q(acc + ' ' + canon)}")]
            H.append('<section class="partage"><h2>Garder, partager</h2>'
                     f'<p><a class="btn-o mail" href="{h(mail)}">M\'envoyer ce récap par mail</a></p>'
                     '<p class="sur">Partager sur ' + ' '.join(f'<a class="btn-o" href="{h(u)}" target="_blank" rel="noopener noreferrer">{n}</a>' for n, u in res)
                     + '</p></section>')
        H.append('<section class="carte"><h2>La transition, en direct</h2>'
                 f'<p>Ces chiffres viennent d\'une carte qui rassemble {fr(len(ev))} faits issus de données publiques, mis à jour tous les quarts d\'heure : '
                 'électricité, eau, air, climat, mobilité, alimentation, égalité… En France, en Europe et dans le monde.</p>'
                 f'<a class="btn" href="{b}">Ouvrir la carte</a></section>')
        if eps:
            H.append('<section class="pod"><h2>Et pour aller plus loin</h2><p class="sous">Les solutions derrière les chiffres, '
                     'racontées par celles et ceux qui les font : les derniers épisodes de Soluble(s).</p><ul class="eps">')
            for x in eps:
                n = f"Épisode {x['n']}" if x.get('n') else 'Épisode'
                H.append(f'<li><a href="{h(x["p"])}"><img src="{h(x["img"])}" alt="" width="300" height="300" loading="lazy">'
                         f'<div><p class="n">{n}{" · " + h(x["g"]) if x.get("g") else ""}</p><p class="t">{h(x["t"])}</p></div></a></li>')
            H.append(f'</ul><p class="tous"><a href="{b}podcast/">Tous les épisodes</a> · <a href="https://csoluble.media/link">S\'abonner</a></p></section>')
        autres = [x for x in jours if x != d][:7]
        if autres:
            H.append('<nav class="arch" aria-label="Récaps précédents">Récaps précédents : ' + ' · '.join(
                f'<a href="{b}jour/{x}/">{int(x[8:])} {MOIS[int(x[5:7]) - 1]}</a>' for x in autres) + f' · <a href="{b}jour/rss.xml">RSS</a></nav>')
        H.append('<nav class="arch" aria-label="Par thème">Par thème : ' + ' · '.join(f'<a href="{b}{tk}/">{h(LIB_THEMES[tk][0])}</a>' for tk in themes_ok)
                 + f' · <a href="{b}etat.html">Tous les faits</a></nav>')
        H.append('</main><footer><p><a href="https://csoluble.media/">Soluble(s), le podcast des solutions</a> · '
                 '<a href="mailto:podcast&#64;csoluble&#46;media?subject=R%C3%A9cap%20%C2%B7%20Erreur">Signaler une erreur</a> · '
                 f'<a href="{b}mentions.html">Mentions légales</a></p></footer></div></body></html>')
        return '\n'.join(H)

    def ecrire(rel, txt):
        p = os.path.join(SITE, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p + '.tmp', 'w', encoding='utf-8').write(txt); os.replace(p + '.tmp', p)
    ecrire('jour/jour.css', JOUR_CSS)
    for d in jours:
        ecrire(f'jour/{d}/index.html', page(d, '../../'))
    if jours:
        # /jour/ = le récap le plus récent, sous sa propre adresse canonique datée
        ecrire('jour/index.html', page(jours[0], '../'))
    # flux RSS des récaps
    items = []
    for d in jours[:30]:
        fs = hist[d]['faits']; y, m, j = map(int, d.split('-'))
        t = to_paris(hist[d]['gen'])
        pub = t.strftime('%a, %d %b %Y %H:%M:%S %z')
        items.append(f"<item><title>{h(f'La transition, le {j} {MOIS_LONG[m - 1]} {y}')}</title><link>{SITE_URL}jour/{d}/</link>"
                     f"<guid isPermaLink=\"true\">{SITE_URL}jour/{d}/</guid><pubDate>{pub}</pubDate>"
                     f"<description>{h(' '.join(EMOJI[e['pol']] + ' ' + phrase(e) for e in fs))}</description></item>")
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Le récap du soir · En direct de la transition</title>'
           f'<link>{SITE_URL}jour/</link><description>Chaque soir, les chiffres publics de la transition : ce qui avance, ce qui reste à faire.</description>'
           f'<language>fr-fr</language>{"".join(items)}</channel></rss>\n')
    ecrire('jour/rss.xml', rss)
    ecrire('jour/historique.json', json.dumps(hist, ensure_ascii=False))  # copie publique, sert aussi de secours
    recap = {'date': today.isoformat(), 'date_long': date_long, 'genere': out['generated'], 'url': url_j, 'ok': ok,
             'raison': '' if ok else f"pas assez de faits sûrs ce soir ({len(faits)} faits, {pannes} sources en panne)",
             'posts': posts, 'longueurs': {k: (len(v) - len(url_j) + 23 + sum(1 for ch in v if ord(ch) >= 0x1F000) if k == 'x' else len(v)) for k, v in posts.items()},  # X : lien = 23 signes, émoji = 2
             'faits': [{'pol': e['pol'], 'texte': phrase(e), 'source': e['src'], 'quand': e['w']} for e in faits]}
    ecrire('jour/recap.json', json.dumps(recap, ensure_ascii=False, indent=1))
    # le plan du site et llms.txt connaissent les récaps
    sm = os.path.join(SITE, 'sitemap.xml')
    try:
        s = open(sm, encoding='utf-8').read()
        add_ = ''.join(f"<url><loc>{SITE_URL}jour/{d}/</loc><lastmod>{hist[d]['gen'][:10]}</lastmod></url>\n" for d in jours)
        if '/jour/' not in s: ecrire('sitemap.xml', s.replace('</urlset>', add_ + '</urlset>'))
        ll = os.path.join(SITE, 'llms.txt'); s = open(ll, encoding='utf-8').read()
        if '/jour/' not in s and '## Optionnel' in s:
            ecrire('llms.txt', s.replace('## Optionnel', f"## Récap du soir\n\n- [Le récap du jour]({SITE_URL}jour/) : chaque soir, quelques chiffres publics vérifiés, autant de rouge que de vert ([RSS]({SITE_URL}jour/rss.xml))\n\n## Optionnel", 1))
    except OSError:
        pass

PART_MAX_S = 240
class TropLong(BaseException): pass  # BaseException : les « except Exception » des sources ne peuvent pas l'avaler
def _trop_long(sig, frame): raise TropLong(f'source trop lente (plus de {PART_MAX_S} s), abandonnée pour ce passage')
def main():
    if hasattr(signal, 'SIGALRM'): signal.signal(signal.SIGALRM, _trop_long)
    L = json.load(open(os.path.join(HERE, 'lookup.json'), encoding='utf-8'))
    errors, vides = [], []
    os.makedirs(CACHE, exist_ok=True)
    for part in (podcast, france, monde, eau, logement, vivant, mobilite, biomethane, nappes, reemploi, europe_live, co2_air, secheresse, sncf_regularite, climate_pulse, el_nino, banquise, gistemp, feux,
                 artificialisation, catnat, plans_climat, cyclable, compteurs_velo, atlas_biodiversite, violences, wikipedia, faits_annuels,
                 bornes, voitures, ev_monde, elues, parlements, agriculture_bio, pesticides, eau_robinet, etiages, pollen, deforestation,
                 covoiturage, crues, air, cantines, egapro, ember_mois, ecowatt, previsions, vigilance_meteo, temperatures_villes, avalanches):
        start, last = len(EV), os.path.join(CACHE, f'dernier-{part.__name__}.json')
        t0 = dt.datetime.now().timestamp()
        try:
            if hasattr(signal, 'SIGALRM'): signal.alarm(PART_MAX_S)  # garde-fou : une source qui ne répond plus ne bloque pas tout le passage
            try: part(L)
            finally:
                if hasattr(signal, 'SIGALRM'): signal.alarm(0)
                print(f'{part.__name__} : {dt.datetime.now().timestamp() - t0:.0f} s', file=sys.stderr)
            if len(EV) == start and part not in (ecowatt, previsions, vigilance_meteo, pollen, deforestation, temperatures_villes, avalanches):  # aucune panne mais aucun fait : à surveiller
                vides.append(part.__name__)
            if len(EV) > start:  # on garde la dernière bonne récolte de chaque source, avec son heure
                json.dump({'_t': dt.datetime.now().timestamp(), 'ev': EV[start:]}, open(last, 'w', encoding='utf-8'), ensure_ascii=False)
        except (Exception, TropLong) as e:
            del EV[start:]
            errors.append(f'{part.__name__}: {type(e).__name__} {e}'[:200])
            if isinstance(e, Incoherent):  # chiffre invraisemblable : on ne ressert surtout pas l'ancienne fiche
                try: os.remove(last)
                except OSError: pass
                continue
            # panne passagère : on ressert la dernière récolte si elle a moins de 24 h
            try:
                box = json.load(open(last, encoding='utf-8'))
                if isinstance(box, dict) and dt.datetime.now().timestamp() - box.get('_t', 0) < 24 * 3600:
                    EV.extend(box['ev'])
            except (OSError, ValueError, KeyError):
                pass
    lier_episodes()
    per = collections.Counter(e['s'] for e in EV)
    if per['fr'] < 20 or per['eu'] < 10 or per['mo'] < 10:
        # on ne remplace pas un bon fichier par un fichier appauvri
        print('Trop peu de signaux, data.json conservé :', dict(per), errors, file=sys.stderr)
        sys.exit(1)
    out = {'errors': [e.split(':')[0] for e in errors], 'diag': errors + [f'{v}: aucun fait produit' for v in vides], 'episodes': LISTE_EPS, 'generated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'events': EV}
    tmp = os.path.join(SITE, 'data.json.tmp')
    json.dump(out, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, os.path.join(SITE, 'data.json'))
    publier_textes(out)
    publier_widget(out)
    publier_jour(out)
    print('OK', dict(per), errors, 'vides :', vides)

if __name__ == '__main__':
    main()
