# Actions à faire — mercredi 16 décembre

> **Priorité oral :** montrer la valorisation des données (source → traitement → information → décision), avec des visuels explicatifs et des résultats commentés. Le [guide collectif](presentation/deroule_oral.md) donne les attendus par intervenant et distingue descriptif, H2 ajustée, scoring et algorithmique spatiale.

> **Oral :** Simon (introduction et hypothèses), Amine (bases et pipeline), Yassine (scoring/groupes et conclusion), Mehdi (démo et interprétation). Le [déroulé nominatif](presentation/deroule_oral.md) remplace les anciennes consignes de passage.

> **Correction 03b :** variantes des noms de pharmacies rapprochées, noms inconnus limités à 10 m avec candidat unique ; 1 226 pharmacies et 85 693 enregistrements POI. Résultats dépendants recalculés. Doublons physiques résiduels possibles ; relancer l’application pour vider le cache.

> **Suivi B — 16 décembre 2026 :** B4/H2 est exécuté et vérifié localement dans `05b_services_h2.ipynb` (2 figures, contrôle chambres, conclusion). B5 est aussi préparé : PDF de 3 diapositives et guide oral dans `presentation/partie_b/`. Restent relecture, intégration au support collectif, répétition et commit/push ; sauvegardes locales exclues. Voir l'état détaillé dans [README.md](README.md#h2--services-proches-prix-et-note-demplacement-b) et [ORGANISATION.md](ORGANISATION.md).

> **Mise à jour du 16 décembre, 12 h 30 :** le score se calcule désormais **par logement, selon le profil du client** (5 critères, poids sur 100, notes après filtre). Méthode : `app/README.md` ; code : `src/conciergerie/clients.py` ; état et répartition des tâches à jour : `README.md`. Les sections sur le score par zone ci-dessous décrivent la version de départ, conservée dans `gold/zones`.

Liste d'actions numérotées, dans l'ordre, pour chaque personne. Cocher au fur et à mesure. Contexte : [CONTEXTE.md](CONTEXTE.md) ; rôles et relais : [ORGANISATION.md](ORGANISATION.md).

---

## 0. Tout le monde (0 h – 0 h 30)

1. Récupérer la branche :
   ```bash
   git clone https://github.com/Amine-HADJ/BIG-DATA.git
   cd BIG-DATA
   git checkout Yassine
   ```
2. Vérifier Java 17 ou 21 : `/usr/libexec/java_home -V`. Sinon : `brew install openjdk@21`.
3. Créer l'environnement :
   ```bash
   python3.12 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. PyCharm : *Settings → Project → Python Interpreter → Add → Existing* → `.venv/bin/python`.
5. Ouvrir `notebooks/02_exploration/02a_annonces_airbnb.ipynb`, exécuter la première cellule : Spark doit démarrer sans erreur. Les données Parquet sont déjà dans `data/raw_parquet/`, rien à télécharger.
6. Lire les cellules « Constats » des notebooks 02 de vos sources.
7. Réunion de 10 min : relire ensemble la section « Contrats d'interface » d'`ORGANISATION.md` et valider les noms de colonnes. **Plus personne ne les change ensuite sans prévenir.**
8. Chacun crée sa branche : `git checkout -b <prenom>` ; commit et push au moins à 4 h et à 8 h.

---

## A. Marché Airbnb — `notebooks/03_nettoyage/03a_nettoyage_annonces.ipynb`

**0 h 30 – 4 h : nettoyage**

1. Lire `PARQUET_DIR / "annonces"` ; garder `room_type == "Entire home/apt"`.
2. Convertir `price` : `F.regexp_replace("price", "[$,]", "").cast("double")` → `prix_nuit`.
3. Caster en entier : `accommodates`, `bedrooms`, `beds`, `minimum_nights`, `availability_365`, `number_of_reviews`, `number_of_reviews_ltm`, `estimated_occupancy_l365d` ; en double : `latitude`, `longitude`, `estimated_revenue_l365d`, `review_scores_*`.
4. Booléen : `host_is_superhost == "t"`. Date : `F.to_date("last_review")`.
5. Colonnes métier :
   - `actif = number_of_reviews_ltm > 0`
   - `nb_annonces_hote = calculated_host_listings_count`
   - `hote_particulier = nb_annonces_hote == 1`
   - `hote_professionnel = nb_annonces_hote >= 10`
6. Rejets (compter avant et après, afficher le nombre de lignes rejetées par motif) :
   - prix non nul et < 20 € ou > 3 000 € ;
   - latitude hors [48,80 ; 48,91] ou longitude hors [2,22 ; 2,47].
7. Imputation : `Window.partitionBy("neighbourhood_cleansed", "accommodates")` et `F.percentile_approx("prix_nuit", 0.5)` ; si le groupe est trop petit, médiane du quartier seul. `prix_impute = prix_nuit est nul` ; même chose pour `revenu_an` (à partir de `estimated_revenue_l365d`, sinon `prix_nuit × estimated_occupancy_l365d`).
8. `revenu_an_90_nuits = revenu_an × least(1, 90 / estimated_occupancy_l365d)` (garder `revenu_an` si l'occupation vaut 0).
9. `commission_20 = revenu_an_90_nuits × 0.20`, `commission_25 = × 0.25` (taux en paramètres en haut du notebook).
10. `amenities` : `F.from_json` en `array<string>`, puis `F.array_contains` pour `lave_linge` (« Washer »), `parking` (« parking » en minuscules, avec `F.exists`), `arrivee_autonome` (« Self check-in »), `wifi`.
11. `categorie_licence` avec `F.when` : nulle → `absent` ; contient « mobility » → `bail mobilité` ; contient « Exempt » → `exempté` ; `751234567890` → `faux numéro` ; 13 chiffres (`rlike("^[0-9]{13}$")`) → `numéro valide` ; sinon `autre`.
12. Écrire `CLEAN_DIR / "annonces"` en Parquet (`mode("overwrite")`) et afficher le nombre de lignes. **Prévenir B et C (4 h).**

**4 h – 8 h : analyses (`notebooks/05_analyses/05a_analyses_et_graphiques.ipynb`, section H1/H3)**

13. H1 : par `neighbourhood_cleansed`, nombre de prospects (`actif` et `hote_particulier`), part de particuliers, revenu médian. Barres triées + carte des prospects. Enregistrer `h1_prospects_par_quartier.png`.
14. H3 : par quartier, `sum(revenu_an) - sum(revenu_an_90_nuits)` (revenu perdu) et part des logements > 90 et > 120 nuits. Enregistrer `h3_revenu_perdu_90_nuits.png`.
15. Écrire 3 phrases d'interprétation sous chaque graphique.
16. 6 h 30 : contrôler `gold/annonces_indicateurs` de B : même nombre de lignes que `clean/annonces`, aucun `id` en double, pas de valeurs négatives.

---

## B. Lieux et jointures — `03c`, `03b`, `04a`

**0 h 30 – 2 h : stations (`03c_nettoyage_transports.ipynb`)**

1. Lire `arrets_lignes` ; garder `mode` dans `Metro`, `RapidTransit`, `Tramway`, `regionalRail`, `LocalTrain`.
2. Garder Paris (`code_insee == "75056"`) et les arrêts à moins de 500 m de Paris (boîte latitude [48,81 ; 48,91], longitude [2,22 ; 2,48] en première approximation).
3. `groupBy("stop_name", "mode")` : `avg` de `stop_lat` et `stop_lon`, `countDistinct("route_id")` → `nb_lignes`. Ajouter `station_id` (`F.monotonically_increasing_id()`).
4. Écrire `CLEAN_DIR / "stations"`. Vérifier : environ 245 métro, 29 RER, 60 tram.

**2 h – 4 h : points d'intérêt (`03b_nettoyage_points_interet.ipynb`)**

5. Apur : `categorie` avec `F.when` sur `codact` (codes partenaires dans `02b` : clés/bagages CA103, CA301, CA302, CA303, CA304, CE501, CH402, CH202, SA101, SA305 ; linge SA104, SA105) et sur `famille` (Alimentaire → `alimentation`, Café et Restaurant → `restauration`). `partenaire_possible` = code dans les listes ; `service_partenaire` = `cles` ou `linge`.
6. OSM : `categorie` depuis `amenity` (`pharmacy` → `pharmacie`, `luggage_locker` → `consigne`, `restaurant`/`cafe`/`fast_food` → `restauration`) et `shop` (`supermarket`, `convenience`, `bakery` → `alimentation` ; `laundry`, `dry_cleaning` → `linge`).
7. Même schéma pour les deux : `poi_id, source, nom, categorie, partenaire_possible, service_partenaire, horaires, latitude, longitude`.
8. `cellule_id` : `concat(floor(lat / 0.00225), "_", floor(lon / 0.0034))` (≈ 250 m × 250 m à Paris). Mettre cette fonction en commun avec C et D.
9. Dédoublonner : joindre OSM à Apur sur `cellule_id` et `categorie`, calculer la distance, retirer les lieux OSM à moins de 30 m d'un lieu Apur (sauf pour récupérer les `horaires`).
10. `unionByName`, écrire `CLEAN_DIR / "points_interet"`. **Prévenir C (4 h).**

**4 h – 6 h 30 : voisinage (`04_gold/04a_voisinage_annonces.ipynb`)**

11. Lire `clean/annonces`, `clean/points_interet`, `clean/stations`, `clean/zones` (de C).
12. Ajouter `cel_lat`, `cel_lon` (les deux entiers de la cellule) aux annonces ; créer les 9 voisines avec `F.explode(F.array(...))` des décalages −1, 0, +1.
13. Joindre annonces voisines × points sur (`cel_lat`, `cel_lon`) : **pas de `crossJoin`**.
14. Distance haversine en fonctions Spark :
    `2 * 6371000 * asin(sqrt(sin(dlat/2)^2 + cos(lat1) * cos(lat2) * sin(dlon/2)^2))` (angles en radians avec `F.radians`).
15. Agréger par `id` avec `F.sum(F.when(condition, 1).otherwise(0))` : `nb_alimentation_300m`, `nb_partenaires_cles_300m`, `nb_partenaires_linge_500m` ; stations : `nb_stations_400m`, `F.min("distance")` → `distance_station_m`.
16. Joindre le résultat aux annonces en `left` (les logements sans voisin gardent 0 avec `F.coalesce`).
17. Ajouter `quartier`, `arrondissement`, `iris_code`, `dans_secteur_plu` depuis `clean/zones` (jointure sur `cellule_id`).
18. Vérifier : autant de lignes qu'en entrée, aucun `id` en double. Écrire `GOLD_DIR / "annonces_indicateurs"`. **Prévenir C et D (6 h 30).**

**6 h 30 – 8 h : H2 (section H2 de `05a`)**

19. Logements actifs de 2 à 4 voyageurs : classes de `nb_alimentation_300m` (quartiles avec `F.ntile(4)`), prix médian et note d'emplacement médiane par classe et par arrondissement.
20. Graphique `h2_services_prix.png` + 3 phrases d'interprétation.
21. Dessiner le schéma de l'architecture (sources → Raw → Clean → Gold → analyses / application) pour la diapositive.

---

## C. Contexte et scores — `03d`, `04b`

**0 h 30 – 2 h 30 : contexte (`03d_nettoyage_contexte.ipynb`)**

1. DPE : `type_batiment == "appartement"`, `etiquette_dpe` dans A à G, coordonnées dans Paris ; `passoire = etiquette_dpe in (F, G)` ; `au_dessus_de_D = etiquette_dpe in (E, F, G)` ; `cellule_id`. Écrire `clean/dpe`.
2. DVF : `nature_mutation == "Vente"`, `type_local == "Appartement"`, une seule ligne de local par `id_mutation` (`groupBy` + `count == 1`), `prix_m2 = valeur_fonciere / surface_reelle_bati`, garder 9–400 m² et 3 000–40 000 €/m² ; `annee` ; `cellule_id`. Écrire `clean/dvf_ventes`.
3. INSEE : caster en double ; `pct_secondaires = P22_RSECOCC / P22_LOG × 100`, `pct_vacants`, `pct_proprietaires`. Écrire `clean/insee_iris`.

**2 h 30 – 4 h : zones**

4. Quartiers : `zone_id = c_qu`, `nom = l_qu`, `surface_km2` (pour les 12e et 16e, utiliser la surface des cellules qui contiennent des logements, ou signaler les bois).
5. Grille : à partir des cellules présentes dans annonces, DPE et points, centre de chaque cellule, `surface_km2 = 0.0625`.
6. Rattacher chaque cellule à un quartier, un IRIS et au secteur PLU : test du centre de cellule dans les polygones avec shapely sur la table des cellules (petite, ≈ 2 000 lignes) en pandas, puis retour en Spark avec `createDataFrame`.
7. Écrire `clean/zones` (`zone_id, type_zone, nom, cellule_id, quartier, arrondissement, iris_code, dans_secteur_plu, latitude, longitude, surface_km2`). **Prévenir B (4 h).**

**4 h – 7 h : scores (`04_gold/04b_scores_zones.ipynb`)**

8. Paramètres en haut : `TAUX_ACCEPTATION = 0.10`, `POIDS = {"marche": 0.4, "partenaires": 0.2, "acces": 0.2, "densite": 0.2}`.
9. Commencer avec `clean/annonces` (sans colonnes de voisinage), basculer sur `gold/annonces_indicateurs` dès 6 h 30.
10. Par zone (deux fois : `quartier` puis `cellule_id`) : `logements_actifs`, `prospects`, `revenu_total`, `revenu_total_90_nuits`, `commission_20`, `commission_25`, `distance_station_mediane_m`, `densite_km2`.
11. Partenaires par zone depuis `clean/points_interet` : `partenaires_possibles`, `partenaires_attendus = possibles × TAUX_ACCEPTATION`.
12. Contexte par zone : `pct_dpe_f_g`, `prix_m2_median`, `rendement_brut = revenu médian / (prix_m2_median × surface moyenne estimée)`, `pct_residences_secondaires`, `part_secteur_plu`.
13. Scores : `F.percent_rank()` sur une `Window.orderBy(...)` par pilier, × 100 (la distance à la station est inversée) ; `score_opportunite` = somme pondérée.
14. Écrire `GOLD_DIR / "zones"`. **Prévenir D (7 h).**

**7 h – 8 h : sensibilité**

16. Top 10 des quartiers et des cellules par `score_opportunite` (tableau pour la diapositive).
17. Sensibilité : recalculer avec 3 jeux de poids et des taux de 5 %, 10 % et 20 % ; compter combien des 5 premiers restent dans le top 10.

---

## D. Application et validation — `app/app.py`, section presse de `05a`

**0 h 30 – 4 h : application sur données brutes**

1. Lancer l'application : `streamlit run app/app.py` ; vérifier que la carte s'affiche.
2. Ajouter les couches pydeck : contours des quartiers (`GeoJsonLayer` depuis `raw_parquet/quartiers`), secteur PLU (`raw_parquet/plu_touristique`) en orange, stations.
3. Créer une fausse table `zones` de 10 lignes avec **exactement** les colonnes du contrat `gold/zones`.
4. Écrire `recommander(zones, poids, taux, commission)` : recalcule `score_opportunite` avec les poids des curseurs et `partenaires_attendus` avec le taux, trie, renvoie le top 5.
5. Afficher le top 5 (tableau) et colorer les zones sur la carte selon le score (`ColumnLayer` ou couleur par cellule).
6. Filtres sur les logements dans la barre latérale, appliqués aux prospects avant les groupes et la liste « 10 logements à contacter » :
   - **prioritaires :** arrondissement (multisélection), revenu annuel plafonné à 90 nuits (`st.slider` min-max sur `revenu_an_90_nuits`), statut de licence (`categorie_licence`, « numéro valide » coché par défaut), exclure les logements au-delà de 90 nuits (`depasse_90_nuits`), arrivée autonome (`arrivee_autonome`), chambres et lits minimum (`bedrooms`, `beds` ; un logement sans nombre de lits est exclu dès qu'un minimum est demandé), parking (`parking`) ;
   - **taux d'acceptation des partenaires :** curseur déjà en place (1 à 50 %, 10 % par défaut) avec rayon et minimum de partenaires attendus ; quand `gold/zones` sera branché, recalculer `partenaires_attendus = partenaires_possibles × taux` et `score_partenaires` avec ce même curseur ;
   - **bonus (jeudi si le temps le permet) :** commerce partenaire à moins de 300 m (`nb_partenaires_cles_300m > 0`), station à moins de X m (`distance_station_m`), capacité (`accommodates`), lave-linge (`lave_linge`), note minimale (`review_scores_rating`), DPE F-G de la zone (`pct_dpe_f_g`).

**4 h – 6 h 30 : groupes et presse**

7. Écrire `former_groupe(annonces, zone, X, rayon)` : prendre les prospects actifs de la zone, partir du plus rentable, ajouter le prospect le plus proche tant que la distance au premier est ≤ rayon, jusqu'à X logements (méthode gloutonne, distance haversine en numpy).
8. Afficher « 10 logements à contacter » : identifiant, lien `https://www.airbnb.fr/rooms/<id>`, revenu estimé, commission, distance à la station.
9. Section presse de `05a` : tableau « notre chiffre / chiffre public / source » pour le nombre d'annonces, la part > 90 nuits, la part > 120 nuits, les commissions (chiffres et sources dans `CONTEXTE.md` §2.9). `validation_presse.png` ou tableau en Markdown.

**6 h 30 – 8 h : branchement et secours**

10. Remplacer la fausse table par `gold/zones` et `gold/annonces_indicateurs` ; vérifier que les curseurs changent le classement.
11. Mettre la sélection en cache (`st.cache_data`) pour que l'application réponde en moins de 2 s.
12. Enregistrer une vidéo de 2 min (QuickTime → Nouvel enregistrement de l'écran) : critères → zones → groupe → logements à contacter.
13. Préparer le gabarit des diapositives pour jeudi (titre, 1 idée par diapositive, figures de `presentation/figures`).

---

## Points d'équipe

- **4 h (15 min) :** A, B et C confirment que leurs tables `clean/` sont écrites ; chacun montre un `printSchema()`.
- **6 h 30 (15 min) :** B montre `gold/annonces_indicateurs` ; C confirme l'heure de `gold/zones`.
- **8 h :** chacun pousse sa branche ; on fusionne dans `Yassine` ; chaque figure est dans `presentation/figures`.
