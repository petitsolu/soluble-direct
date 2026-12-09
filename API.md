# Les API de « En direct de la transition »

État au 9 décembre 2026.

Légende :
- **Branchée** : utilisée par la page et testée avec de vraies données.
- **Codée** : le code existe dans `build/build.py`, mais il n'a pas pu être testé depuis l'environnement de Claude. Le test se fera au premier lancement sur GitHub.
- **À brancher** : source repérée et documentée, pas encore codée.
- **LO 2.0** : Licence Ouverte Etalab, réutilisation libre avec citation de la source.
- **Rythme** : la fréquence réelle de mise à jour, celle qui dit si un signal « en direct » est honnête.

## 1. Branchées et testées (13 sources)

| Thème | Source | Ce que ça donne | Rythme | Clé | Licence |
|---|---|---|---|---|---|
| Énergie | RTE éCO2mix national (ODRÉ) | Mix, CO₂ par kWh, exports, pic solaire | 15 min | non | LO 2.0 |
| Énergie | RTE éCO2mix régional (ODRÉ) | Soleil, vent, eau, batteries, imports, fossiles, par région | 15 min | non | LO 2.0 |
| Énergie | RTE part des EnR et intensité CO₂ (ODRÉ) | Part renouvelable de l'électricité consommée | heure | non | LO 2.0 |
| Énergie | Registre national des installations (ODRÉ) | Centrales, parcs et batteries mis en service, par commune | trimestre | non | LO 2.0 |
| Eau | Hub'Eau Hydrométrie | Débit de 25 grandes rivières face à la médiane 2014-2025 de la même période | 5 à 60 min | non | LO 2.0 |
| Eau | Hub'Eau Piézométrie | Niveau de 81 nappes (une par département) face aux mêmes semaines de 2014 à 2025 | heure | non | LO 2.0 |
| Énergie | Biométhane, points d'injection (ODRÉ) | 878 méthaniseurs raccordés, et ceux des 12 derniers mois sur la carte | mois | non | LO 2.0 |
| Réemploi | ADEME, acteurs de l'économie circulaire | Réparateurs labellisés bonus réparation, structures ESS, par département | annuaire tenu à jour | non | LO 2.0 |
| Logement | ADEME, DPE logements existants | Part de A/B et de passoires F/G sur 30 jours, France et départements | semaine | non | LO 2.0 |
| Podcast | Soluble(s), csoluble.media/data/episodes.csv | Onglet Podcast (60 derniers épisodes : question, action concrète, lien d'écoute), parité des invités, et lien « Pour aller plus loin » sur chaque signal d'un thème couvert | 6 h | non | contenu Soluble(s) |
| Territoires | ADEME, Territoires & Climat (PCAET v2) | 353 plans climat en application, 35,3 millions d'habitants couverts, 72 en préparation | registre mis à jour en continu | non | LO 2.0 |
| Europe et Monde | Our World in Data, énergie (Ember) | Part du solaire, du vent, du charbon et des fossiles par pays | année | non | CC BY 4.0 |
| Europe et Monde | Our World in Data, CO₂ (Global Carbon Project) | Émissions par pays depuis 1990 | année | non | CC BY 4.0 |

Fonds de carte (fichiers, pas des API) : france-geojson (IGN, Licence Ouverte) et Natural Earth via world-atlas (domaine public).

## 2. Codées, à tester sur GitHub (23 sources)

| Thème | Source | Ce que ça donne | Rythme | Clé | Licence |
|---|---|---|---|---|---|
| Vivant | GBIF, observations naturalistes | Espèces observées cette semaine. Position floutée à 10 km, espèces menacées exclues, licences « non commerciales » exclues | jour | non | CC0 ou CC BY 4.0, jeu par jeu |
| Mobilité | SNCF, émissions CO₂e par liaison | Train face à l'avion et à la voiture | ponctuel | non | **à confirmer** sur ressources.data.sncf.com |
| Mobilité | SNCF et AQST, régularité mensuelle TGV | Part des TGV à l'heure le mois dernier | mois | non | **à confirmer** (ODbL probable) |
| Europe en direct | Energy-Charts (Fraunhofer ISE), `/signal` | Part renouvelable de l'électricité, pays par pays, en ce moment | 15 min (appelé au plus une fois par heure) | non | CC BY 4.0, citation obligatoire |
| Climat | NOAA, CO₂ quotidien à Mauna Loa | Concentration de CO₂ dans l'air et hausse sur un an | jour | non | domaine public |
| Climat | Copernicus C3S, Climate Pulse (ERA5) | Température moyenne de l'air et des océans de la planète, écart au préindustriel | jour (2 jours de décalage) | non | licence Copernicus, citation obligatoire |
| Climat | NSIDC, Sea Ice Index v4 (pour la NOAA) | Étendue de la banquise arctique et antarctique face à la médiane 1981-2010 | jour | non | données publiques, citation demandée |
| Climat | NASA GISS, GISTEMP v4 | Température mondiale du dernier mois, écart à 1951-1980 | mois | non | domaine public, citation demandée |
| Climat | Copernicus EMS, EFFIS et GWIS (`statistics/v2/gwis`) | Hectares brûlés depuis le 1er janvier par pays européen et dans le monde, face à la moyenne | semaine | non | © Union européenne, réutilisation avec citation |
| Eau | VigiEau, zones et arrêtés en vigueur (GeoJSON) | Départements sous restriction d'eau et niveau le plus grave | jour | non | LO 2.0 |
| Territoires | Cerema, consommation d'espaces NAF 2011-2025 (`conso_com.csv`, 31 Mo) | Hectares urbanisés par an, rythme depuis 2021 face à 2011-2020, départements qui freinent le plus et le moins | année (cache 30 jours) | non | LO 2.0 |
| Climat | Géorisques, base GASPAR (`gaspar.zip`, fichier catnat) | Reconnaissances de catastrophe naturelle depuis le 1er janvier face à la moyenne sur 10 ans, communes et départements des 3 derniers mois | semaine | non | LO 2.0 |
| Mobilité | Linéaire cyclable (Géovélo, tableau de bord des mobilités durables) | Km cyclables pour 1 000 habitants, km de pistes et voies vertes gagnés en un an, départements | année | non | ODbL (OpenStreetMap). Chiffres nationaux 2024-2026 vérifiés à la main |
| Vivant | OFB, Atlas de la biodiversité communale (fichier TACCT) | Communes couvertes, atlas terminés, atlas lancés ces deux dernières années sur la carte | année | non | LO 2.0 |
| Violences | SSMSI, base régionale de la délinquance enregistrée | Victimes de violences physiques intrafamiliales et de violences sexuelles, France entière, évolution sur un an | année (juillet) | non | LO 2.0. Chiffres 2024-2025 vérifiés à la main |
| Attention du public | Wikimedia, statistiques de consultation | Lectures quotidiennes de « Réchauffement climatique », « Biodiversité », « Transition énergétique » et « Climate change » face à la médiane de deux mois | jour | non | CC0 |
| Mobilité | Base nationale consolidée IRVE (transport.data.gouv.fr, fichier statique de plus de 150 Mo lu en flux) | Points de recharge ouverts au public, dont rapides (150 kW et plus), mis en service sur 12 mois et 30 jours, départements | nuit (cache 7 jours) | non | Licence Ouverte 2.0 (à confirmer) |
| Mobilité | SDES via tableau de bord des mobilités durables (voitures neuves par énergie, parc par carburant) | Part de voitures neuves 100 % électriques (20,4 % en 2025), part du parc (3,6 % au 1er janvier 2026), départements | année | non | ODbL. Chiffres nationaux vérifiés à la main |
| Europe et Monde | AIE, Global EV Outlook (via Our World in Data) | Part des voitures neuves électriques (batterie et hybrides rechargeables) par pays, UE et monde | année | non | CC BY 4.0 |
| Égalité | Répertoire national des élus (maires, députés, sénateurs) | Part de femmes, France et départements (maires). Aucun nom affiché | trimestre | non | LO 2.0. Chiffres nationaux vérifiés à la main : 23 % de maires, 38 % de députées, 39 % de sénatrices |
| Égalité, Europe et Monde | Banque mondiale, femmes au Parlement (d'après l'UIP), `SG.GEN.PARL.ZS` | Part des sièges occupés par des femmes, pays et monde | année | non | CC BY 4.0 |
| Alimentation | Agence Bio, surfaces certifiées par département 2008-2025 | Surfaces bio, fermes bio, entrées en conversion face à l'année record, départements | année | non | LO 2.0 |
| Faits annuels | IGN (puits de carbone forestier), DIHAL (places d'hébergement pour femmes victimes de violences) | Chiffres saisis à la main, à mettre à jour une fois par an | année | non | LO 2.0 / information publique |

## 3. Manquantes, à brancher

### France

| Thème | Source | Ce que ça donnerait | Rythme | Clé | Licence |
|---|---|---|---|---|---|
| Vivant | OpenObs (INPN, PatriNat) | Observations françaises, espèces sensibles déjà floutées | jour | non | données ouvertes du SINP |
| Solidarité | DILA, annonces du JOAFE | Créations d'associations, avec leur objet et leur commune | semaine | non | LO 2.0 — **pas d'API nationale simple** : archives XML de la DILA à traiter (le jeu data.gouv « Associations - Journal officiel » ne couvre qu'une commune) |
| Solidarité | API Recherche d'entreprises | Structures de l'ESS et dates de création | jour | non | LO 2.0 |
| Mobilité | SNCF temps réel (GTFS-RT, via transport.data.gouv.fr) | Nombre de trains qui roulent en ce moment | minute | non | ODbL (à vérifier) |
| Mobilité | Registre de preuve de covoiturage | Trajets de covoiturage du quotidien, par commune | mois | non | LO 2.0 |
| Mobilité | GBFS vélos en libre-service (transport.data.gouv.fr) | Vélos disponibles, station par station | minute | non | selon le réseau |
| Énergie | RTE éCO2mix métropoles (ODRÉ) | Consommation de 20 métropoles | 15 min | non | LO 2.0 |
| Alimentation | Agence Bio, annuaire des opérateurs | Fermes et entreprises engagées en bio, avec leur date d'engagement | jour | non | à vérifier |
| Alimentation | ma cantine (Egalim) | Part de bio dans les cantines | année | non | LO 2.0 (à vérifier) |
| Climat | Météo-France, données publiques | Températures, écarts aux normales, records | heure | oui, compte gratuit | LO 2.0 |

### Europe

| Thème | Source | Ce que ça donnerait | Rythme | Clé | Licence |
|---|---|---|---|---|---|
| Énergie | ENTSO-E Transparency | Production et consommation officielles des réseaux | 15 min | oui, gratuite | conditions à relire |

### Monde

À creuser plus tard : Copernicus Marine (vagues de chaleur marines, compte gratuit) ; images Sentinel de l'ESA (compte gratuit, pour des visuels plutôt que pour la carte).

| Thème | Source | Ce que ça donnerait | Rythme | Clé | Licence |
|---|---|---|---|---|---|
| Forêts | Global Forest Watch, alertes intégrées | Déforestation détectée par satellite sous les tropiques | jour | oui, gratuite | CC BY 4.0 |
| Feux | NASA FIRMS | Feux actifs détectés par satellite | quelques heures | oui, gratuite | données NASA ouvertes |
| Air | Open-Meteo Air Quality (Copernicus) | Qualité de l'air partout | heure | non | CC BY 4.0, usage non commercial |
| Énergie | Ember API | Données électriques mensuelles, plus fraîches qu'OWID | mois | oui, gratuite | CC BY 4.0 (à confirmer) |

### Repérées le 9 décembre, non retenues pour l'instant

- **Index Egapro (égalité professionnelle)** : fichier Excel de 24 Mo, LO 2.0. À brancher plus tard (lecture d'Excel à écrire) ; l'index doit évoluer avec la directive européenne sur la transparence salariale.
- **Agence Bio, annuaire des opérateurs (API)** : permettrait de montrer les fermes qui s'engagent en bio, mois par mois. Hôte non joignable depuis Claude, licence à vérifier.

- **ONF** : surtout des cartes fixes (forêts publiques, réserves), désormais sur geo-onf.opendata.arcgis.com, licence parfois non précisée. Sa base naturaliste est couverte par GBIF.
- **Violences par département ou par commune (SSMSI)** : disponibles, mais écartées volontairement. Une carte stigmatiserait des territoires, alors que les écarts reflètent aussi l'accès au dépôt de plainte.
- **Maisons des femmes, lieux d'écoute** : pas de fichier national ouvert repéré. À creuser pour montrer les solutions sur la carte.
- **Wikipédia, modifications en direct (EventStreams)** : possible, mais difficile à rendre lisible et éthique (pseudonymes des contributeurs).
- **iNaturalist** : beaucoup d'observations sous licence non commerciale, GBIF suffit.

## 4. Écartées

- **Electricity Maps** : l'accès gratuit semble réservé à un usage personnel.
- **API Sirene de l'Insee** : elle demande un compte, et l'API Recherche d'entreprises suffit.
- **Retards de trains affichés un par un** : jugés injustes et fragiles éditorialement. On garde la régularité mensuelle officielle.
- **Netlify** comme hébergeur : 20 mises à jour par mois seulement en offre gratuite (voir le README).
