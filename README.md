# En direct de la transition, par Soluble(s)

Une page d'un seul écran. Toutes les cinq secondes, un fait vérifiable sur la transition s'allume sur une carte, à l'échelle de la France, de l'Europe ou du monde. Les données sont rafraîchies toutes les 15 minutes, gratuitement, sans serveur à gérer.

## Comment ça marche

```
GitHub Actions (toutes les 15 min)
  └─ build/build.py interroge RTE, le registre des installations, Our World in Data
       └─ écrit site/data.json
            └─ GitHub Pages publie le dossier site/ sur direct.csoluble.media
```

Le visiteur ne contacte que direct.csoluble.media. Aucune API tierce n'est appelée depuis son navigateur, il n'y a ni cookie ni traceur, et les polices sont hébergées sur place.

## Mise en ligne, pas à pas

Sur votre ordinateur, tout est prêt dans `D:\Claude-Cowork\En direct de la transition\site-a-deposer`. Prévoir 45 minutes, sur ordinateur (pas sur téléphone).

### 1. Créer le compte et le dépôt GitHub
1. Allez sur **github.com** et créez un compte gratuit si vous n'en avez pas (bouton **Sign up**). Notez votre nom d'utilisateur : il sert plus bas, noté `VOTRE-COMPTE`.
2. En haut à droite, cliquez sur **+**, puis **New repository**.
3. **Repository name** : `soluble-direct`. Cochez **Public** (c'est ce qui rend tout gratuit). Ne cochez rien d'autre. Cliquez sur **Create repository**.

### 2. Déposer les fichiers
1. Sur la page du dépôt vide, cliquez sur le lien **uploading an existing file**.
2. Ouvrez le dossier `site-a-deposer` dans l'Explorateur Windows, sélectionnez **tout son contenu** (Ctrl + A) **sauf le dossier `A-COLLER`**, et glissez-le dans la fenêtre GitHub. Les sous-dossiers (`site`, `build`, `tests`) sont gardés.
3. Attendez que la liste des fichiers s'affiche, puis cliquez sur le bouton vert **Commit changes**.

### 3. Choisir la publication par GitHub Actions
1. Dans le dépôt, onglet **Settings** (roue dentée), puis dans la colonne de gauche **Pages**.
2. Sous **Build and deployment > Source**, choisissez **GitHub Actions**. Rien à enregistrer : c'est pris en compte tout de suite.

### 4. Ajouter l'horloge des 15 minutes
Windows et GitHub cachent les dossiers dont le nom commence par un point : on crée donc ce fichier directement sur GitHub.
1. Revenez sur la page d'accueil du dépôt (onglet **Code**). Cliquez sur **Add file > Create new file**.
2. Dans la case du nom, tapez exactement : `.github/workflows/mise-a-jour.yml` (les barres `/` créent les dossiers toutes seules).
3. Ouvrez `A-COLLER\mise-a-jour.yml` avec le Bloc-notes, copiez tout (Ctrl + A, Ctrl + C), collez dans la grande zone de GitHub (Ctrl + V).
4. Cliquez sur **Commit changes...** puis encore **Commit changes**.
5. Ouvrez l'onglet **Actions** : une tâche « Mise à jour des données » démarre (rond jaune). Le premier passage prend jusqu'à 15 minutes. Quand le rond devient vert, la carte est en ligne sur `https://VOTRE-COMPTE.github.io/soluble-direct/`. Un rond rouge ? Cliquez dessus et envoyez une capture à Claude.

### 5. Brancher direct.csoluble.media chez IONOS, sans rien casser
Ce qui ne bougera pas : votre site WordPress, vos e-mails et tous les enregistrements existants. On **ajoute** seulement deux lignes ; on n'en **modifie** ni n'en **supprime** aucune.

**Avant de commencer** : chez IONOS, ouvrez **Domaines & SSL**, cliquez sur `csoluble.media`, puis sur l'onglet **DNS**. Faites une capture d'écran de la liste : c'est votre sauvegarde.

**a. Prouver à GitHub que le domaine est à vous** (cela empêche quiconque de publier sur votre domaine)
1. Sur GitHub, cliquez sur votre photo en haut à droite, puis **Settings**. Dans la colonne de gauche : **Pages**. Cliquez sur **Add a domain**, tapez `csoluble.media`, puis **Add domain**.
2. GitHub affiche un nom d'hôte qui commence par `_github-pages-challenge-` et une valeur (une suite de lettres et de chiffres). Laissez cette page ouverte.
3. Chez IONOS, onglet **DNS** de `csoluble.media` : **Ajouter un enregistrement**, type **TXT**.
   - **Nom d'hôte** : `_github-pages-challenge-VOTRE-COMPTE` (copiez-le depuis GitHub, sans `.csoluble.media` à la fin : IONOS l'ajoute tout seul).
   - **Valeur** : la valeur copiée depuis GitHub.
   - Laissez la durée (TTL) par défaut, puis **Enregistrer**.
4. Attendez 10 à 30 minutes, revenez sur GitHub et cliquez sur **Verify**. Si ce n'est pas encore bon, réessayez plus tard (jusqu'à 24 heures). Ne supprimez jamais ce TXT.

**b. Déclarer le sous-domaine dans le dépôt**
1. Dépôt `soluble-direct` > **Settings** > **Pages** > **Custom domain** : tapez `direct.csoluble.media`, puis **Save**. GitHub affichera une erreur DNS tant que l'étape c n'est pas faite : c'est normal.

**c. Créer le sous-domaine chez IONOS**
1. Toujours dans l'onglet **DNS** de `csoluble.media` : **Ajouter un enregistrement**, type **CNAME**.
   - **Nom d'hôte** : `direct`
   - **Pointe vers** : `VOTRE-COMPTE.github.io` (sans `https://`, sans `/soluble-direct`).
   - TTL par défaut, puis **Enregistrer**.
2. Si IONOS refuse parce qu'un enregistrement `direct` existe déjà, **arrêtez-vous** et envoyez une capture à Claude : rien n'est cassé.

**d. Activer le cadenas HTTPS**
1. Après 15 minutes à quelques heures, la page **Settings > Pages** du dépôt affiche « DNS check successful ».
2. Cochez **Enforce HTTPS**. Le certificat peut mettre jusqu'à 24 heures à arriver.
3. Ouvrez `https://direct.csoluble.media` : la carte est en ligne.

**En cas de problème** : supprimez simplement l'enregistrement CNAME `direct` chez IONOS. Le reste de votre domaine n'a jamais dépendu de lui.

### 6. La relier au site
- **Recommandé** : un lien dans le menu, ou un bouton sur la page d'accueil vers `https://direct.csoluble.media`. Sur téléphone, la page plein écran est la meilleure expérience.
- **Possible** : l'intégrer dans une page WordPress avec un bloc HTML personnalisé :
  ```html
  <iframe src="https://direct.csoluble.media" title="En direct de la transition" style="width:100%;height:720px;border:0" loading="lazy"></iframe>
  ```

## Ce qui est gratuit, et jusqu'où

| Service | Limite qui compte ici |
|---|---|
| GitHub Actions | Gratuit et sans quota de minutes pour un dépôt public. Les tâches planifiées peuvent partir avec quelques minutes de retard aux heures chargées. |
| GitHub Pages | Limite souple de 100 Go de bande passante par mois. La limite de 10 publications par heure ne s'applique pas quand on publie par un workflow Actions, ce qui est le cas ici. Interdit comme hébergement d'un site marchand. |
| Netlify (écarté) | 300 crédits par mois en offre gratuite, et chaque mise en production en coûte 15 : soit 20 mises à jour par mois, pas 2 900. |

Un garde-fou est à connaître. Sur un dépôt public, GitHub met en sommeil les tâches planifiées après 60 jours sans activité. Le workflow se réactive lui-même le 1er de chaque mois, sans commit. Si la page cesse malgré tout de se mettre à jour, ouvrez **Actions**, puis **Enable workflow**.

## Thèmes et partage

- **Onglets** : France, Europe, Monde et Podcast (les épisodes de Soluble(s), avec la question posée, une action concrète et un lien d'écoute). Sur les autres onglets, chaque signal d'un thème couvert propose « Pour aller plus loin » vers un épisode récent.
- **Thèmes** : Énergie, Eau, Climat, Territoires, Logement, Réemploi, Vivant, Mobilité, Alimentation, Égalité, Violences, Société (la rangée n'affiche que ceux qui ont des signaux).
- **Trois couleurs** : vert « Ça avance », rouge « Reste à faire », blanc « Constat ».
- **Partager** : le bouton crée une image carrée 1500 × 1500 à la charte Soluble(s), avec la source et la date toujours incrustées. Sur téléphone, il ouvre le partage natif (Instagram, WhatsApp, LinkedIn…). Sinon, il affiche l'image avec trois boutons : copier le texte, copier le lien, télécharger.
- **Lien direct** : chaque signal a un identifiant. `direct.csoluble.media/#3486ab5c` ouvre la page sur ce signal précis.

## Règles éthiques appliquées dans le code

Chaque règle ci-dessous est appliquée par le code (fichier et fonction entre parenthèses), pas seulement promise.

- **Source et date partout** : chaque fiche et chaque image partagée portent la source et la date de la donnée (`add()` refuse un signal sans source ; `renderImage()` les incruste).
- **Jamais un chiffre coupé** : si un chiffre est trop long pour la fiche, le signal est écarté plutôt que tronqué ; un pourcentage invraisemblable aussi. Les textes trop longs sont raccourcis au dernier mot entier, avec « … » (`add()`, `coupe()`).
- **Espèces** : les espèces menacées, quasi menacées ou mal connues de la liste rouge UICN (CR, EN, VU, NT, DD) ne sont jamais affichées. Les positions sont arrondies à environ 10 km, et à environ 50 km pour les oiseaux, reptiles, amphibiens et orchidées, souvent visés par le braconnage ou le dérangement. Les licences « non commerciales » sont écartées (`vivant()`).
- **Violences** : chiffres nationaux uniquement, aucune carte par territoire. Chaque fiche commence par les numéros d'aide (3919, 119) et d'urgence (17), et rappelle que la hausse reflète aussi davantage de plaintes (`violences()`).
- **Élus** : seulement des parts de femmes ; aucun nom ni date de naissance, même si le fichier source les contient (`elues()`).
- **Logement** : uniquement des agrégats (France, département), aucune adresse. Le biais de l'échantillon est rappelé (`logement()`).
- **Comparaisons honnêtes** : rivières et nappes comparées à la même période de 2014-2025, jamais un chiffre brut sans repère ; vélo signalé comme source participative ; voitures électriques en Europe et dans le monde signalées comme incluant les hybrides rechargeables.
- **Départements mis en avant** : ceux qui bougent le plus, dans un sens comme dans l'autre, sans rang affiché ni palmarès.
- **Liens vers les épisodes** : choisis à la main, seulement quand un épisode traite précisément du sujet du signal (`LIENS` dans `build.py`). Sinon, pas de lien.
- **Wikipédia** : le nombre de lectures est présenté comme un signe de curiosité, pas comme une opinion. Aucun article sur une personne.
- **Attention** : la carte s'arrête après un tour complet (« Fin du tour »), pas de défilement sans fin, aucun compteur de vues affiché. Mesure d'audience uniquement avec l'accord du visiteur.

## Robustesse

- Chaque source est indépendante : si l'une tombe, les autres s'affichent quand même, et `data.json` liste la source en panne dans `errors`.
- Après une coupure passagère, la page ressert la dernière récolte réussie de cette source, si elle a moins de 24 heures.
- Un hôte bloqué ou inexistant est abandonné tout de suite, au lieu de faire attendre tout le passage.
- La première fois, et une fois par mois ensuite, le calcul des normales des rivières et des nappes prend 10 à 15 minutes. Les autres passages prennent moins d'une minute.
- **L'heure de récolte est écrite dans chaque fichier de cache**, pas déduite de la date du fichier : une copie (GitHub, sauvegarde) ne peut plus faire passer une vieille donnée pour fraîche.
- Le cache passe d'un passage à l'autre par le **cache GitHub** (gratuit), et non plus par des commits automatiques : le dépôt ne grossit plus toutes les 15 minutes.
- Les gros fichiers (bornes de recharge, plus de 150 Mo) sont lus ligne à ligne ; les archives et fichiers compressés sont plafonnés après décompression.
- Chaque source a été testée sur des fichiers d'exemple au format officiel (dossier `tests/`, à lancer avec `python3 tests/test_new.py` et `python3 tests/test_ev.py`) ; celles qui n'ont pas pu être appelées en vrai depuis Claude sont signalées dans `API.md`.

## Sécurité

- **Politique de sécurité du contenu (CSP) stricte** : les scripts, styles, polices et données viennent du même site, avec une seule exception, Google Analytics (`googletagmanager.com`, `google-analytics.com`), chargé seulement après accord. Pas de script en ligne, pas de `eval`.
- **Données traitées comme du texte** : elles sont injectées avec `textContent`, jamais avec `innerHTML`. Les tracés de carte sont filtrés par une expression stricte avant d'être posés.
- **Chargement borné** : chaque fichier a un délai maximal (12 s) et une taille maximale. Le schéma est vérifié champ par champ : type, liste blanche des catégories, longueur des textes.
- **Fabrication du fichier** : bibliothèque standard Python uniquement, donc aucune dépendance à surveiller. Les adresses appelées sont fixes et en HTTPS, avec des réponses plafonnées. Si une source renvoie trop peu de signaux, l'ancien fichier reste en ligne.
- **Liens sortants** : seuls les liens vers `https://csoluble.media/` sont acceptés (vérifiés à la fabrication puis dans la page), ouverts dans un nouvel onglet sans transmettre d'information (`noopener noreferrer`).
- **Fichiers hostiles** : réponses plafonnées en taille, archives et fichiers compressés vérifiés après décompression (protection contre les « bombes »), aucune archive extraite sur le disque.
- **Chaîne GitHub** : les actions sont épinglées par empreinte (SHA) et non par étiquette. Le workflow n'a plus que la lecture sur le dépôt (`contents: read`) et ne garde pas ses identifiants après le téléchargement du code (`persist-credentials: false`). Aucun secret.
- **Vie privée (RGPD)** : aucun cookie ni traceur sans accord (Google Analytics seulement après « Accepter »), pas de Google Fonts. Le seul en-tête de référent envoyé est « aucun » (`no-referrer`).

## Données personnelles (RGPD) et mentions légales

- **Google Analytics, seulement après accord.** Un bandeau propose « Accepter » et « Refuser », deux boutons de même taille. Tant que le visiteur n'a pas accepté, rien n'est chargé depuis Google. Le choix est gardé 6 mois sur l'appareil, puis redemandé. Le lien « Gérer la mesure d'audience » (panneau Sources) permet de revenir dessus et efface les cookies `_ga`.
- La mesure ne tourne que sur `direct.csoluble.media` : ni dans l'aperçu Claude, ni sur l'adresse `github.io`.
- **Réglage à faire dans Google Analytics** : dans **Administration > Collecte et conservation des données > Conservation des données**, choisir **14 mois** au maximum (recommandation de la CNIL : 25 mois maximum pour les données, 13 mois pour les cookies).
- L'ID de mesure se règle dans `site/app.js`, ligne `const GA_ID = '...'`.
- Hors Google Analytics accepté : aucun cookie, aucun formulaire, et rien n'est chargé depuis un autre site. L'adresse IP des visiteurs est gardée par l'hébergeur GitHub pour la sécurité.
- La page `mentions.html` détaille l'éditeur, l'hébergeur, Google Analytics et les droits des personnes.

## Référencement (SEO) et lecture par les IA

- **Une vraie page texte**, `etat.html`, refaite toutes les 15 minutes : tous les faits, classés par échelle et par thème, avec source et date. C'est elle que Google, Bing et les IA peuvent lire (la carte animée, elle, est invisible pour eux). Elle sert aussi aux personnes qui lisent avec un lecteur d'écran.
- **`etat.md`** : la même chose en Markdown, le format le plus simple pour une IA. **`llms.txt`** : la fiche d'accueil pour les IA (ce qu'est le site, comment lire les données, comment citer).
- **Données structurées schema.org** : `WebSite`, `Organization`, `WebPage` et surtout `Dataset` (avec date de mise à jour, sources, formats), ce qui rend les données éligibles à Google Dataset Search.
- **Partage** : balises Open Graph et Twitter, image 1200 × 630 à la charte (`og.png`), icônes.
- **`robots.txt` et `sitemap.xml`** générés à chaque passage. Les robots des moteurs et des IA sont autorisés : c'est voulu, ces données publiques sont faites pour circuler avec leur source. Pour bloquer les robots d'IA, ajouter dans `robots.txt` des blocs `User-agent: GPTBot` (etc.) suivis de `Disallow: /`.
- **À faire par Simon après la mise en ligne** : déclarer `direct.csoluble.media` dans Google Search Console et Bing Webmaster Tools (validation par un enregistrement TXT chez IONOS, comme pour GitHub), y soumettre `sitemap.xml`, et ajouter un lien vers la carte depuis csoluble.media (menu ou pied de page) et depuis les pages d'épisodes concernées.

## Licences des données (toutes réutilisables, citation obligatoire)

| Source | Licence |
|---|---|
| RTE éCO2mix, part des EnR, registre des installations (via ODRÉ) | Licence Ouverte 2.0 (Etalab) |
| Hub'Eau hydrométrie et piézométrie, ADEME DPE et économie circulaire, biométhane (ODRÉ), VigiEau | Licence Ouverte 2.0 (Etalab) |
| Energy-Charts (Fraunhofer ISE) | CC BY 4.0, citation obligatoire |
| NOAA GML, CO₂ Mauna Loa | domaine public |
| Copernicus (C3S Climate Pulse, EMS EFFIS) | licence Copernicus / © UE, citation obligatoire |
| NSIDC Sea Ice Index, NASA GISTEMP | données publiques, citation demandée |
| GBIF (si le test passe) | CC0 ou CC BY 4.0, jeu par jeu |
| SNCF émissions CO2e (si le test passe) | à confirmer sur ressources.data.sncf.com |
| Cerema (sols), Géorisques GASPAR, ADEME plans climat, OFB atlas de la biodiversité, SSMSI, IGN | Licence Ouverte 2.0 (Etalab) |
| Linéaire cyclable (Géovélo, tableau de bord des mobilités durables) | ODbL, © contributeurs OpenStreetMap |
| Voitures neuves et parc par énergie (SDES, tableau de bord des mobilités durables) | ODbL |
| Base nationale consolidée IRVE (points de recharge) | Licence Ouverte 2.0 (à confirmer) |
| AIE, Global EV Outlook (via Our World in Data) | CC BY 4.0 |
| Répertoire national des élus, Agence Bio | Licence Ouverte 2.0 (Etalab) |
| Banque mondiale (femmes au Parlement) | CC BY 4.0 |
| Wikimedia, statistiques de consultation | CC0 |
| Our World in Data : énergie (Ember) et CO₂ (Global Carbon Project) | CC BY 4.0 |
| Fonds de carte France (france-geojson, d'après l'IGN) | Licence Ouverte |
| Natural Earth (world-atlas) | Domaine public |
| Police Archivo | SIL Open Font License 1.1 |

## Fichiers

- `site/` : la page publiée (`index.html`, `mentions.html` pour les mentions légales et les données personnelles, `style.css`, `app.js`, `geo.json`, `data.json`, `fonts/`), la version texte (`etat.html`, `etat.css`, `etat.md`), `llms.txt`, `robots.txt`, `sitemap.xml`, l'image de partage `og.png` et les icônes.
- `build/build.py` : fabrique `data.json`. `build/lookup.json` contient les coordonnées des régions, des communes et des pays, déjà projetées.
- `build/cache/` : les données lentes (bilans annuels, registre, normales), chacune avec son heure de récolte inscrite dedans.
- `tests/` : tests des sources sur fichiers d'exemple.
- `.github/workflows/mise-a-jour.yml` : l'horloge des 15 minutes.
