# Contexte complet du projet — Conciergeries à Paris

> **Mise à jour du 16 décembre, 12 h 30 :** le score se calcule désormais **par logement, selon le profil du client** (5 critères, poids sur 100, notes après filtre). Méthode : `app/README.md` ; code : `src/conciergerie/clients.py` ; état et répartition des tâches à jour : `README.md`. Les sections sur le score par zone ci-dessous décrivent la version de départ, conservée dans `gold/zones`.

> Document de référence de l'équipe : le projet, le client, les hypothèses, les dix sources de données, l'architecture, l'organisation et les règles du datathon. Mis à jour le 16 décembre 2026.
> Voir aussi : [README.md](README.md) (installation et approche), [ORGANISATION.md](ORGANISATION.md) (rôles, contrats, planning), [presentation/slides_objectif.txt](presentation/slides_objectif.txt) (résumé des diapositives).

---

## 1. Le datathon

### 1.1 Cadre

- **Cours :** Big Data, CPE Lyon, 5e année.
- **Format :** Idéation (½ journée) → Datathon (1 journée, pitch de 5 min le matin avec 1 diapositive et l'organisation de l'équipe) → Restitution (½ journée).
- **Objectif du cours :** transformer des données brutes en valeur par l'exploration, le traitement et la visualisation, avec des technologies Big Data.
- **Équipe :** 4 personnes, sur MacBook Pro M5.

### 1.2 Règles imposées

- **Spark est obligatoire pour le nettoyage et les traitements.** Le reste est libre (outil de visualisation, collaboration, documentation).
- **Volume :** rester petit pour tenir les délais, **environ 1 Go maximum**. Notre projet : environ 300 Mo de fichiers bruts, 57 Mo en Parquet.
- **Jeux de données proposés :** Inside Airbnb, DVF (valeurs foncières), DPE ADEME. Nous utilisons les trois.
- **Croisement fortement encouragé :** traduire les codes en libellés, ajouter des couches de contexte (lieux, événements), géolocaliser. Des données externes peuvent aider à l'interprétation même sans jointure technique.
- **Attendu :**
  - de vrais insights, pas des clichés ni de simples statistiques : motifs, corrélations, projections ;
  - un **service innovant** construit sur ces résultats (application, service en ligne) ;
  - la **valeur pour un client** potentiel.
- **Préparation des données :** choisir un périmètre (temps, géographie), vérifier les biais et la représentativité colonne par colonne, vérifier les clés de jointure. Pipeline **Raw → Clean → Gold** : retirer les colonnes inutiles et les lignes inexploitables, convertir les types (texte vers nombre, date, géographie) et sauvegarder les résultats intermédiaires.
- **Organisation :** nommer forces et faiblesses, répartir les tâches, s'accorder sur des **contrats d'interface** (fichiers Gold partagés entre traitement et visualisation).

### 1.3 Livrables et échéance

- **Dépôt « code source et présentation » :** ouvert le mercredi 16 décembre 2026 à 0 h, **à rendre le vendredi 18 décembre 2026 à 8 h**.
- **Contenu :** code source (PySpark, notebooks Jupyter, démonstration) et **présentation en PDF**.

### 1.4 Soutenance et notation

- **20 min par équipe : 15 min de présentation + 5 min de questions.** Diapositives, démonstration, captures. **Chaque membre parle.** Note de groupe et individuelle.

| Critère | Points | Ce qui est évalué |
|---|---|---|
| Architecture de la solution | 5 | Chaîne de traitement, compréhension globale de la solution |
| Analyse et valeur ajoutée | 5 | Innovation, originalité, qualité de l'information extraite des données brutes |
| Résultats | 5 | Pertinence de l'interprétation, richesse |
| Présentation | 5 | Qualité écrite et orale, qualité technique de la démo et des graphiques |

**Conséquence pour nous :** l'architecture et la démo sont solides ; les points se gagnent surtout sur l'**analyse** (hypothèses vérifiées, insights non évidents) et les **résultats** (interprétation validée par la presse et les chiffres publics).

---

## 2. Le projet

### 2.1 Idée de départ (dépôt initial)

Le dépôt de départ proposait un outil pour conciergeries : trouver des groupes d'exactement **X appartements** dans un rayon de **Y mètres**, filtrés par caractéristiques (capacité, chambres, équipements, parking), avec des commerces, transports et consignes à bagages à proximité, pour atteindre un revenu mensuel cible **S**, avec une commission simulée de **20 % ou 25 %**.

**Limites identifiées :**
- la recherche exacte de combinaisons est coûteuse (explosion combinatoire) et risquée en 2 jours ;
- elle ne produit pas d'**analyse** ni d'**insight**, or ce sont deux des quatre critères de notation ;
- les annonces Airbnb sont des observations de marché, pas des propriétaires qui cherchent une conciergerie.

### 2.2 Reformulation retenue

> **Où une conciergerie doit-elle s'implanter à Paris, et quels logements doit-elle démarcher en premier ?**

**En une phrase :** croiser avec Spark des données Airbnb, immobilières, énergétiques, réglementaires et commerciales pour montrer aux conciergeries parisiennes quels quartiers et quels hôtes cibler, afin de croître de façon rentable.

La recherche de groupes de X logements est conservée, mais comme **fonctionnalité de l'application** (méthode gloutonne simple), pas comme cœur du projet.

### 2.3 Le client : une conciergerie de location courte durée

- **Ce qu'elle fait :** elle gère les logements Airbnb de propriétaires : annonce, accueil des voyageurs, remise des clés, ménage, linge, messages.
- **Sa rémunération :** une commission d'environ **20 à 25 % des loyers** (Xerfi : 10 à 25 % selon les acteurs ; GuestReady à partir de 20 % ; Houst à partir de 12 %). Environ **5 000 conciergeries** en France selon Xerfi.
- **Son coût caché principal : les déplacements entre logements.** Dix logements dispersés dans Paris ne sont pas rentables ; dix logements à quelques rues les uns des autres le sont, car un agent enchaîne plus de ménages et de remises de clés par heure.
- **Sa prospection aujourd'hui :** au hasard, par le bouche-à-oreille.
- **Ce qu'elle veut savoir :** dans quelles zones construire un portefeuille **dense, rentable, bien desservi et conforme** à la réglementation.

### 2.4 Ce que fait notre outil

1. **Trouver les prospects :** les hôtes particuliers qui n'ont **qu'un seul logement**, qui louent un logement entier, actifs, et qui ne sont pas encore gérés par un professionnel.
2. **Trouver les groupes :** les zones où ces prospects sont proches les uns des autres, pour qu'une seule équipe les couvre à pied.
3. **Noter chaque zone :** un **score d'opportunité** (voir 2.5).
4. **Recommander :** une **carte interactive** des scores et un **système de recommandation à règles** (codé en dur, piloté par les critères saisis) qui répond à « où ouvrir ma prochaine équipe, et quels 10 logements contacter en premier ? ».

**Valeur montrée au jury :** moins de déplacements, plus de logements par équipe, une liste de prospection ciblée au lieu d'une prospection au hasard. Un service innovant construit uniquement en croisant des données ouvertes.

### 2.5 Le score d'opportunité

Unités d'analyse : les **80 quartiers administratifs** et une **grille de cellules de 250 m**. Chaque pilier est ramené en **rang centile de 0 à 100**, puis les piliers sont combinés par une **moyenne pondérée** dont les poids sont réglables dans l'application.

| Pilier | Ce que l'on mesure | Sources |
|---|---|---|
| **Marché et prospects** | Logements entiers actifs, hôtes à un seul logement, revenu annuel avec et sans le plafond de 90 nuits, commission à 20 % et 25 % | Inside Airbnb |
| **Commerces partenaires** | Commerces pouvant garder des clés ou des bagages (boulangeries, supérettes, tabacs, cordonniers, serruriers) et pour le linge (laveries, pressings) ; **hypothèse : 10 % acceptent** | Apur, OSM |
| **Accès et services** | Distance à la station de métro, RER ou tram la plus proche, nombre de lignes ; alimentation et pharmacies à pied | IDFM, OSM, Apur |
| **Densité** | Logements actifs au km² | Inside Airbnb, quartiers, IRIS |

**Contexte ajouté au score ou affiché à côté :**

| Élément | Mesure | Source |
|---|---|---|
| Risque réglementaire | Part de la zone dans le secteur touristique encadré du PLU | PLU Ville de Paris |
| Qualité énergétique | Part de passoires (DPE F et G), part au-dessus de D | DPE ADEME |
| Valeur et rendement | Prix médian au m², rendement brut = revenu Airbnb annuel / valeur estimée du bien | DVF |
| Profil du parc | Part de résidences secondaires et de logements vacants | INSEE |

### 2.6 La règle des 90 nuits et le contexte réglementaire

- **Résidence principale :** à Paris, un propriétaire peut louer sa résidence principale en meublé de tourisme **90 nuits par an au maximum depuis le 1er janvier 2025**, contre 120 auparavant. La loi Le Meur (novembre 2024) a permis aux communes d'abaisser ce plafond ; Paris l'a appliqué.
- **Conséquence mesurée :** parmi les logements entiers actifs, **53,3 % dépassent 90 nuits** estimées par an et **40,7 % dépassent 120 nuits**. La règle change fortement le revenu possible ; ces chiffres concordent avec la presse spécialisée.
- **DPE et loi Le Meur :** les meublés de tourisme qui ne sont pas des résidences principales devront atteindre la **classe D d'ici 2034** ; des seuils intermédiaires existent (à vérifier sur Légifrance avant de les citer). Les passoires F et G ne peuvent déjà plus être louées comme résidence principale à l'année.
- **Secteur PLU :** le Plan local d'urbanisme de Paris définit un **secteur d'encadrement des hébergements touristiques** (22,2 km², soit **21 % de Paris**, surtout le centre et l'ouest) où la création de meublés touristiques est restreinte.
- **Licences :** chaque annonce doit afficher un numéro d'enregistrement à 13 chiffres ; les exemptions concernent les baux mobilité et les hôtels.

### 2.7 Hypothèses de travail (modélisation)

1. **Occupation :** l'occupation et le revenu annuels sont **estimés** par Inside Airbnb à partir des avis (`estimated_occupancy_l365d`, `estimated_revenue_l365d`). Ce ne sont pas des réservations réelles.
2. **Hôtes particuliers :** un hôte qui n'a **qu'une annonce** est considéré comme un particulier non géré par un professionnel. Un hôte avec 10 annonces ou plus est considéré comme professionnel.
3. **Actif :** un logement est actif s'il a reçu au moins un avis sur les 12 derniers mois (`number_of_reviews_ltm > 0`).
4. **Partenaires :** **10 % des commerces éligibles acceptent** de devenir partenaires (paramètre, testé aussi à 5 % et 20 %).
5. **Proximité :** des logements proches réduisent les coûts de déplacement. La distance est à vol d'oiseau ; les positions Airbnb sont floutées (jusqu'à environ 150 m), d'où un rayon minimal de 300 m pour les groupes.
6. **Commission :** 20 % ou 25 % du revenu, revenu brut de gestion avant charges.
7. **Prix :** les prix Inside Airbnb portent le symbole `$` mais correspondent à la devise de l'annonce (euros à Paris) ; à confirmer avant de publier des montants.

### 2.8 Hypothèses à vérifier (questions d'analyse)

| # | Hypothèse | Premier signal dans les données |
|---|---|---|
| H1 | Les prospects (hôtes à un seul logement) sont concentrés dans le **nord-est** (18e, 19e, 20e) | 79 % d'hôtes particuliers à Ménilmontant, 76 % aux Buttes-Chaumont, contre 34 % à l'Élysée et 35 % à la Bourse |
| H2 | À taille et arrondissement égaux, **les services proches augmentent le prix ou la note d'emplacement** | À tester (régression ou comparaison par groupes dans 05a) |
| H3 | **La règle des 90 nuits redistribue le marché** : le revenu perdu varie selon les zones | 53 % des logements actifs dépassent 90 nuits |
| H4 | Certaines zones ont **beaucoup de prospects mais peu de partenaires** : c'est là qu'une conciergerie apporte le plus | De 8 partenaires attendus dans le 1er à 50 dans le 18e |

**Validation :** comparaison avec des chiffres publics (voir 2.9) et test de **sensibilité** : le top 5 des zones reste-t-il dans le top 10 quand on change les poids et le taux d'acceptation ?

### 2.9 Chiffres publics pour la validation

| Indicateur | Valeur publique | Source |
|---|---|---|
| Annonces actives à Paris | 71 700 en 2025 contre 84 000 en 2024 | AirDNA |
| Annonces à Paris | 65 000 en 2025 contre plus de 85 000 avant | Ville de Paris |
| Pic d'annonces | 98 046 en juillet 2024 (Jeux olympiques) | Apur |
| Logements au-delà de 120 nuits | environ 41 % des annonces | presse spécialisée (L'Écho touristique) |
| Logements au-delà de 90 nuits | environ la moitié | presse spécialisée |
| Conciergeries en France | environ 5 000 | Xerfi |
| Commissions | 10 à 25 % | Xerfi, GuestReady, Houst |

Les archives Inside Airbnb plus anciennes sont payantes (demande de données) : nous n'avons qu'un instantané (16 septembre 2026), pas d'évolution dans le temps.

---

## 3. Les dix sources de données

Toutes les sources sont publiques et versionnées dans `data/raw/`. Le manifeste [`data/raw/sources.json`](data/raw/sources.json) garde pour chaque fichier l'URL exacte, la date de téléchargement, la licence et l'empreinte SHA-256. Les contrôles initiaux sont dans [`data/checks.json`](data/checks.json). Le notebook `notebooks/01_import/01_import_donnees.ipynb` lit les dix sources avec Spark et les écrit en Parquet dans `data/raw_parquet/`.

| # | Source | Fichier | Taille | Lignes | Table Parquet | Rôle |
|---|---|---|---:|---:|---|---|
| 1 | Inside Airbnb | `airbnb/listings.csv.gz` | 40 Mo | 77 149 | `annonces` | Marché, prospects |
| 2 | Apur, BDCOM 2023 | `commerce/bdcom_2023.geojson` | 47 Mo | 60 845 | `commerces` | Partenaires, services |
| 3 | OpenStreetMap | `services/osm_services_paris.json` | 23 Mo | 63 922 | `services_osm` | Services, horaires, consignes |
| 4 | IDFM arrêts et lignes | `transport/arrets_lignes_idfm.csv` | 14 Mo | 74 974 | `arrets_lignes` | Accès |
| 5 | Quartiers de Paris | `geography/quartiers_paris.geojson` | 0,4 Mo | 80 | `quartiers` | Unité d'analyse |
| 6 | Contours IRIS | `geography/iris_paris.geojson` | 1,4 Mo | 992 | `iris` | Unité fine, jointure INSEE |
| 7 | PLU, secteur touristique | `geography/plu_hebergements_touristiques.geojson` | 0,7 Mo | 12 | `plu_touristique` | Risque réglementaire |
| 8 | DPE ADEME | `dpe/dpe_logements_paris.csv` | 99,7 Mo | 874 781 | `dpe` | Qualité énergétique |
| 9 | DVF 2021–2025 | `dvf/dvf_75_2021.csv.gz` … `2025` | ≈ 2 Mo par an | 420 058 | `dvf` | Valeur, rendement |
| 10 | INSEE logement 2022 | `insee/base-ic-logement-2022.CSV` | 59,6 Mo | 992 (Paris) | `insee_logement` | Profil du parc |

### 3.1 Inside Airbnb — annonces

- **Source :** [insideairbnb.com](https://insideairbnb.com/get-the-data/), Paris, publication du 16 septembre 2026 (collectes du 17 au 24 septembre 2026). Licence CC BY 4.0.
- **Lecture Spark :** CSV compressé, `header`, `multiLine` (les descriptions contiennent des retours à la ligne), `escape='"'`. 27 colonnes gardées.
- **Colonnes gardées :** `id`, `last_scraped`, `host_id`, `host_is_superhost`, `calculated_host_listings_count`, `calculated_host_listings_count_entire_homes`, `neighbourhood_cleansed`, `latitude`, `longitude`, `property_type`, `room_type`, `accommodates`, `bedrooms`, `beds`, `bathrooms_text`, `amenities` (texte JSON), `price` (texte `$1,234.00`), `minimum_nights`, `availability_365`, `license`, `number_of_reviews`, `number_of_reviews_ltm`, `last_review`, `estimated_occupancy_l365d`, `estimated_revenue_l365d`, `review_scores_rating`, `review_scores_location`.
- **Retirées :** `host_since` et `instant_bookable`, vides dans 100 % des lignes.
- **Constats :**
  - 77 149 annonces : 68 333 logements entiers, 8 280 chambres privées, 386 chambres d'hôtel, 150 chambres partagées.
  - 36 285 logements entiers **actifs** ; 45 422 logements entiers d'hôtes à une seule annonce, dont **20 933 actifs** (le vivier de prospects).
  - Prix médian d'un logement entier : **226 € la nuit** (10e–90e centile : 96–620 €). Revenu annuel médian d'un logement actif : **22 635 €**.
  - `price` et `estimated_revenue_l365d` manquent pour **43,6 %** des annonces (33 612 lignes sans les deux), surtout les inactives : le prix est présent pour 75 % des actives contre 34 % des inactives.
  - `license` : 51 985 numéros à 13 chiffres, 15 779 absents, 7 798 baux mobilité, 1 531 exemptés (hôtels), 56 autres ; 120 faux numéros `751234567890`.
  - Aucun doublon d'identifiant, aucune coordonnée absente. Pas de surface ni de nombre de pièces.
- **Lien avec l'objectif :** c'est la source du pilier marché (prospects, revenus, 90 nuits) et de la densité. Les positions sont floutées.

### 3.2 Apur — base des commerces parisiens (BDCOM 2023)

- **Source :** [Apur](https://www.apur.org/fr/open-data-cartes/open-data/base-donnees-commerces-parisiens), recensement des rez-de-chaussée commerciaux, millésime 2023. ODbL.
- **Lecture Spark :** GeoJSON lu en `multiLine`, `explode` des `features`, libellés des codes d'activité (`codact`) et des familles (`niv18`) traduits par une table de correspondance construite depuis le manifeste (`layer_schema`) et jointe en `broadcast`.
- **Colonnes principales :** `codact` (code d'activité), `activite` (libellé), `niv18` et `famille`, `arro` (arrondissement), `qua` (quartier), `num`, `typ_voie`, `lib_voie`, `surf`, `sit`, `longitude`, `latitude`.
- **Constats :**
  - Familles : Café et restaurant 15 419, Service aux particuliers 12 439, Alimentaire 8 018, Équipement de la personne 6 690, Culture et loisirs 5 166, Agence 3 908, Santé-beauté 3 015…
  - **5 219 partenaires possibles** : 4 246 pour les clés et les bagages (boulangeries 1 203, alimentation générale 1 059, supérettes 742, cordonneries 304, serrureries 257, cafés-tabacs et brasseries 482, tabacs 199) et 973 pour le linge (laveries 528, pressings 445).
  - Codes partenaires clés/bagages : CA103, CA301, CA302, CA303, CA304, CE501, CH402, CH202, SA101, SA305 ; linge : SA104, SA105.
  - Avec 10 % d'acceptation : **environ 520 partenaires attendus**, de 8 dans le 1er à 50 dans le 18e et 48 dans le 15e.
- **Lien avec l'objectif :** pilier partenaires (logistique des clés et du linge) et services à pied.

### 3.3 OpenStreetMap — services

- **Source :** API Overpass, Paris et marge périphérique. ODbL.
- **Lecture Spark :** JSON `multiLine`, schéma explicite avec `tags` en `MapType` ; centre calculé pour les `way` et `relation`.
- **Colonnes :** `osm_type`, `osm_id`, `latitude`, `longitude`, `nom`, `shop`, `amenity`, `horaires` (`opening_hours`), `consigne`, `tags`.
- **Constats :**
  - 63 922 éléments : 61 506 points, 2 349 ways, 67 relations.
  - Restaurants 12 096, vêtements 4 292, restauration rapide 4 271, cafés 3 221, coiffeurs 3 074, supérettes 2 844, bars 2 204, boulangeries 2 171, pharmacies 1 452, supermarchés 930, laveries 792.
  - Horaires renseignés pour seulement 41 à 47 % des commerces et restaurants, 69 % des pharmacies.
  - **31 consignes à bagages seulement** (City Locker, LOCK & enjoy, Stow your Bags, Bounce…), concentrées au centre.
- **Lien avec l'objectif :** complète Apur (horaires, consignes, lieux récents). Le manque de consignes hors du centre justifie le besoin de commerces partenaires.

### 3.4 Île-de-France Mobilités — arrêts et lignes

- **Source :** [PRIM IDFM](https://prim.iledefrance-mobilites.fr/fr/jeux-de-donnees/arrets-lignes), toute l'Île-de-France. ODbL.
- **Lecture Spark :** CSV séparé par `;`, `StructType` explicite. La première colonne s'appelle `id` dans le fichier et est renommée `route_id`.
- **Colonnes :** `route_id`, `route_long_name`, `stop_id`, `stop_name`, `stop_lon`, `stop_lat`, `operatorname`, `shortname`, `mode`, `pointgeo`, `nom_commune`, `code_insee`.
- **Constats :**
  - 74 974 couples arrêt–ligne, dont 72 907 de bus ; 35 525 identifiants d'arrêt distincts.
  - Paris intra-muros = **code INSEE 75056** (et non 75101 à 75120).
  - Après dédoublonnage par nom et mode : **245 stations de métro, 29 de RER, 60 de tram**, 10 de trains régionaux, 7 de trains locaux.
  - Pôles les mieux desservis : République et Châtelet (5 lignes de métro), Saint-Lazare, Montparnasse, Nation (4).
- **Lien avec l'objectif :** pilier accès, pour les voyageurs et les équipes qui se déplacent.

### 3.5 Quartiers administratifs de Paris

- **Source :** [Ville de Paris](https://opendata.paris.fr/explore/dataset/quartier_paris/). ODbL.
- **Colonnes :** `c_ar` (arrondissement), `c_qu`, `c_quinsee`, `l_qu` (nom), `surface`, `perimetre`, `geom_x_y`, `geometrie_geojson`.
- **Constats :** 80 quartiers, 4 par arrondissement ; surface totale 105,4 km². Les 12e et 16e font chacun environ 16 km² à cause des bois de Vincennes et de Boulogne : la densité doit utiliser la surface hors bois ou la grille de 250 m.
- **Lien avec l'objectif :** unité d'analyse lisible pour la conciergerie et le jury. `neighbourhood_cleansed` d'Airbnb correspond aux 20 arrondissements (Ménilmontant = 20e, Buttes-Chaumont = 19e, etc.).

### 3.6 Contours IRIS

- **Source :** [georef-france-iris](https://public.opendatasoft.com/explore/dataset/georef-france-iris/) (INSEE / IGN), filtre `dep_code = 75`. Licence Ouverte.
- **Colonnes :** `iris_code`, `iris_nom`, `code_arrondissement`, `arrondissement`, `latitude`, `longitude` (centre), `geometrie_geojson`.
- **Constats :** 992 IRIS d'environ 2 000 habitants chacun.
- **Lien avec l'objectif :** unité fine qui permet de joindre les statistiques INSEE aux logements.

### 3.7 PLU — secteur d'encadrement des hébergements touristiques

- **Source :** [opendata.paris.fr, `plub_hebtour`](https://opendata.paris.fr/explore/dataset/plub_hebtour/). ODbL.
- **Colonnes :** `zone_id`, `surface_m2`, `geometrie_geojson`.
- **Constats :** 12 polygones, 22,2 km², **21 % de Paris**, essentiellement le centre et l'ouest.
- **Lien avec l'objectif :** risque réglementaire : une conciergerie y trouvera moins de nouveaux logements autorisés.

### 3.8 DPE ADEME — logements existants

- **Source :** [data.ademe.fr, `dpe03existant`](https://data.ademe.fr/datasets/dpe03existant), API data-fair paginée, filtre `code_departement_ban = 75`. Licence Ouverte.
- **Colonnes :** `numero_dpe`, `date_etablissement_dpe`, `etiquette_dpe`, `etiquette_ges`, `type_batiment`, `periode_construction`, `annee_construction`, `surface_habitable_logement`, `conso_5_usages_par_m2_ep`, `code_postal_ban`, `code_insee_ban`, `latitude`, `longitude`.
- **Constats :**
  - 874 781 DPE entre juillet 2021 et décembre 2026, dont 851 636 appartements ; 100 % géolocalisés.
  - Étiquettes : A 0,1 %, B 1,2 %, C 22,4 %, D 31,1 %, E 27,1 %, **F 11,1 %, G 7,0 %**. Environ 18 % de passoires et environ 45 % au-dessus de D.
  - Passoires au centre et à l'ouest : 26 % dans le 6e, 25 % dans le 7e, contre 11 % dans les 13e et 19e.
  - Un logement peut avoir plusieurs DPE ; les logements vendus ou loués sont plus souvent diagnostiqués (biais).
- **Lien avec l'objectif :** qualité du parc et risque Le Meur : une zone pleine de passoires perdra des logements loués.

### 3.9 DVF — demandes de valeurs foncières (2021–2025)

- **Source :** [geo-dvf, data.gouv.fr](https://files.data.gouv.fr/geo-dvf/latest/csv/), Paris, un fichier par année. Licence Ouverte (DGFiP).
- **Colonnes :** `id_mutation`, `date_mutation`, `nature_mutation`, `valeur_fonciere`, `code_postal`, `code_commune`, `id_parcelle`, `nombre_lots`, `lot1_surface_carrez`, `type_local`, `surface_reelle_bati`, `nombre_pieces_principales`, `longitude`, `latitude`.
- **Constats :**
  - 420 058 lignes ; une vente peut compter plusieurs lignes (lots, dépendances).
  - **145 025 ventes simples d'appartements** après filtres (un seul local, 9 à 400 m², 3 000 à 40 000 €/m²).
  - Prix médian au m² : 10 926 € en 2021, 10 794 € en 2022, 10 243 € en 2023, 9 667 € en 2024, 9 782 € en 2025, soit **environ −10 %** sur la période.
- **Lien avec l'objectif :** valeur des biens et rendement brut pour le propriétaire (revenu Airbnb / valeur), argument commercial de la conciergerie.

### 3.10 INSEE — logement 2022 par IRIS

- **Source :** [INSEE, bases infracommunales logement 2022](https://www.insee.fr/fr/statistiques/8647012), CSV séparé par `;`, filtré sur Paris (`COM` commence par 751). Licence Ouverte.
- **Colonnes gardées :** `IRIS`, `COM`, `TYP_IRIS`, `LAB_IRIS`, `P22_LOG` (logements), `P22_RP` (résidences principales), `P22_RSECOCC` (résidences secondaires et occasionnelles), `P22_LOGVAC` (vacants), `P22_APPART`, `P22_RP_PROP` (propriétaires), `P22_RP_LOC` (locataires), `P22_RP_1P`, `P22_RP_2P`, `P22_RP_M30M2`, `P22_RP_3040M2`.
- **Constats :**
  - 992 IRIS, 1,4 million de logements, 136 693 résidences secondaires ou occasionnelles, 136 957 vacants.
  - Résidences secondaires : **24,6 % dans le 7e**, 22 % dans les 6e et 8e, contre **3,1 % dans le 20e** et 4,2 % dans le 19e.
  - Les comptages sont décimaux (pondération INSEE).
- **Lien avec l'objectif :** le centre a beaucoup de résidences secondaires (dont des meublés touristiques), le nord-est est un quartier de résidences principales où les hôtes louent leur propre logement : cohérent avec H1.

### 3.11 Comment les sources se relient

- **Clé spatiale commune : la cellule de 250 m** (`cellule_id` calculé à partir de la latitude et de la longitude arrondies). Chaque logement est comparé aux points des **9 cellules voisines** (la sienne et les 8 autour) : pas de produit cartésien, et c'est rapide avec Spark.
- **Distances :** formule de haversine écrite avec les fonctions Spark (pas d'UDF Python).
- **Polygones (PLU, quartiers, IRIS) :** test d'appartenance avec shapely sur les petites tables, ou par cellule de grille ; Apache Sedona (vu en TP) est une option.
- **Clés administratives :** arrondissement (Airbnb `neighbourhood_cleansed`, Apur `arro`, DPE et DVF `code_postal`), IRIS (INSEE, contours IRIS).

---

## 4. Architecture

### 4.1 Pipeline Raw → Clean → Gold

```
Sources publiques
   │  scripts/download_datasets.py, scripts/download_extra_datasets.py
   ▼
RAW : data/raw/ (fichiers d'origine + manifeste sources.json)
   │  notebooks/01_import (Spark : schémas, explode, libellés)
   ▼
RAW PARQUET : data/raw_parquet/ (10 tables)
   │  notebooks/02_exploration (constats par source)
   │  notebooks/03_nettoyage (types, doublons, filtres, imputation)
   ▼
CLEAN : data/clean/ (annonces, points_interet, stations, dpe, dvf_ventes, insee_iris, zones)
   │  notebooks/04_gold (jointure spatiale, agrégations, scores)
   ▼
GOLD : data/gold/ (annonces_indicateurs, zones)
   │
   ├─► notebooks/05_analyses : hypothèses, comparaison presse, graphiques
   └─► app/app.py : carte interactive + recommandation (Streamlit)
```

### 4.2 Nettoyage prévu (03)

- **Annonces :** prix en nombre (retirer `$` et `,`), types entiers, décimaux, dates et booléens `t`/`f` ; garder les logements entiers ; marquer actifs, hôtes particuliers (1 annonce) et professionnels (10 ou plus) ; imputer prix et revenu manquants par la médiane des logements comparables du même quartier (colonne `impute`) ; revenu plafonné à 90 nuits ; commissions 20 % et 25 % ; parser `amenities` (lave-linge, parking, arrivée autonome, wifi) ; catégoriser `license` ; retirer prix < 20 € ou > 3 000 € et coordonnées hors Paris en comptant les rejets.
- **Points d'intérêt :** catégories harmonisées (alimentation, restauration, pharmacie, laverie/pressing, remise de clés, consigne) ; Apur comme base, OSM pour ce qui manque et pour les horaires ; dédoublonnage Apur–OSM (même catégorie à moins de 30 m).
- **Stations :** métro, RER, tram et trains dans Paris et jusqu'à 500 m autour ; une station par nom et mode ; nombre de lignes.
- **Contexte :** DPE (appartements, étiquette valide, indicateur passoire) ; DVF (ventes simples d'appartements, prix au m² filtré) ; INSEE (pourcentages par IRIS) ; zones (surface, centre, contour, secteur PLU).

### 4.3 Tables Gold (contrats d'interface)

**`gold/annonces_indicateurs`**, une ligne par logement entier :
`id, latitude, longitude, cellule_id, quartier, arrondissement, iris_code, accommodates, bedrooms, prix_nuit, prix_impute, revenu_an, revenu_an_90_nuits, actif, hote_particulier, nb_annonces_hote, categorie_licence, review_scores_location, nb_alimentation_300m, nb_partenaires_cles_300m, nb_partenaires_linge_500m, nb_stations_400m, distance_station_m, dans_secteur_plu`

**`gold/zones`**, une ligne par zone (`type_zone` = `quartier` ou `cellule_250m`) :
`zone_id, type_zone, nom, latitude, longitude, surface_km2, logements_actifs, prospects, revenu_total, revenu_total_90_nuits, commission_20, commission_25, partenaires_possibles, partenaires_attendus, distance_station_mediane_m, densite_km2, pct_dpe_f_g, prix_m2_median, rendement_brut, pct_residences_secondaires, part_secteur_plu, score_marche, score_partenaires, score_acces, score_densite, score_opportunite`

**`clean/points_interet`**, une ligne par lieu :
`poi_id, source, nom, categorie, partenaire_possible, service_partenaire, horaires, latitude, longitude, cellule_id`

### 4.4 Application (Streamlit)

- **Critères saisis :** poids des 4 piliers, taux d'acceptation des commerces (5 %, 10 %, 20 %), commission (20 % ou 25 %), nombre de logements par groupe (X), rayon du groupe (300 m minimum).
- **Carte :** zones colorées par score, logements, partenaires, stations, secteur PLU (pydeck).
- **Recommandation à règles :** filtrer les zones selon les critères → classer par score pondéré → construire de façon gloutonne des groupes de X prospects dans le rayon → afficher les 5 meilleures zones et les 10 logements à contacter en premier.
- **État actuel :** la carte fonctionne sur les annonces brutes ; le classement attend `gold/zones`.

### 4.5 Environnement technique

- **Python 3.12** (PySpark 3.5.2 ne fonctionne pas avec 3.13 ou 3.14), **Java 17 ou 21** (Spark 3.5 ne démarre pas avec les versions plus récentes ; sur certains Mac, `java_home -v 17` renvoie Java 27 sans erreur, d'où la détection automatique).
- **Paquet local `conciergerie`** (`src/conciergerie`) : `creer_session_spark()` (Spark `local[*]`, 8 Go de mémoire driver, 8 partitions de shuffle, logs en erreur seulement) et les chemins `RAW_DIR`, `PARQUET_DIR`, `CLEAN_DIR`, `GOLD_DIR`, `FIGURES_DIR`.
- **Dépendances :** pyspark 3.5.2, pandas, pyarrow, numpy < 2, shapely, matplotlib, seaborn, plotly, pydeck, streamlit, notebook (voir `requirements.txt`).
- **Installation :**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- **PyCharm :** interpréteur `.venv/bin/python`. Les notebooks s'exécutent dans l'ordre des numéros ; l'application se lance avec `streamlit run app/app.py` depuis la racine.

---

## 5. Structure du dépôt

```
.
├── README.md                  Présentation, installation, approche proposée
├── CONTEXTE.md                Ce document
├── ORGANISATION.md            Rôles, contrats Gold, planning
├── requirements.txt, pyproject.toml
├── app/app.py                 Application Streamlit
├── src/conciergerie/          Chemins et session Spark communs
├── scripts/
│   ├── download_datasets.py        5 sources initiales
│   ├── download_extra_datasets.py  PLU, IRIS, DVF, INSEE, DPE
│   └── check_datasets.py           Contrôles initiaux
├── notebooks/
│   ├── 01_import/01_import_donnees.ipynb
│   ├── 02_exploration/02a_annonces_airbnb … 02h_insee_logement (exécutés, avec constats)
│   ├── 03_nettoyage/03a_annonces, 03b_points_interet, 03c_transports, 03d_contexte
│   ├── 04_gold/04a_voisinage_annonces, 04b_scores_zones
│   └── 05_analyses/05a_analyses_et_graphiques
├── presentation/
│   ├── figures/               10 graphiques exportés par les notebooks 02
│   └── slides_objectif.txt    Résumé texte des diapositives
└── data/
    ├── checks.json
    ├── raw/                   Sources + sources.json (versionnés)
    ├── raw_parquet/           10 tables Parquet (versionnées)
    ├── clean/                 Généré par les notebooks 03 (hors Git)
    └── gold/                  Généré par les notebooks 04 (hors Git)
```

Branche de travail : `Yassine` sur [github.com/Amine-HADJ/BIG-DATA](https://github.com/Amine-HADJ/BIG-DATA).

---

## 6. Organisation de l'équipe

### 6.1 Rôles

| Rôle | Sources | Produit | Hypothèse défendue | Soutenance |
|---|---|---|---|---|
| **A. Marché Airbnb** | Inside Airbnb | `clean/annonces` | H1, H3 | Le client et le marché |
| **B. Lieux et jointures** | Apur, OSM, IDFM | `clean/points_interet`, `clean/stations`, `gold/annonces_indicateurs` | H2 | Données et architecture Spark |
| **C. Contexte et scores** | DPE, DVF, INSEE, PLU, quartiers, IRIS | tables de contexte, `clean/zones`, `gold/zones` | H4, sensibilité | Score et zones gagnantes |
| **D. Application et validation** | Gold + chiffres de presse | application, comparaison presse, PDF | validation presse | Démo, validation, limites |

### 6.2 Planning et passages de relais

Le détail heure par heure, les tâches de chacun et les passages de relais (4 h : tables `clean/` ; 6 h 30 : `gold/annonces_indicateurs` ; 7 h : `gold/zones`) sont dans [ORGANISATION.md](ORGANISATION.md).

### 6.3 Règles de travail

- Commentaires en français : objectif en haut de chaque notebook, une courte phrase avant chaque étape clé.
- Spark pour le nettoyage et les traitements ; pandas seulement pour les petits résultats à tracer.
- Pas d'UDF Python quand une fonction Spark existe.
- Chaque notebook lit ses entrées en Parquet et écrit ses sorties en Parquet.
- Les hypothèses (10 % de partenaires, commission 20/25 %, 90 nuits, poids) sont des paramètres en haut des notebooks.

---

## 7. Plan de la soutenance (15 min)

1. **Le client et son problème** (1 min 30) : la conciergerie, sa commission, le coût des déplacements.
2. **Notre service** (1 min 30) : score d'opportunité, carte, recommandation.
3. **Les données et l'architecture** (3 min) : dix sources, Raw → Clean → Gold, jointure par grille avec Spark.
4. **Les résultats** (5 min) : les quatre hypothèses, les zones gagnantes, la comparaison avec la presse, la sensibilité.
5. **Démo** (3 min) : critères saisis → zones recommandées → logements à contacter.
6. **Limites et suites** (1 min) : estimations d'occupation, positions floutées, un seul instantané, taux d'acceptation supposé.

Chaque membre présente sa partie (A marché, B données et jointures, C résultats, D démo).

---

## 8. Limites connues

- L'occupation et le revenu sont **estimés** par Inside Airbnb, pas observés.
- Un seul instantané (septembre 2026) : pas d'évolution dans le temps.
- Positions Airbnb **floutées** (jusqu'à environ 150 m).
- Le taux d'acceptation des commerces (10 %) est une **hypothèse**, pas une mesure.
- Millésimes différents : Apur 2023, INSEE 2022, DVF 2021–2025, DPE 2021–2026, Airbnb 2026.
- DPE : plusieurs diagnostics possibles par logement, surreprésentation des logements vendus ou loués.
- Un hôte à une seule annonce peut déjà passer par une conciergerie ; un hôte avec plusieurs comptes peut être compté comme particulier.
