'use strict';
(() => {
  const KIND = {solaire: 'Soleil', eolien: 'Vent', eau: 'Eau', bio: 'Bioénergies', stockage: 'Stockage', sobriete: 'Bas carbone',
    ecart: 'Écart', riviere: 'Rivières', logement: 'Logement', espece: 'Vivant', train: 'Train',
    nappe: 'Nappes', reemploi: 'Réemploi', enr: 'Renouvelables', co2: 'CO₂', secheresse: 'Sécheresse',
    temperature: 'Température', banquise: 'Banquise', feu: 'Feux de forêt',
    sol: 'Sols', catnat: 'Catastrophes', plan: 'Plans climat', foret: 'Forêts', velo: 'Vélo',
    atlas: 'Biodiversité locale', ecoute: 'Violences', lecture: 'Wikipédia',
    borne: 'Recharge', voiture: 'Voiture électrique',
    micro: 'Épisode', parite: 'Parité', champ: 'Agriculture bio',
    covoit: 'Covoiturage', crue: 'Crues', air: "Qualité de l'air", cantine: 'Cantines', salaire: 'Égalité au travail', ecowatt: 'Écowatt', vigilance: 'Vigilance météo', pesticide: 'Pesticides', pollen: 'Pollens', avalanche: 'Avalanches'};
  const THEMES = [['tout', 'Tout'], ['energie', 'Énergie'], ['eau', 'Eau'], ['air', 'Air'], ['climat', 'Climat'], ['territoires', 'Territoires'], ['logement', 'Logement'], ['reemploi', 'Réemploi'], ['vivant', 'Vivant'], ['mobilite', 'Mobilité'], ['alimentation', 'Alimentation'], ['egalite', 'Égalité'], ['violences', 'Violences'], ['societe', 'Société']];
  const POL = {go: 'Ça avance', no: 'Reste à faire', info: 'Constat'};
  const COLOR = {go: '#C1FF72', no: '#ED1D50', info: '#FFFFFF'};
  const SOURCES = [ // affichées seulement si la page contient des signaux de cette source
    ['RTE', 'RTE éCO2mix et part des renouvelables', 'https://odre.opendatasoft.com/explore/dataset/eco2mix-regional-tr/', 'Licence Ouverte 2.0'],
    ['Registre', 'Registre national des installations de production et de stockage', 'https://odre.opendatasoft.com/explore/dataset/registre-national-installation-production-stockage-electricite-agrege/', 'Licence Ouverte 2.0'],
    ['Hub', "Hub'Eau, hydrométrie (Vigicrues, DREAL)", 'https://hubeau.eaufrance.fr/page/api-hydrometrie', 'Licence Ouverte 2.0'],
    ['ADEME', 'ADEME, diagnostics de performance énergétique', 'https://data.ademe.fr/datasets/meg-83tjwtg8dyz4vv7h1dqe', 'Licence Ouverte 2.0'],
    ['GBIF', 'GBIF.org, observations naturalistes', 'https://www.gbif.org/', 'CC0 ou CC BY 4.0 selon le jeu'],
    ['SNCF', 'SNCF Voyageurs, émissions CO2e par liaison', 'https://ressources.data.sncf.com/explore/dataset/emission-co2-perimetre-complet/', 'voir le portail SNCF'],
    ['Our World', 'Our World in Data : énergie (Ember) et CO₂ (Global Carbon Project)', 'https://github.com/owid/energy-data', 'CC BY 4.0'],
    ['biométhane', "Points d'injection de biométhane (GRDF, GRTgaz, Teréga)", 'https://odre.opendatasoft.com/explore/dataset/points-dinjection-de-biomethane-en-france/', 'Licence Ouverte 2.0'],
    ['nappes', "Hub'Eau, niveau des nappes (ADES, BRGM)", 'https://hubeau.eaufrance.fr/page/api-piezometrie', 'Licence Ouverte 2.0'],
    ['circulaire', "ADEME, acteurs de l'économie circulaire", 'https://data.ademe.fr/datasets/wvw1zecq4f4gyvonve5j0hr7', 'Licence Ouverte 2.0'],
    ['Energy-Charts', 'Energy-Charts (Fraunhofer ISE)', 'https://www.energy-charts.info/', 'CC BY 4.0'],
    ['NOAA', 'NOAA GML et Scripps, CO₂ à Mauna Loa', 'https://gml.noaa.gov/ccgg/trends/', 'domaine public'],
    ['VigiEau', 'VigiEau, arrêtés sécheresse', 'https://www.data.gouv.fr/datasets/donnee-secheresse-vigieau/', 'Licence Ouverte 2.0'],
    ['AQST', 'SNCF Voyageurs et AQST, régularité TGV', 'https://ressources.data.sncf.com/explore/dataset/regularite-mensuelle-tgv-aqst/', 'voir le portail SNCF'],
    ['Climate Pulse', 'Copernicus C3S / ECMWF, Climate Pulse (ERA5)', 'https://pulse.climate.copernicus.eu/', 'CC BY 4.0, citation obligatoire (C3S / ECMWF)'],
    ['NSIDC', 'NSIDC, Sea Ice Index (NOAA)', 'https://nsidc.org/data/g02135', 'données publiques, citation demandée'],
    ['GISTEMP', 'NASA GISS, GISTEMP v4', 'https://data.giss.nasa.gov/gistemp/', 'domaine public, citation demandée'],
    ['EFFIS', 'Copernicus EMS, EFFIS et GWIS', 'https://forest-fire.emergency.copernicus.eu/', '© Union européenne, réutilisation autorisée avec citation'],
    ['Cerema', "Cerema, consommation d'espaces naturels, agricoles et forestiers", 'https://www.data.gouv.fr/datasets/6a01b9280dd2d45907e5fc61/', 'Licence Ouverte 2.0'],
    ['GASPAR', 'Géorisques, arrêtés de catastrophe naturelle (GASPAR)', 'https://www.georisques.gouv.fr/donnees/bases-de-donnees/base-gaspar', 'Licence Ouverte 2.0'],
    ['PCAET', 'ADEME, Territoires & Climat (plans climat)', 'https://data.ademe.fr/datasets/pcaet-(v2)-demarches-partie-1-entete', 'Licence Ouverte 2.0'],
    ['Géovélo', 'Linéaire cyclable (Géovélo, tableau de bord des mobilités durables)', 'https://www.data.gouv.fr/datasets/69b9882f87859d3898fe1171/', 'ODbL, © contributeurs OpenStreetMap'],
    ["contrôle sanitaire de l'eau potable", "Ministère de la Santé (ARS), contrôle sanitaire de l'eau potable (Hub'Eau)", 'https://hubeau.eaufrance.fr/page/api-qualite-eau-potable', 'Licence Ouverte 2.0'],
    ['Ville de Paris, comptage vélo', 'Ville de Paris, comptage vélo (compteurs permanents)', 'https://opendata.paris.fr/explore/dataset/comptage-velo-donnees-compteurs/', 'ODbL'],
    ['OFB', 'OFB, Atlas de la biodiversité communale', 'https://www.data.gouv.fr/datasets/atlas-de-la-biodiversite-communale-abc/', 'Licence Ouverte 2.0'],
    ['SSMSI', "SSMSI, délinquance enregistrée (ministère de l'Intérieur)", 'https://www.data.gouv.fr/datasets/621df2954fa5a3b5a023e23c/', 'Licence Ouverte 2.0'],
    ['DIHAL', 'DIHAL, hébergement des femmes victimes de violences', 'https://www.info.gouv.fr/organisation/delegation-interministerielle-a-l-hebergement-et-a-l-acces-au-logement/laction-pour-les-victimes-de-violences', 'information publique'],
    ['Wikimedia', 'Wikimedia, statistiques de consultation de Wikipédia', 'https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/', 'CC0'],
    ['IRVE', 'Base nationale consolidée des points de recharge (IRVE)', 'https://www.data.gouv.fr/datasets/685965d0ab901919e14a4a1b/', 'Licence Ouverte 2.0'],
    ['SDES', 'SDES, immatriculations et parc de voitures (tableau de bord des mobilités durables)', 'https://www.data.gouv.fr/datasets/69b988bc86054e800a635250/', 'ODbL'],
    ['AIE', 'AIE, Global EV Outlook (via Our World in Data)', 'https://ourworldindata.org/grapher/electric-car-sales-share', 'CC BY 4.0'],
    ['Soluble(s)', 'Soluble(s), le podcast (liste des épisodes)', 'https://csoluble.media/data/episodes.csv', '© Soluble(s), liens vers csoluble.media'],
    ['élus', 'Répertoire national des élus (ministère de l’Intérieur)', 'https://www.data.gouv.fr/datasets/repertoire-national-des-elus-1/', 'Licence Ouverte 2.0'],
    ['Banque mondiale', "Banque mondiale, femmes au Parlement (d'après l'UIP)", 'https://data.worldbank.org/indicator/SG.GEN.PARL.ZS', 'CC BY 4.0'],
    ['Agence Bio', 'Agence Bio, surfaces et opérateurs certifiés', 'https://www.data.gouv.fr/datasets/historique-detaille-des-surfaces-cheptels-et-nombre-doperateurs-par-departement/', 'Licence Ouverte 2.0'],
    ['IGN', 'IGN, inventaire forestier national', 'https://inventaire-forestier.ign.fr/', 'Licence Ouverte 2.0'],
    ['covoiturage', 'Registre de preuve de covoiturage (tableau de bord des mobilités durables)', 'https://www.data.gouv.fr/datasets/69b9892671a02fb27d4bd716/', 'ODbL'],
    ['Vigicrues', 'Vigicrues, vigilance crues', 'https://www.vigicrues.gouv.fr/', 'Licence Ouverte 2.0'],
    ['ATMO', "Atmo France et observatoires régionaux, indice ATMO de la qualité de l'air", 'https://www.data.gouv.fr/datasets/6149925a2ff0ab6cebdd6fe8/', 'ODbL'],
    ['indice pollen', 'Atmo France et observatoires régionaux, indice pollen communal', 'https://www.atmo-france.org/', 'ODbL'],
    ['BNVD', "BNVD, ventes de produits phytopharmaceutiques (Hub'Eau, OFB et BRGM)", 'https://hubeau.eaufrance.fr/page/api-vente-achat-phyto', 'Licence Ouverte 2.0'],
    ['Onde', "OFB, Observatoire national des étiages Onde (Hub'Eau)", 'https://hubeau.eaufrance.fr/page/api-ecoulement', 'Licence Ouverte 2.0'],
    ['Global Forest Watch', 'Global Nature Watch (ex-Global Forest Watch), alertes intégrées de perte de forêt (UMD/GLAD, WUR)', 'https://globalnaturewatch.org/', 'CC BY 4.0'],
    ['ma cantine', 'ma cantine, cantines et objectifs EGalim', 'https://www.data.gouv.fr/datasets/685a99a9e3d7d24940dcda3f/', 'Licence Ouverte 2.0'],
    ['Egapro', "Index de l'égalité professionnelle (Egapro)", 'https://egapro.travail.gouv.fr/', 'données publiques'],
    ['Ember', 'Ember, données mensuelles sur l’électricité', 'https://ember-energy.org/data/monthly-electricity-data/', 'CC BY 4.0'],
    ['Météo-France, vigilance', 'Météo-France, vigilance météorologique', 'https://vigilance.meteofrance.fr/', 'Licence Ouverte 2.0'],
    ['Météo-France, observations', 'Météo-France, observations des stations et fiches climatologiques (normales 1991-2020)', 'https://portail-api.meteofrance.fr/', 'Licence Ouverte 2.0'],
    ["Météo-France, bulletins d'estimation", "Météo-France, bulletins d'estimation du risque d'avalanche", 'https://meteofrance.com/meteo-montagne', 'Licence Ouverte 2.0'],
    ['Écowatt', 'RTE, Écowatt', 'https://www.monecowatt.fr/', 'données publiques RTE, réutilisation libre avec mention de la source (CGU Data RTE, art. 9)']];
  const SCALES = ['fr', 'eu', 'mo', 'po'];
  const EP_OK = /^https:\/\/csoluble\.media\/[A-Za-z0-9\-._~\/%]*$/;
  const CANON = 'https://direct.csoluble.media/';
  // Liens d'épisodes acceptés (même liste que dans build.py) : tout le reste est ignoré
  const EPS_OK = {
    p: EP_OK,
    img: /^https:\/\/csoluble\.media\/wp-content\/uploads\/[A-Za-z0-9\-._~\/%]+\.(?:webp|jpe?g|png)$/i,
    a: /^https:\/\/sphinx\.acast\.com\/[A-Za-z0-9\-._~\/%]+\.mp3$/,
    sp: /^https:\/\/open\.spotify\.com\/episode\/[A-Za-z0-9]+$/,
    ap: /^https:\/\/podcasts\.apple\.com\/[A-Za-z0-9\-._~\/%?=&]+$/,
    dz: /^https:\/\/(?:(?:www\.)?deezer\.com\/[A-Za-z0-9\-._~\/%?=&]+|link\.deezer\.com\/s\/[A-Za-z0-9]+)$/,
    yt: /^https:\/\/(?:youtu\.be|www\.youtube\.com)\/[A-Za-z0-9\-._~\/%?=&]+$/
  };
  const STEP_MS = 5000, REFRESH_MS = 10 * 60 * 1000, STALE_MS = 3 * 3600 * 1000;
  const NS = 'http://www.w3.org/2000/svg';
  const PATH_OK = /^[MLHVCSQTAZmlhvcsqtaz0-9.,\-\s]+$/;
  const $ = id => document.getElementById(id);
  const svg = $('map'), card = $('card');

  let GEO = null, DATA = null, scale = 'fr', theme = 'tout', queue = [], timer = null, playing = true, generated = null, current = null;
  let past = [], seenInRound = 0, roundSize = 0;

  /* ---------- chargement sûr : même origine, délai et taille bornés, schéma vérifié ---------- */
  async function load(url, maxBytes) {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 12000);
    try {
      const r = await fetch(url, {signal: ctl.signal, cache: 'no-cache'});
      if (!r.ok) throw new Error(r.status);
      const txt = await r.text();
      if (txt.length > maxBytes) throw new Error('trop gros');
      return JSON.parse(txt);
    } finally { clearTimeout(t); }
  }
  const str = (v, n) => (typeof v === 'string' ? v : '').slice(0, n);
  const fin = v => (typeof v === 'number' && Number.isFinite(v) ? v : null);
  function clean(raw) {
    if (!raw || !Array.isArray(raw.events)) throw new Error('format');
    const themes = THEMES.map(t => t[0]);
    const ev = raw.events.filter(e => e && SCALES.includes(e.s) && KIND[e.k]).map(e => ({
      id: /^[0-9a-f]{8}$/.test(e.id || '') ? e.id : null,
      th: themes.includes(e.th) ? e.th : 'energie', pol: POL[e.pol] ? e.pol : (e.k === 'ecart' ? 'no' : 'go'),
      s: e.s, k: e.k, p: str(e.p, 80), b: str(e.b, 14), t: str(e.t, 160), c: str(e.c, 200),
      src: str(e.src, 120), w: str(e.w, 40), x: fin(e.x), y: fin(e.y),
      hl: /^[REM]\d{1,4}$/.test(e.hl || '') ? e.hl : null,
      u: EP_OK.test(e.u || '') ? e.u : null, ut: str(e.ut, 80)
    }));
    const g = Date.parse(raw.generated);
    const eps = (Array.isArray(raw.episodes) ? raw.episodes : []).slice(0, 80).map(x => {
      const o = {id: str(x && x.id, 12), n: /^\d{1,4}$/.test(x && x.n || '') ? x.n : '', t: str(x && x.t, 160), g: str(x && x.g, 80),
                 d: /^\d{4}-\d{2}-\d{2}$/.test(x && x.d || '') ? x.d : '', dur: str(x && x.dur, 10), q: str(x && x.q, 220),
                 th: Array.isArray(x && x.th) ? x.th.filter(t => typeof t === 'string').slice(0, 6) : []};
      for (const k in EPS_OK) if (x && typeof x[k] === 'string' && EPS_OK[k].test(x[k])) o[k] = x[k];
      return o;
    }).filter(o => o.p && o.t);
    return {events: ev, episodes: eps, generated: Number.isFinite(g) ? g : null};
  }

  /* ---------- carte ---------- */
  function el(name, attrs) {
    const n = document.createElementNS(NS, name);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    return n;
  }
  function drawMap() {
    const S = GEO[scale];
    svg.replaceChildren();
    svg.setAttribute('viewBox', `0 0 ${S.w} ${S.h}`);
    if (S.sphere && PATH_OK.test(S.sphere)) svg.appendChild(el('path', {class: 'sph', d: S.sphere}));
    for (const s of S.shapes) {
      if (!PATH_OK.test(s.d) || !/^[REM]\d{1,4}$/.test(s.id)) continue;
      const p = el('path', {class: 'sh', d: s.d, 'data-id': s.id});
      const t = el('title', {}); t.textContent = s.n; p.appendChild(t);
      svg.appendChild(p);
    }
    svg.appendChild(el('g', {id: 'dots'}));
  }

  /* ---------- thèmes disponibles à l'échelle courante ---------- */
  const pool = () => DATA.events.filter(e => e.s === scale && (theme === 'tout' || e.th === theme));
  function renderThemes() {
    const has = new Set(DATA.events.filter(e => e.s === scale).map(e => e.th));
    if (theme !== 'tout' && !has.has(theme)) theme = 'tout';
    const nav = $('themes');
    nav.replaceChildren(...THEMES.filter(([k]) => k === 'tout' || has.has(k)).map(([k, label]) => {
      const b = document.createElement('button');
      b.dataset.t = k; b.textContent = label; b.setAttribute('aria-pressed', String(k === theme));
      return b;
    }));
    nav.hidden = nav.children.length < 3;
  }

  /* ---------- file d'attente variée ---------- */
  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  function buildQueue() {
    const by = {};
    for (const e of pool()) (by[e.th + e.k] ||= []).push(e);
    Object.values(by).forEach(shuffle);
    const q = []; let last = null;
    while (Object.values(by).some(a => a.length)) {
      let ks = Object.keys(by).filter(k => by[k].length && k !== last);
      if (!ks.length) ks = Object.keys(by).filter(k => by[k].length);
      let r = Math.random() * ks.reduce((s, k) => s + Math.sqrt(by[k].length), 0), k = ks[0];
      for (const kk of ks) { r -= Math.sqrt(by[kk].length); if (r <= 0) { k = kk; break; } }
      q.push(by[k].pop()); last = k;
    }
    const i = q.findIndex(e => e.x === null);
    if (i > 0) q.unshift(q.splice(i, 1)[0]);
    return q;
  }

  /* ---------- affichage d'un signal ---------- */
  function show(e) {
    current = e; $('share').disabled = false;
    const col = COLOR[e.pol];
    card.style.setProperty('--k', col);
    $('icoUse').setAttribute('href', '#i-' + e.k);
    $('tag').textContent = POL[e.pol] + ' · ' + KIND[e.k];
    $('place').textContent = e.p;
    $('big').textContent = e.b;
    $('txt').textContent = e.t;
    $('ctx').textContent = e.c;
    const ep = $('ep');
    ep.hidden = !e.u;
    if (e.u) {
      const ici = !!episodeDe(e.u); // l'épisode est dans la liste : il s'ouvre ici, sinon sur csoluble.media
      ep.href = e.u; ep.target = ici ? '' : '_blank';
      ep.textContent = (e.s === 'po' ? (ici ? 'Tous les épisodes et plateformes' : "Écouter l'épisode") : 'Sur ce sujet dans Soluble(s) : ' + (e.ut || 'écouter')) + (ici ? '' : ' ↗');
    }
    $('src').textContent = e.src.endsWith(e.w) ? e.src : e.src + ' · ' + e.w;
    card.classList.remove('swap'); void card.offsetWidth; card.classList.add('swap');

    montrerPod(e);
    svg.style.setProperty('--k', col);
    svg.classList.toggle('whole', e.x === null);
    svg.querySelectorAll('.sh.on').forEach(p => p.classList.remove('on'));
    if (e.hl) { const p = svg.querySelector(`[data-id="${e.hl}"]`); if (p) p.classList.add('on'); }
    if (e.x !== null) {
      const g = $('dots'), r = GEO[scale].w / 140;
      g.querySelectorAll('.dot').forEach(d => d.classList.add('old'));
      g.querySelectorAll('.ring').forEach(d => d.remove());
      const ring = el('circle', {class: 'ring', cx: e.x, cy: e.y, r});
      const dot = el('circle', {class: 'dot', cx: e.x, cy: e.y, r});
      ring.style.setProperty('--k', col); dot.style.setProperty('--k', col);
      const t = el('title', {}); t.textContent = e.p + ' · ' + e.b; dot.appendChild(t);
      dot.addEventListener('click', () => { pause(); show(e); });
      g.append(ring, dot);
      const all = g.querySelectorAll('.dot'); if (all.length > 40) all[0].remove();
    }
  }
  function tick() {
    if (scale === 'po') return;
    if (!queue.length) {
      if (roundSize && seenInRound >= roundSize) { endOfRound(); return; }
      queue = buildQueue(); roundSize = queue.length; seenInRound = 0;
    }
    const e = queue.shift(); if (!e) return;
    if (current) past.push(current); if (past.length > 50) past.shift();
    seenInRound++; show(e); restartTimer();
  }
  function back() {
    const e = past.pop(); if (!e) return;
    if (current) queue.unshift(current);
    seenInRound = Math.max(0, seenInRound - 1); show(e); restartTimer();
  }
  // Point d'arrêt volontaire : pas de défilement sans fin
  function endOfRound() {
    pause();
    current = null;
    card.style.setProperty('--k', '#C1FF72');
    $('icoUse').setAttribute('href', '#i-sobriete');
    $('tag').textContent = 'Fin du tour';
    $('place').textContent = '';
    $('big').textContent = String(roundSize);
    $('txt').textContent = 'faits vérifiés vus. Les données se renouvellent tout au long de la journée.';
    $('share').disabled = true;
    $('ctx').textContent = 'Revenez plus tard, ou appuyez sur → pour refaire un tour.';
    $('src').textContent = '';
    roundSize = 0; seenInRound = 0;
  }
  function restartTimer() { const b = $('timer'); b.className = ''; void b.offsetWidth; b.className = playing ? 'run' : 'hold'; }
  let due = 0, held = false, remaining = 0, holdT = null;
  function schedule(ms) { clearTimeout(timer); due = Date.now() + ms; timer = setTimeout(() => { tick(); if (playing) schedule(STEP_MS); }, ms); }
  function play() {
    schedule(STEP_MS); playing = true;
    $('play').textContent = '❚❚'; $('play').setAttribute('aria-label', 'Pause'); restartTimer();
  }
  function pause() {
    clearTimeout(timer); playing = false;
    $('play').textContent = '▶'; $('play').setAttribute('aria-label', 'Lecture'); restartTimer();
  }
  function refreshView() {
    const po = scale === 'po', venaitDuPodcast = stage.classList.contains('po');
    stage.classList.toggle('po', po); gridEl.hidden = !po;
    if (po) { pause(); theme = 'tout'; renderThemes(); renderGrid(); if (audio) majEcoute(); return; } // grille : pas de défilement automatique
    if (venaitDuPodcast && !(audio && !audio.paused)) playing = true; // retour sur la carte : le défilement reprend, sauf pendant une écoute
    drawMap(); renderThemes(); queue = []; roundSize = 0; past = []; tick(); if (playing) play();
    if (audio) majEcoute();
  }
  function setScale(s) {
    scale = s;
    document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.s === s)));
    refreshView();
  }
  function setTheme(t) { theme = t; renderThemes(); if (scale === 'po') { renderGrid(); return; } queue = []; roundSize = 0; past = []; tick(); if (playing) play(); }

  /* ---------- image à partager : carré 1500 px à la charte Soluble(s) ---------- */
  function wrap(ctx, text, maxW) {
    const words = text.split(' '), lines = []; let line = '';
    for (const w of words) { const t = line ? line + ' ' + w : w; if (ctx.measureText(t).width > maxW && line) { lines.push(line); line = w; } else line = t; }
    if (line) lines.push(line);
    return lines;
  }
  let logoP = null;
  function loadLogo() { // image du même site : le dessin reste exportable
    if (!logoP) logoP = new Promise(res => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = 'logo-solubles-hd.png'; });
    return logoP;
  }
  async function renderImage(e) {
    await Promise.all(['64px "Archivo Black"', '40px Archivo', '600 40px Archivo'].map(f => document.fonts.load(f).catch(() => {})));
    const W = 1500, c = document.createElement('canvas'); c.width = c.height = W;
    const x = c.getContext('2d'), col = COLOR[e.pol], M = 96;
    x.fillStyle = '#000'; x.fillRect(0, 0, W, W);
    x.strokeStyle = '#fff'; x.lineWidth = 6;
    x.beginPath(); x.moveTo(40, 190); x.lineTo(40, 40); x.lineTo(190, 40); x.stroke();
    x.beginPath(); x.moveTo(W - 40, W - 190); x.lineTo(W - 40, W - 40); x.lineTo(W - 190, W - 40); x.stroke();
    x.textBaseline = 'alphabetic';
    // le logo Soluble(s) (son carré rouge est le seul rouge de l'en-tête), sinon le nom en texte
    const logo = await loadLogo();
    let bw;
    if (logo) { const lh = 62; bw = logo.naturalWidth * lh / logo.naturalHeight; x.drawImage(logo, M, 98, bw, lh); }
    else { x.fillStyle = '#fff'; x.font = '64px "Archivo Black"'; x.fillText('SOLUBLE(S)', M, 150); bw = x.measureText('SOLUBLE(S)').width; }
    x.fillStyle = '#3a3a3a'; x.fillRect(M + bw + 28, 104, 2, 50);
    x.fillStyle = '#fff'; x.beginPath(); x.arc(M + bw + 52, 129, 7, 0, 7); x.fill();
    x.fillStyle = '#9a9a9a'; x.font = '600 30px Archivo'; x.fillText('EN DIRECT DE LA TRANSITION', M + bw + 70, 140);
    // carte
    const S = GEO[e.s], box = {x: 760, y: 210, w: 660, h: 560}, k = Math.min(box.w / S.w, box.h / S.h);
    const ox = box.x + (box.w - S.w * k) / 2, oy = box.y + (box.h - S.h * k) / 2;
    x.save(); x.translate(ox, oy); x.scale(k, k);
    for (const s of S.shapes) {
      if (!PATH_OK.test(s.d)) continue;
      const p = new Path2D(s.d);
      const on = e.hl === s.id || e.x === null;
      x.fillStyle = '#1c1c1c'; x.fill(p);
      if (on) { x.fillStyle = col; x.globalAlpha = e.x === null ? .28 : .55; x.fill(p); x.globalAlpha = 1; } x.strokeStyle = '#000'; x.lineWidth = 1 / k; x.stroke(p);
    }
    if (e.x !== null) {
      x.fillStyle = col; x.beginPath(); x.arc(e.x, e.y, 9 / k * 1.6, 0, 7); x.fill();
      x.strokeStyle = col; x.lineWidth = 3 / k; x.beginPath(); x.arc(e.x, e.y, 30 / k, 0, 7); x.stroke();
    }
    x.restore();
    // texte
    let y = 300;
    x.fillStyle = col; x.font = '34px "Archivo Black"'; x.fillText((POL[e.pol] + ' · ' + KIND[e.k]).toUpperCase(), M, y);
    x.fillStyle = '#fff'; x.font = '600 40px Archivo'; y += 70;
    for (const l of wrap(x, e.p, 620).slice(0, 2)) { x.fillText(l, M, y); y += 50; }
    x.fillStyle = col; let size = 230; x.font = `${size}px "Archivo Black"`;
    while (x.measureText(e.b).width > 640 && size > 110) { size -= 10; x.font = `${size}px "Archivo Black"`; }
    y += size * .82; x.fillText(e.b, M - 6, y); y = Math.max(y + 90, 800);
    x.fillStyle = '#fff'; x.font = '50px Archivo';
    for (const l of wrap(x, e.t, W - 2 * M).slice(0, 3)) { x.fillText(l, M, y); y += 64; }
    x.fillStyle = '#b5b5b5'; x.font = '36px Archivo'; y += 16;
    for (const l of wrap(x, e.c, W - 2 * M).slice(0, 3)) { x.fillText(l, M, y); y += 48; }
    x.fillStyle = '#9a9a9a'; x.font = '28px Archivo';
    const src = 'Source : ' + (e.src.endsWith(e.w) ? e.src : e.src + ' · ' + e.w);
    wrap(x, src, W - 2 * M - 120).slice(0, 2).forEach((l, i) => x.fillText(l, M, W - 150 + i * 38));
    x.fillStyle = '#C1FF72'; x.font = '600 32px Archivo'; x.fillText('direct.csoluble.media', M, W - 70);
    return new Promise(res => c.toBlob(b => res(b), 'image/png'));
  }
  const shareText = e => `${e.p} : ${e.b} ${e.t} Source : ${e.src.endsWith(e.w) ? e.src : e.src + ', ' + e.w}. Via Soluble(s), en direct de la transition :`;
  const shareUrl = e => CANON + (e.id ? '#' + e.id : '');

  let lastBlobUrl = null, lastBlob = null, lastName = '';
  async function share() {
    const e = current; if (!e || !GEO) return; // rien à partager sur la carte de fin de tour
    pause();
    const btn = $('share'); btn.disabled = true;
    try {
      const blob = await renderImage(e);
      const file = new File([blob], `soluble-direct-${e.id || 'signal'}.png`, {type: 'image/png'});
      const data = {files: [file], title: 'En direct de la transition', text: shareText(e) + ' ' + shareUrl(e)};
      if (navigator.canShare && navigator.canShare(data)) {
        try { await navigator.share(data); return; } catch (err) { if (err && err.name === 'AbortError') return; }
      }
      if (lastBlobUrl) URL.revokeObjectURL(lastBlobUrl);
      lastBlobUrl = URL.createObjectURL(blob); lastBlob = blob; lastName = file.name;
      $('shotImg').src = lastBlobUrl;
      $('shotDl').href = lastBlobUrl; $('shotDl').download = file.name;
      $('shotText').textContent = shareText(e) + ' ' + shareUrl(e);
      openSheet('shot');
    } catch (_) {
      $('fresh').textContent = "L'image n'a pas pu être créée.";
    } finally { btn.disabled = false; }
  }
  async function copy(text, btn) {
    try { await navigator.clipboard.writeText(text); btn.textContent = 'Copié'; }
    catch (_) { btn.textContent = 'Copie impossible ici'; }
    setTimeout(() => { btn.textContent = btn.dataset.label; }, 2000);
  }

  /* ---------- fraîcheur ---------- */
  const fmt = new Intl.DateTimeFormat('fr-FR', {timeZone: 'Europe/Paris', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit'});
  function freshness() {
    const f = $('fresh');
    if (!generated) { f.textContent = 'Données publiques'; return; }
    const old = Date.now() - generated > STALE_MS;
    f.textContent = (old ? 'Données du ' : 'Mis à jour le ') + fmt.format(generated);
    f.classList.toggle('stale', old);
    $('upd').textContent = 'Dernière mise à jour : ' + fmt.format(generated) + '. Chaque fiche indique de quand date le fait : le quart d\'heure pour l\'électricité et les rivières, le mois pour le logement, l\'année pour les bilans européens et mondiaux.';
    const used = SOURCES.filter(([key]) => DATA.events.some(e => e.src.includes(key)));
    $('srcList').replaceChildren(...used.map(([, name, url, lic]) => {
      const li = document.createElement('li'), a = document.createElement('a');
      a.href = url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = name;
      li.append(a, document.createTextNode('. ' + lic + '.'));
      return li;
    }));
  }
  async function refresh() {
    try { const d = clean(await load('data.json', 2_000_000)); if (d.events.length) { DATA = d; generated = d.generated; freshness(); if (scale === 'po' && !openId) renderGrid(); } }
    catch (_) { /* on garde les données déjà chargées */ }
  }

  /* ---------- panneaux ---------- */
  let lastFocus = null, openId = null;
  function openSheet(id) {
    lastFocus = document.activeElement; openId = id;
    const s = $(id); s.hidden = false; s.querySelector('.close').focus(); pause();
  }
  function closeSheet() { if (!openId) return; $(openId).hidden = true; openId = null; if (lastFocus) lastFocus.focus(); if (typeof placerAudio === 'function') { placerAudio(); majEcoute(); } }
  // Adresse assemblée ici plutôt qu'écrite dans la page, pour la cacher aux robots qui collectent les e-mails
  const MAIL = ['podcast', 'csoluble.media'].join('@');
  function mailto(objet, corps) { return 'mailto:' + MAIL + '?subject=' + encodeURIComponent('En direct · ' + objet) + '&body=' + encodeURIComponent(corps); }
  function majContact() {
    const e = current;
    $('mailErr').href = e
      ? mailto('Erreur · ' + (e.id || ''), 'Fait concerné : ' + e.b + ' ' + e.t + ' (' + e.p + ')\nSource : ' + e.src + ', ' + e.w + '\nLien : ' + shareUrl(e) + '\n\nCe qui me semble faux, et ma source :\n')
      : mailto('Erreur', 'Ce qui me semble faux, et ma source :\n');
    $('mailProp').href = mailto('Proposition', 'Ma proposition (donnée publique, source, solution à montrer) :\n');
  }
  $('openInfo').addEventListener('click', () => { majContact(); openSheet('sheet'); });
  // Lien « Récap » : on affiche la date du dernier récap s'il est récent (sinon « du soir »)
  fetch('jour/recap.json', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).then(j => {
    const d = j && j.ok && /^\d{4}-\d{2}-\d{2}$/.test(j.date || '') ? new Date(j.date + 'T12:00:00') : null;
    if (!d || Date.now() - d > 2.5 * 864e5) return;
    const txt = ' du ' + d.toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' });
    document.querySelectorAll('.recap-d').forEach(s => { s.textContent = txt; });
  }).catch(() => {});
  document.querySelectorAll('.close').forEach(b => b.addEventListener('click', closeSheet));
  document.querySelectorAll('.sheet').forEach(s => s.addEventListener('click', e => { if (e.target === s) closeSheet(); }));
  $('copyText').addEventListener('click', e => copy($('shotText').textContent, e.currentTarget));
  $('copyLink').addEventListener('click', e => current && copy(shareUrl(current), e.currentTarget));
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeSheet();
    if (openId) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { tick(); if (playing) play(); }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { back(); if (playing) play(); }
    if (e.key === ' ' && e.target === document.body) { e.preventDefault(); playing ? pause() : (tick(), play()); }
  });

  document.querySelector('.tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (b && SCALES.includes(b.dataset.s)) setScale(b.dataset.s); });
  $('themes').addEventListener('click', e => { const b = e.target.closest('button'); if (b && THEMES.some(t => t[0] === b.dataset.t)) setTheme(b.dataset.t); });
  $('play').addEventListener('click', () => (playing ? pause() : (tick(), play())));
  $('next').addEventListener('click', () => { tick(); if (playing) play(); });
  $('share').addEventListener('click', share);
  $('ep').addEventListener('click', ev => {
    if (playing) pause(); // on écoute : la carte s'arrête
    const x = current && episodeDe(current.u);
    if (x) { ev.preventDefault(); ouvrirEpisodes(x.id); }
  });

  /* ---------- épisodes : liste à déplier, écoute au toucher seulement ---------- */
  const listEl = $('epList'), listenBtn = $('listen');
  let audio = null, audioEp = null, listeFaite = false;
  const norm = u => (u || '').replace(/\/+$/, '') + '/';
  function episodeDe(u) { return u && DATA && DATA.episodes ? DATA.episodes.find(x => norm(x.p) === norm(u)) : null; }
  function dateCourte(d) { if (!d) return ''; const [a, m, j] = d.split('-').map(Number); return (j === 1 ? '1er' : j) + ' ' + MOIS[m - 1] + ' ' + a; }
  const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
  function lien(href, txt) { const a = document.createElement('a'); a.href = href; a.textContent = txt; a.target = '_blank'; a.rel = 'noopener noreferrer'; return a; }
  function construireListe() {
    if (listeFaite || !DATA) return;
    listeFaite = true;
    listEl.replaceChildren(...DATA.episodes.map(x => {
      const li = document.createElement('li'); li.className = 'epi'; li.dataset.id = x.id;
      const h = document.createElement('button'); h.className = 'epi-h'; h.setAttribute('aria-expanded', 'false');
      if (x.img) { const im = document.createElement('img'); im.src = x.img; im.alt = ''; im.loading = 'lazy'; im.width = 56; im.height = 56; im.referrerPolicy = 'no-referrer'; h.appendChild(im); }
      const t = document.createElement('span'); t.className = 'epi-t';
      const b = document.createElement('b'); b.textContent = x.t;
      const m = document.createElement('small'); m.textContent = [x.n ? 'Ép. ' + x.n : '', dateCourte(x.d), x.dur].filter(Boolean).join(' · ');
      t.append(b, m); h.appendChild(t);
      const body = document.createElement('div'); body.className = 'epi-b'; body.hidden = true;
      if (x.q) { const q = document.createElement('p'); q.textContent = x.q; body.appendChild(q); }
      const slot = document.createElement('div'); slot.className = 'epi-audio';
      if (x.a) { const go = document.createElement('button'); go.className = 'act'; go.textContent = '▶ Écouter ici'; go.addEventListener('click', () => ecouter(x)); slot.appendChild(go); }
      body.appendChild(slot);
      const pl = document.createElement('p'); pl.className = 'plat';
      const liens = [['sp', 'Spotify'], ['ap', 'Apple Podcasts'], ['dz', 'Deezer'], ['yt', 'YouTube']].filter(([k]) => x[k]).map(([k, n]) => lien(x[k], n));
      liens.push(lien(x.p, "Fiche de l'épisode"));
      pl.append('Aussi sur : ');
      liens.forEach((a, i) => { if (i) pl.append(' · '); pl.appendChild(a); });
      body.appendChild(pl);
      h.addEventListener('click', () => deplier(li));
      li.append(h, body);
      return li;
    }));
  }
  function deplier(li, ouvrir) {
    const h = li.querySelector('.epi-h'), b = li.querySelector('.epi-b');
    const on = ouvrir === undefined ? b.hidden : ouvrir;
    b.hidden = !on; h.setAttribute('aria-expanded', String(on));
  }
  /* onglet Podcast : grille des pochettes, du plus récent au plus ancien ; le lecteur en tête quand on écoute */
  const gridEl = $('grid'), gridList = $('gridList'), gridSlot = $('gridSlot');
  function renderGrid() {
    if (!DATA) return;
    const thDe = new Map(DATA.events.filter(e => e.s === 'po' && e.u).map(e => [norm(e.u), e.th]));
    const eps = DATA.episodes.filter(x => theme === 'tout' || x.th.includes(theme) || thDe.get(norm(x.p)) === theme);
    const par = DATA.events.find(e => e.s === 'po' && e.k === 'parite');
    $('gridHead').textContent = eps.length + (eps.length > 1 ? ' épisodes, du plus récent au plus ancien.' : ' épisode.') + (par && theme === 'tout' ? ' ' + par.b + ' ' + par.t : '');
    gridList.replaceChildren(...eps.map(x => {
      const li = document.createElement('li'), b = document.createElement('button');
      b.className = 'tile'; b.dataset.id = x.id; b.setAttribute('aria-label', x.t);
      if (x.img) { const im = document.createElement('img'); im.src = x.img; im.alt = ''; im.loading = 'lazy'; im.width = 300; im.height = 300; im.referrerPolicy = 'no-referrer'; b.appendChild(im); }
      else { const t = document.createElement('span'); t.className = 'tile-t'; t.textContent = x.t; b.appendChild(t); }
      const m = document.createElement('span'); m.className = 'tile-m'; m.textContent = [x.n ? 'Ép. ' + x.n : '', dateCourte(x.d)].filter(Boolean).join(' · ');
      b.appendChild(m); b.addEventListener('click', () => ouvrirEpisodes(x.id));
      li.appendChild(b); return li;
    }));
    placerAudio();
  }
  function montrerPod() { if (audio) majEcoute(); }
  // le lecteur (un seul à la fois) va là où l'on regarde : liste ouverte, sinon en tête de la grille
  function placerAudio() {
    const ici = audioEp && (openId === 'eps' ? listEl.querySelector(`[data-id="${CSS.escape(audioEp.id)}"] .epi-audio`) : gridSlot);
    if (audio && ici && pl.parentNode !== ici) ici.appendChild(pl);
    document.querySelectorAll('.epi').forEach(li => { const b = li.querySelector('.epi-audio .act'); if (b) b.hidden = !!(audio && audioEp && li.dataset.id === audioEp.id); });
    const enTete = !!(audio && !audio.ended && pl.parentNode === gridSlot);
    $('gridPlayer').hidden = !enTete;
    pl.classList.toggle('in-list', openId === 'eps');
    gridList.querySelectorAll('.tile').forEach(t => t.classList.toggle('on', !!(audio && audioEp && t.dataset.id === audioEp.id && !audio.ended)));
  }
  function ouvrirEpisodes(id) {
    construireListe(); openSheet('eps');
    if (!id) return;
    const li = listEl.querySelector(`[data-id="${CSS.escape(id)}"]`);
    placerAudio();
    if (li) { deplier(li, true); li.scrollIntoView({block: 'start'}); li.querySelector('.epi-h').focus(); }
  }
  /* ---------- lecteur maison, à la charte : pochette, grand bouton vert, barre, ±15/30 s, vitesse ---------- */
  const ICO = {
    play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg>',
    pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.6v14H7zM13.4 5H17v14h-3.6z"/></svg>',
    back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5V2L7 6l5 4V7a6 6 0 1 1-6 6H4a8 8 0 1 0 8-8z"/></svg>',
    fwd: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5V2l5 4-5 4V7a6 6 0 1 0 6 6h2a8 8 0 1 1-8-8z"/></svg>'};
  const pl = document.createElement('div');
  pl.className = 'pl';
  pl.innerHTML = '<img class="pl-cov" alt="" width="88" height="88"><div class="pl-head"><p class="pl-k"></p><button class="pl-t"></button></div>'
    + '<div class="pl-bar"><div class="pl-fill"></div><input class="pl-seek" type="range" min="0" max="1000" step="1" value="0" aria-label="Position dans l\'épisode"></div>'
    + '<div class="pl-times"><span class="pl-cur">0:00</span><span class="pl-rest">-0:00</span></div>'
    + '<div class="pl-row"><span></span><div class="pl-btns">'
    + '<button class="pl-skip" data-d="-15" aria-label="Reculer de 15 secondes">' + ICO.back + '<i>15</i></button>'
    + '<button class="pl-play" aria-label="Lecture">' + ICO.play + '</button>'
    + '<button class="pl-skip" data-d="30" aria-label="Avancer de 30 secondes">' + ICO.fwd + '<i>30</i></button>'
    + '</div><span class="pl-end"><button class="pl-speed" aria-label="Vitesse de lecture">1×</button></span></div>';
  const q = c => pl.querySelector(c);
  const plPlay = q('.pl-play'), plSeek = q('.pl-seek'), plSpeed = q('.pl-speed');
  const temps = t => { if (!Number.isFinite(t) || t < 0) t = 0; t = Math.floor(t); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = String(t % 60).padStart(2, '0'); return h ? h + ':' + String(m).padStart(2, '0') + ':' + s : m + ':' + s; };
  function majLecteur() {
    if (!audio) return;
    const d = audio.duration, c = audio.currentTime, p = Number.isFinite(d) && d > 0 ? c / d : 0;
    if (!seeking) plSeek.value = String(Math.round(p * 1000));
    pl.style.setProperty('--p', (p * 100).toFixed(2) + '%');
    q('.pl-cur').textContent = temps(c);
    q('.pl-rest').textContent = Number.isFinite(d) ? '-' + temps(d - c) : '';
    const on = !audio.paused && !audio.ended;
    plPlay.innerHTML = on ? ICO.pause : ICO.play; plPlay.setAttribute('aria-label', on ? 'Pause' : 'Lecture');
    pl.classList.toggle('on', on);
  }
  let seeking = false;
  plPlay.addEventListener('click', () => { if (!audio) return; audio.paused ? audio.play().catch(() => {}) : audio.pause(); });
  pl.querySelectorAll('.pl-skip').forEach(b => b.addEventListener('click', () => {
    if (!audio) return; const d = Number(b.dataset.d);
    audio.currentTime = Math.max(0, Math.min((audio.duration || 1e9) - 1, audio.currentTime + d)); majLecteur();
  }));
  plSeek.addEventListener('input', () => { seeking = true; if (audio && Number.isFinite(audio.duration)) { pl.style.setProperty('--p', plSeek.value / 10 + '%'); q('.pl-cur').textContent = temps(plSeek.value / 1000 * audio.duration); } });
  plSeek.addEventListener('change', () => { seeking = false; if (audio && Number.isFinite(audio.duration)) audio.currentTime = plSeek.value / 1000 * audio.duration; });
  const VITESSES = [1, 1.25, 1.5, 2];
  plSpeed.addEventListener('click', () => {
    if (!audio) return; const v = VITESSES[(VITESSES.indexOf(audio.playbackRate) + 1) % VITESSES.length];
    audio.playbackRate = v; plSpeed.textContent = String(v).replace('.', ',') + '×';
  });
  q('.pl-t').addEventListener('click', () => { if (openId !== 'eps') ouvrirEpisodes(audioEp && audioEp.id); });
  function ecouter(x) {
    if (audio) { audio.pause(); audio.remove(); }
    audio = document.createElement('audio'); audio.preload = 'none'; audio.src = x.a; audioEp = x;
    audio.playbackRate = 1; plSpeed.textContent = '1×';
    const cov = q('.pl-cov'); cov.hidden = !x.img; if (x.img) { cov.src = x.img; cov.referrerPolicy = 'no-referrer'; }
    q('.pl-k').textContent = (x.n ? 'Ép. ' + x.n + ' · ' : '') + 'Soluble(s)' + (x.dur ? ' · ' + x.dur : '');
    q('.pl-t').textContent = x.t; q('.pl-rest').textContent = x.dur ? '-' + x.dur : '';
    audio.addEventListener('play', () => { if (playing) pause(); majEcoute(); majLecteur(); });
    audio.addEventListener('pause', () => { majEcoute(); majLecteur(); });
    ['timeupdate', 'loadedmetadata', 'durationchange', 'seeked'].forEach(ev => audio.addEventListener(ev, majLecteur));
    audio.addEventListener('waiting', () => pl.classList.add('wait'));
    ['playing', 'canplay', 'pause'].forEach(ev => audio.addEventListener(ev, () => pl.classList.remove('wait')));
    audio.addEventListener('ended', () => { majEcoute(); majLecteur(); placerAudio(); });
    pl.appendChild(audio);
    (openId === 'eps' ? listEl.querySelector(`[data-id="${CSS.escape(x.id)}"] .epi-audio`) : gridSlot).appendChild(pl);
    placerAudio(); majLecteur();
    if ('mediaSession' in navigator) { // écran verrouillé et casque : titre, pochette, boutons
      try {
        navigator.mediaSession.metadata = new MediaMetadata({title: x.t, artist: x.g || 'Soluble(s)', album: 'Soluble(s), le podcast des solutions',
          artwork: x.img ? [{src: x.img, sizes: '1500x1500'}] : []});
        navigator.mediaSession.setActionHandler('seekbackward', () => pl.querySelector('[data-d="-15"]').click());
        navigator.mediaSession.setActionHandler('seekforward', () => pl.querySelector('[data-d="30"]').click());
      } catch (_) {}
    }
    pl.classList.add('wait');
    audio.play().catch(() => pl.classList.remove('wait')); // si le navigateur refuse, le grand bouton reste là
  }
  function majEcoute() {
    const on = audio && !audio.ended && !(scale === 'po' && !openId); // sur l'onglet Podcast, le lecteur est déjà en tête de la grille
    listenBtn.hidden = !on;
    if (on) listenBtn.textContent = (audio.paused ? '❚❚ ' : '♪ ') + (audioEp.n ? 'Ép. ' + audioEp.n : 'Épisode') + (audio.paused ? ' en pause' : ' en écoute');
  }
  listenBtn.addEventListener('click', () => ouvrirEpisodes(audioEp && audioEp.id));
  $('openEps').addEventListener('click', ev => { ev.preventDefault(); closeSheet(); ouvrirEpisodes(); });

  /* ---------- gestes : glisser vers le haut ou la gauche = suivant, vers le bas ou la droite = précédent ---------- */
  let g0 = null;
  const stage = document.querySelector('.stage');
  const bar = $('timer');
  function holdStart() {
    if (!playing || openId) return;
    held = true; remaining = Math.max(300, due - Date.now()); clearTimeout(timer);
    bar.style.animationPlayState = 'paused'; card.classList.add('held');
  }
  function holdEnd() {
    clearTimeout(holdT);
    if (!held) return false;
    held = false; bar.style.animationPlayState = 'running'; card.classList.remove('held');
    if (playing) schedule(remaining);
    return true;
  }
  stage.addEventListener('pointerdown', e => {
    g0 = e.pointerType !== 'mouse' ? {x: e.clientX, y: e.clientY, t: Date.now()} : null;
    clearTimeout(holdT); holdT = setTimeout(holdStart, 220); // pouce posé = pause, relâché = reprise
  });
  stage.addEventListener('pointermove', e => {
    if (g0 && Math.hypot(e.clientX - g0.x, e.clientY - g0.y) > 12) clearTimeout(holdT); // c'est un glissement, pas un appui
  });
  stage.addEventListener('pointerleave', () => holdEnd());
  stage.addEventListener('contextmenu', e => e.preventDefault());
  stage.addEventListener('pointerup', e => {
    const wasHold = holdEnd();
    if (!g0 || openId || scale === 'po') { g0 = null; return; } // onglet Podcast : on fait défiler la grille
    const dx = e.clientX - g0.x, dy = e.clientY - g0.y, dt = Date.now() - g0.t; g0 = null;
    if ((wasHold && Math.max(Math.abs(dx), Math.abs(dy)) < 45) || dt > 1500 || Math.max(Math.abs(dx), Math.abs(dy)) < 45) return;
    const fwd = Math.abs(dy) > Math.abs(dx) ? dy < 0 : dx < 0;
    if (fwd) tick(); else back();
    if (playing) play();
  });
  stage.addEventListener('pointercancel', () => { g0 = null; holdEnd(); });
  $('shotDl').addEventListener('click', async ev => {
    // Dans l'aperçu claude.ai, le téléchargement passe par le visualiseur ; sur csoluble.media, le lien suffit.
    if (!(window.claude && typeof window.claude.use === 'function') || !lastBlob) return;
    ev.preventDefault();
    const a = ev.currentTarget;
    try {
      const dl = await window.claude.use('downloads');
      if (!dl) { a.textContent = 'Appui long sur l\'image'; return; }
      await dl.save({filename: lastName, data: lastBlob});
    } catch (err) { if (err && err.code !== 'declined') a.textContent = 'Appui long sur l\'image'; }
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) clearTimeout(timer); else if (playing && !openId) play(); });

  // ---- Mesure d'audience : Google Analytics, uniquement sur direct.csoluble.media et uniquement après accord
  const GA_ID = 'G-NLVSGVWT9X'; // « ID de mesure » de la propriété Google Analytics de csoluble.media
  const GA_HOST = 'direct.csoluble.media', CHOIX_DUREE = 182 * 864e5; // choix gardé 6 mois, comme le recommande la CNIL
  function lireChoix() { try { const c = JSON.parse(localStorage.getItem('mesure') || 'null'); return c && Date.now() - c.t < CHOIX_DUREE ? c.v : null; } catch (_) { return null; } }
  function ecrireChoix(v) { try { localStorage.setItem('mesure', JSON.stringify({v, t: Date.now()})); } catch (_) {} }
  let gaCharge = false;
  function chargerGA() {
    if (gaCharge || !/^G-[A-Z0-9]{4,16}$/.test(GA_ID)) return;
    gaCharge = true;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('js', new Date());
    window.gtag('config', GA_ID);
    const s = document.createElement('script'); s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA_ID);
    document.head.appendChild(s);
  }
  const mesureActive = GA_ID && location.hostname === GA_HOST;
  if (!mesureActive) $('consentReset').hidden = true; // pas de mesure ici (aperçu, adresse github.io) : rien à gérer
  if (mesureActive) {
    const c = lireChoix();
    if (c === 'oui') chargerGA(); else if (c === null) $('consent').hidden = false;
  }
  $('consentYes').addEventListener('click', () => { ecrireChoix('oui'); $('consent').hidden = true; chargerGA(); });
  $('consentNo').addEventListener('click', () => { ecrireChoix('non'); $('consent').hidden = true; });
  $('consentReset').addEventListener('click', ev => {
    ev.preventDefault();
    try { localStorage.removeItem('mesure'); } catch (_) {}
    if (gaCharge) { // retrait de l'accord : on efface les cookies Google et on recharge sans mesure
      document.cookie.split(';').map(c => c.split('=')[0].trim()).filter(n => /^_ga/.test(n)).forEach(n => {
        for (const d of ['', '; domain=.csoluble.media', '; domain=' + location.hostname]) document.cookie = n + '=; Max-Age=0; path=/' + d;
      });
      location.reload(); return;
    }
    if (mesureActive) { closeSheet(); $('consent').hidden = false; }
  });

  (async () => {
    try {
      const [g, d] = await Promise.all([load('geo.json', 3_000_000), load('data.json', 2_000_000)]);
      if (g && !g.po) g.po = g.fr; // l'onglet Podcast reprend le fond de carte France
      if (!g || !SCALES.every(s => g[s] && Array.isArray(g[s].shapes))) throw new Error('geo');
      GEO = g; DATA = clean(d); generated = DATA.generated; freshness();
      const wanted = /^#[0-9a-f]{8}$/.test(location.hash) ? DATA.events.find(e => e.id === location.hash.slice(1)) : null;
      if (wanted && wanted.s === 'po') { setScale('po'); const x = episodeDe(wanted.u); if (x) ouvrirEpisodes(x.id); }
      else if (wanted) { // lien partagé : on ouvre directement sur ce signal
        scale = wanted.s;
        document.querySelectorAll('.tabs button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.s === scale)));
        drawMap(); renderThemes(); queue = buildQueue().filter(e => e !== wanted); pause(); show(wanted);
      } else setScale('fr');
      setInterval(refresh, REFRESH_MS);
      if (matchMedia('(pointer: coarse)').matches) {
        const f = $('fresh'), keep = f.textContent;
        f.textContent = 'Glissez vers le haut pour le fait suivant';
        setTimeout(() => { f.textContent = keep; }, 4000);
      }
    } catch (_) {
      $('fresh').textContent = 'Les données ne sont pas disponibles pour le moment.';
    }
  })();
})();
