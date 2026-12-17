# En direct de la transition

**[direct.csoluble.media](https://direct.csoluble.media)** · une carte de Soluble(s), le podcast des solutions

Toutes les cinq secondes, un fait vérifiable sur la transition écologique et sociale s'allume sur une carte, à l'échelle de la France, de l'Europe ou du monde. En vert, ce qui avance. En rouge, ce qui reste à faire. En blanc, un constat. Chaque fait porte sa source et sa date. Les données sont mises à jour toutes les 15 minutes, à partir de données publiques ouvertes.

## Ce qu'on y trouve

- **Énergie** : production d'électricité et part des renouvelables en temps réel, signal Écowatt, prévisions solaires et éoliennes du lendemain, CO₂ par kWh, centrales solaires, parcs éoliens et batteries mis en service, méthaniseurs.
- **Eau** : débit des grandes rivières et niveau des nappes, comparés à la même période des années précédentes ; restrictions d'eau en vigueur ; vigilance crues ; petits cours d'eau à sec (observatoire des étiages de l'OFB) ; qualité de l'eau du robinet (pesticides, nitrates, PFAS).
- **Air** : indice de la qualité de l'air du jour dans les communes, avec le polluant en cause ; risque pollinique en saison.
- **Climat** : vigilance météo, températures des grandes villes comparées aux normales, risque d'avalanche, températures de l'air et des océans, El Niño, banquise, CO₂ atmosphérique, surfaces brûlées, puits de carbone des forêts.
- **Territoires, logement, réemploi, vivant, mobilité, alimentation, égalité, société** : sols artificialisés, plans climat, diagnostics de performance énergétique, réparateurs, atlas de la biodiversité, perte de forêts tropicales, pistes cyclables, compteurs vélo de Paris, covoiturage, voitures électriques et bornes de recharge, agriculture bio, ventes de pesticides, cantines, part des femmes parmi les élus, index d'égalité professionnelle…
- **Podcast** : les épisodes de Soluble(s), du plus récent au plus ancien, à écouter sur place ou sur votre plateforme.

Chaque fait peut être partagé en image (la source et la date restent toujours incrustées) ou par lien direct.

Chaque soir, **[le récap du jour](https://direct.csoluble.media/jour/)** rassemble quelques chiffres, autant de rouge que de vert, avec une archive par jour et un [flux RSS](https://direct.csoluble.media/jour/rss.xml).

## Lire et réutiliser les données

| Format | Adresse |
|---|---|
| Version texte accessible | [direct.csoluble.media/etat.html](https://direct.csoluble.media/etat.html) |
| Une page par thème | par exemple [/energie/](https://direct.csoluble.media/energie/), [/eau/](https://direct.csoluble.media/eau/), [/climat/](https://direct.csoluble.media/climat/) |
| Markdown | [direct.csoluble.media/etat.md](https://direct.csoluble.media/etat.md) |
| JSON | [direct.csoluble.media/data.json](https://direct.csoluble.media/data.json) |
| Pour les IA | [direct.csoluble.media/llms.txt](https://direct.csoluble.media/llms.txt) |

Chaque fait garde la licence de sa source d'origine (voir plus bas). Pour citer : « Soluble(s), En direct de la transition, d'après [source], [date] ».

## Règles éditoriales

- Chaque fait vient d'une donnée publique, avec sa source et sa date, sans retouche.
- On montre le rouge autant que le vert.
- Un chiffre trop long ou invraisemblable n'est jamais tronqué : le fait est écarté. Une source dont les chiffres sont manifestement incomplets est retirée plutôt qu'affichée.
- Les comparaisons se font avec un repère (même période des années précédentes, moyenne décennale), jamais un chiffre brut isolé.
- Espèces : les espèces menacées ne sont jamais montrées, les observations sont floutées (10 km, 50 km pour les groupes sensibles).
- Violences : chiffres nationaux uniquement, numéros d'aide en tête de chaque fiche.
- Aucun nom de personne, aucune adresse.
- Les liens vers les épisodes de Soluble(s) sont choisis à la main, seulement quand un épisode traite précisément du sujet.
- Pas de défilement sans fin : la carte s'arrête après un tour complet.

## Données personnelles

Aucun cookie sans votre accord ou votre geste. La mesure d'audience (Google Analytics) ne se charge qu'après « Accepter », et le refus est aussi simple que l'accord. L'écoute d'un épisode passe par Acast, l'hébergeur du podcast, seulement quand vous appuyez sur « Écouter ici ». Détails dans les [mentions légales](https://direct.csoluble.media/mentions.html).

## Comment c'est fait

Une page statique, sans serveur : toutes les 15 minutes, un script Python (bibliothèque standard, plus Pillow, version figée et vérifiée par empreinte, pour dessiner l'image de partage du chiffre du jour) interroge les sources publiques, vérifie chaque valeur et publie le résultat sur GitHub Pages. Le navigateur du visiteur ne contacte que ce site. Chaque source est indépendante : si l'une est en panne, les autres s'affichent, et la raison est notée dans `data.json`.

Sécurité : politique de sécurité du contenu stricte, données insérées comme du texte, liens filtrés, actions GitHub épinglées par empreinte, workflow en lecture seule. Aucune clé dans le code : les rares clés d'accès gratuites (RTE, Global Forest Watch, Météo-France) sont rangées dans les secrets chiffrés de GitHub.

```
.github/workflows/   la mise à jour toutes les 15 minutes
build/build.py       la récolte et la vérification des données
build/lookup.json    coordonnées des régions, départements, communes et pays
site/                la page publiée
tests/               tests des sources sur fichiers d'exemple
```

## Sources et licences

| Source | Licence |
|---|---|
| RTE éCO2mix, registre national des installations, biométhane (ODRÉ) | Licence Ouverte 2.0 |
| Hub'Eau (hydrométrie, piézométrie), VigiEau, ADEME (DPE, économie circulaire, plans climat) | Licence Ouverte 2.0 |
| Cerema (sols), Géorisques, OFB (atlas de la biodiversité), SSMSI, IGN, répertoire national des élus, Agence Bio | Licence Ouverte 2.0 |
| Base nationale consolidée des points de recharge (IRVE) | Licence Ouverte 2.0 |
| Vigicrues (vigilance crues), ma cantine (objectifs EGalim) | Licence Ouverte 2.0 |
| Hub'Eau, ventes de pesticides (BNVD) et observatoire des étiages Onde (OFB) | Licence Ouverte 2.0 |
| Indices ATMO de la qualité de l'air et pollen (Atmo France et observatoires régionaux) | ODbL |
| Registre de preuve de covoiturage (via le tableau de bord des mobilités durables) | ODbL |
| Index de l'égalité professionnelle (Egapro, ministère du Travail) | données publiques |
| Ember, données mensuelles sur l'électricité | CC BY 4.0 |
| RTE, Écowatt et prévisions de production | données publiques RTE, réutilisation libre avec mention de la source |
| SDES, tableau de bord des mobilités durables (voitures, vélo) | ODbL (vélo : © contributeurs OpenStreetMap) |
| Ville de Paris, comptage vélo (compteurs permanents, 13 mois glissants) | ODbL |
| Contrôle sanitaire de l'eau potable (ARS, via Hub'Eau) | Licence Ouverte 2.0 |
| Météo-France : vigilance météorologique, observations des stations, fiches climatologiques 1991-2020, bulletins d'estimation du risque d'avalanche | Licence Ouverte 2.0 |
| Energy-Charts (Fraunhofer ISE) | CC BY 4.0 |
| Our World in Data (Ember, Global Carbon Project, AIE) | CC BY 4.0 |
| Banque mondiale | CC BY 4.0 |
| Copernicus (Climate Pulse, dont El Niño) | CC BY 4.0, C3S / ECMWF |
| Copernicus (EFFIS, feux de forêt) | licence Copernicus, © Union européenne |
| Global Forest Watch, alertes de perte de forêt (UMD/GLAD, WUR) | CC BY 4.0 |
| NOAA (CO₂ Mauna Loa), NASA GISTEMP, NSIDC | données publiques |
| GBIF | CC0 ou CC BY 4.0 selon le jeu de données |
| Wikimedia, statistiques de consultation | CC0 |
| Fonds de carte : IGN (via france-geojson), Natural Earth | Licence Ouverte, domaine public |
| Police Archivo | SIL Open Font License 1.1 |

## Une erreur, une idée ?

Un fait vous semble faux, ou vous connaissez une donnée publique à ajouter ? Écrivez à podcast [at] csoluble.media, objet « En direct ». Chaque signalement est vérifié.

Publié par [Soluble(s)](https://csoluble.media/), La reliance company. Directeur de la publication : Simon Icard.
