# Organisation de l'équipe — Datathon Conciergeries Paris

> **Mise à jour du 16 décembre, 12 h 30 :** le score se calcule désormais **par logement, selon le profil du client** (5 critères, poids sur 100, notes après filtre). Méthode : `app/README.md` ; code : `src/conciergerie/clients.py` ; état et répartition des tâches à jour : `README.md`. Les sections sur le score par zone ci-dessous décrivent la version de départ, conservée dans `gold/zones`.

**Objectif :** dire à une conciergerie de location courte durée **où s'implanter à Paris**, avec un score d'opportunité par zone construit sur 4 piliers : marché et prospects, commerces partenaires (hypothèse : 10 % acceptent), accès et services, densité. On y ajoute le contexte réglementaire et immobilier (règle des 90 nuits, DPE, secteur PLU, prix DVF).

**Livrables :** code (notebooks PySpark + application Streamlit) et présentation PDF, à déposer **vendredi 18 décembre, 8 h**. Soutenance de 15 min + 5 min de questions, tout le monde parle.

> **Oral :** nouvelle répartition nominative validée ; voir le [déroulé de 15 minutes](presentation/deroule_oral.md). Les plannings techniques A/B/C/D ci-dessous restent une trace du travail de développement.

## Point d'avancement B — 16 décembre 2026

La répartition active reste celle du [README](README.md#b--gold-des-logements-et-h2) ; le planning horaire ci-dessous décrit le cadrage initial.

| Livrable B | État vérifié | Suite |
| --- | --- | --- |
| 03b, 03c, 04a | Clean lieux/transports et Gold logements livrés ; enrichissements ferrés, pharmacies et densité présents | Ne pas relancer sur des dossiers Parquet mêlant anciens fichiers locaux et fichiers Git |
| B4 — H2 | `05b_services_h2.ipynb` exécuté ; 25 470 annonces, 107 strates arrondissement/capacité ; 2 figures ; contrôle chambres et reproduction pandas | Relecture équipe, commit/push des livrables locaux |
| B5 — Soutenance | 3 diapositives PDF, guide oral et source régénérable prêts ; pages inspectées | Intégrer au support collectif, répéter environ 3 min 30, relecture équipe et commit/push |

**Résultat H2 :** Q4 contre Q1, davantage de commerces : prix ajusté −3,12 %, note −0,009 point sur 5 ; transport ferré plus proche : +0,79 % et −0,002 point. Les directions restent identiques avec contrôle des chambres. Association descriptive, sans causalité : H2 n'est pas soutenue comme affirmation générale. Le détail méthodologique, les effectifs et les figures sont dans le [notebook H2](notebooks/05_analyses/05b_services_h2.ipynb).

Support B : [PDF de 3 diapositives](presentation/partie_b/partie_b_donnees_jointures_h2.pdf) ; [oral et passation](presentation/partie_b/oral_et_passation.md). Les sauvegardes de données restent locales, hors commit.

**Correction 03b :** pharmacies 1 658 → 1 226, après normalisation des noms et traitement prudent des noms inconnus. Les 85 693 enregistrements POI ont des identifiants uniques ; l’unicité physique n’est pas garantie. Gold, H2 et scores clients recalculés ; nouveaux livrables à committer/pousser.

## Installation (chaque membre, une fois)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_datasets.py
python scripts/download_extra_datasets.py
```

Puis dans PyCharm : interpréteur `.venv/bin/python`, et exécuter `notebooks/01_import/01_import_donnees.ipynb` (crée `data/raw_parquet/`). Java 17 ou 21 est nécessaire (`brew install openjdk@17`).

## Structure du projet

```
├── app/                      Application Streamlit (carte + recommandation)
├── data/
│   ├── raw/                  Fichiers sources téléchargés (hors Git) + manifeste sources.json
│   ├── raw_parquet/          Sources brutes en Parquet (notebook 01)
│   ├── clean/                Tables nettoyées (notebooks 03)
│   └── gold/                 Tables finales pour l'analyse et l'application (notebooks 04)
├── notebooks/
│   ├── 01_import/            Import des 10 sources
│   ├── 02_exploration/       Une exploration par source (déjà exécutées, avec constats)
│   ├── 03_nettoyage/         Nettoyage, un notebook par bloc de données
│   ├── 04_gold/              Jointures spatiales et scores par zone
│   └── 05_analyses/          Insights et graphiques de la présentation
├── presentation/figures/     Graphiques exportés par les notebooks
├── scripts/                  Téléchargement et contrôle des sources
└── src/conciergerie/         Code commun : chemins et session Spark
```

Pipeline : **RAW** (`raw/` → `raw_parquet/`) → **CLEAN** (`clean/`) → **GOLD** (`gold/`) → analyses et application.

## Répartition des tâches (4 personnes)

Chaque personne possède des sources, un bout de la chaîne Raw → Clean → Gold, **une hypothèse à démontrer** et **une partie de la soutenance**. Ainsi chacun a du Spark à montrer, un résultat à défendre et environ 3 minutes de parole.

| | A. Marché Airbnb | B. Lieux et jointures | C. Contexte et scores | D. Application et validation |
|---|---|---|---|---|
| **Sources** | Inside Airbnb | Apur, OSM, IDFM | DPE, DVF, INSEE, PLU, quartiers, IRIS | toutes (via le Gold) + chiffres de presse |
| **Notebooks / fichiers** | `03a_nettoyage_annonces`, partie H1/H3 de `05a` | `03b_nettoyage_points_interet`, `03c_nettoyage_transports`, `04a_voisinage_annonces`, `05b_services_h2` | `03d_nettoyage_contexte`, `04b_scores_zones`, partie sensibilité de `05a` | `app/app.py`, tableau presse dans `05a`, diapositives |
| **Produit** | `clean/annonces` | `clean/points_interet`, `clean/stations`, `gold/annonces_indicateurs` | `clean/dpe`, `clean/dvf_ventes`, `clean/insee_iris`, `clean/zones`, `gold/zones` | application, comparaison presse, PDF |
| **Hypothèse défendue** | H1 prospects au nord-est, H3 effet des 90 nuits | H2 association entre services, prix et note (causalité non démontrée) | stabilité du classement | validation par la presse + démo |
| **Soutenance** | Le client, le marché, H1 et H3 | Données et architecture Spark, H2 | Score d'opportunité, zones gagnantes | Démo, validation presse, limites |

### A. Marché Airbnb

**Mercredi**
- **0 h 30 – 2 h 30** — `03a` : types (prix sans `$` ni `,`, entiers, dates, booléens `t`/`f`), logements entiers seulement, colonnes `actif`, `hote_particulier` (1 annonce), `nb_annonces_hote`, rejets comptés (prix < 20 € ou > 3 000 €, hors Paris).
- **2 h 30 – 4 h** — imputation du prix et du revenu manquants (médiane des logements comparables : même quartier, même capacité) avec colonne `prix_impute` ; `revenu_an_90_nuits` = revenu × min(1, 90 / nuits estimées) ; commissions 20 % et 25 % ; `amenities` parsé (lave-linge, parking, arrivée autonome) ; `categorie_licence`. **Livre `clean/annonces` à B à 4 h.**
- **4 h – 6 h 30** — H1 : part d'hôtes particuliers et nombre de prospects par quartier (carte + barres). H3 : revenu perdu avec le plafond de 90 nuits, par quartier ; part des logements au-dessus de 90 et 120 nuits.
- **6 h 30 – 8 h** — exporter les graphiques H1 et H3 dans `presentation/figures`, relire `gold/annonces_indicateurs` de B (contrôles : pas de doublon d'`id`, revenus cohérents).

**Jeudi :** diapositives « le client » et « le marché » (H1, H3).

### B. Lieux et jointures spatiales

**Mercredi**
- **0 h 30 – 2 h** — `03c` : stations métro, RER, tram, trains (Paris = code INSEE 75056, plus 500 m autour), une station par nom et mode, nombre de lignes. **Livre `clean/stations`.**
- **2 h – 4 h** — `03b` : catégories communes Apur + OSM (alimentation, restauration, pharmacie, linge, remise de clés, consigne), `partenaire_possible` et `service_partenaire` (codes listés dans `02b`), dédoublonnage Apur–OSM (même catégorie à moins de 30 m), `cellule_id`. **Livre `clean/points_interet` à C à 4 h.**
- **4 h – 6 h 30** — `04a` : grille de 250 m, jointure de chaque logement avec les 9 cellules voisines, distance haversine en fonctions Spark, comptages (alimentation 300 m, partenaires clés 300 m, linge 500 m, stations 400 m, distance à la station la plus proche), quartier, IRIS et secteur PLU (table de C). **Livre `gold/annonces_indicateurs` à C et D à 6 h 30.**
- **6 h 30 – 8 h** — H2 : à capacité et arrondissement égaux, prix et note d'emplacement selon le nombre de services proches (groupes ou régression simple) ; schéma de l'architecture pour les diapositives.

**Jeudi :** diapositives « données » et « architecture Spark » (jointure par grille, volumes, temps d'exécution), H2.

### C. Contexte et scores

**Mercredi**
- **0 h 30 – 2 h 30** — `03d` : DPE (appartements, étiquette valide, `passoire` = F ou G), DVF (ventes simples d'appartements, prix au m² filtré), INSEE (pourcentages par IRIS). **Livre ces tables.**
- **2 h 30 – 4 h** — `03d` suite : table `clean/zones` (quartiers et cellules de 250 m : surface hors bois, centre, contour, part en secteur PLU). **Livre `clean/zones` à B à 4 h** (pour rattacher les logements aux zones).
- **4 h – 6 h 30** — `04b` avec les colonnes déjà fixées : agrégats par zone, partenaires attendus (10 %, paramètre), contexte (DPE, prix au m², rendement brut, résidences secondaires). Commencer sur `clean/annonces` en attendant le Gold de B, puis brancher `gold/annonces_indicateurs` dès 6 h 30. **Livre `gold/zones` à D.**
- **6 h 30 – 8 h** — top 10 des zones, sensibilité (poids et taux 5/10/20 % : le top 5 reste-t-il dans le top 10 ?).

**Jeudi :** diapositives « score d'opportunité », « zones gagnantes ».

### D. Application et validation

**Mercredi**
- **0 h 30 – 4 h** — `app/app.py` sur les données brutes : carte pydeck (logements, couche quartiers, secteur PLU), formulaire des critères déjà en place, fonction `recommander(zones, poids, taux, commission)` écrite contre le contrat `gold/zones` et testée avec une fausse table de quelques lignes.
- **4 h – 6 h 30** — groupes de X logements : pour chaque zone retenue, partir du prospect le plus rentable et ajouter les prospects les plus proches dans le rayon (méthode gloutonne) ; liste « 10 logements à contacter » ; tableau de comparaison avec la presse dans `05a` (nombre d'annonces, 90 et 120 nuits, commissions ; chiffres et sources dans `CONTEXTE.md` §2.9).
- **6 h 30 – 8 h** — brancher le vrai `gold/zones` et `gold/annonces_indicateurs`, enregistrer une **vidéo de secours** de la démo (2 min).

**Jeudi :** gabarit des diapositives et assemblage du PDF, diapositives « démo », « validation presse », « limites », chronométrage de la répétition.

### Passages de relais

| Heure | De → vers | Livrable |
|---|---|---|
| 0 h 30 | tous | colonnes des tables Gold validées (ci-dessous) |
| 2 h | B → B, C | `clean/stations` |
| 2 h 30 | C → C | `clean/dpe`, `clean/dvf_ventes`, `clean/insee_iris` |
| 4 h | A → B, C | `clean/annonces` |
| 4 h | B → C | `clean/points_interet` |
| 4 h | C → B | `clean/zones` (avec secteur PLU) |
| 6 h 30 | B → C, D | `gold/annonces_indicateurs` |
| 7 h | C → D | `gold/zones` |
| 8 h | tous → D | graphiques dans `presentation/figures` |

Si un livrable est en retard, le suivant travaille sur un échantillon ou sur la version brute avec les mêmes noms de colonnes, puis relance son notebook quand la vraie table arrive.

## Contrats d'interface (tables Gold)

Les noms de colonnes ci-dessous sont fixés dès le matin : chacun peut coder contre eux sans attendre les autres.

**`gold/annonces_indicateurs`** — une ligne par logement entier
`id, latitude, longitude, cellule_id, quartier, arrondissement, iris_code, accommodates, bedrooms, beds, parking, lave_linge, arrivee_autonome, prix_nuit, prix_impute, revenu_an, revenu_an_90_nuits, depasse_90_nuits, actif, hote_particulier, nb_annonces_hote, categorie_licence, review_scores_rating, review_scores_location, nb_alimentation_300m, nb_partenaires_cles_300m, nb_partenaires_linge_500m, nb_stations_400m, distance_station_m, dans_secteur_plu`

Filtres de l'application (D) et colonnes utilisées :
- **Prioritaires :** arrondissement ou quartier (`arrondissement`, `quartier`), revenu annuel plafonné à 90 nuits en curseur min-max (`revenu_an_90_nuits`), statut de licence (`categorie_licence`), dépasse 90 nuits (`depasse_90_nuits`), arrivée autonome (`arrivee_autonome`), chambres, lits, parking (`bedrooms`, `beds`, `parking`).
- **Bonus si le temps le permet :** commerce partenaire proche (`nb_partenaires_cles_300m > 0`), station proche (`distance_station_m`), capacité (`accommodates`), lave-linge (`lave_linge`), note minimale (`review_scores_rating`), part de DPE F-G de la zone (`pct_dpe_f_g` de `gold/zones`).

Toutes ces colonnes existent déjà dans `clean/annonces` : B les recopie telles quelles dans `gold/annonces_indicateurs`.

**`gold/zones`** — une ligne par zone (`type_zone` = `quartier` ou `cellule_250m`)
`zone_id, type_zone, nom, latitude, longitude, surface_km2, logements_actifs, prospects, revenu_total, revenu_total_90_nuits, commission_20, commission_25, partenaires_possibles, partenaires_attendus, distance_station_mediane_m, densite_km2, pct_dpe_f_g, prix_m2_median, rendement_brut, pct_residences_secondaires, part_secteur_plu`

**Taux d'acceptation des partenaires :** `partenaires_attendus` de `gold/zones` est calculé à 10 % dans les notebooks. L'application le recalcule à partir de `partenaires_possibles` (et, par logement, des commerces éligibles dans le rayon) avec le taux choisi par l'utilisateur : le taux n'est jamais figé dans le Gold.

**`clean/points_interet`** — une ligne par lieu
`poi_id, source, nom, categorie, partenaire_possible, service_partenaire, horaires, latitude, longitude, cellule_id`

## Planning (mercredi 16 et jeudi 17)

| Heure | A | B | C | D |
|---|---|---|---|---|
| 0 h – 0 h 30 | Installation, lecture des notebooks 02 et de `CONTEXTE.md`, validation des contrats | | | |
| 0 h 30 – 4 h | Nettoyage annonces | Stations, puis lieux | Contexte, puis zones | Application sur données brutes |
| 4 h | **Point d'équipe (15 min) : tables `clean/` livrées** | | | |
| 4 h – 6 h 30 | H1, H3 | Voisinage (jointure spatiale) | Scores par zone | Groupes de X logements, tableau presse |
| 6 h 30 | **Point d'équipe : Gold livré** | | | |
| 6 h 30 – 8 h | Graphiques, contrôles du Gold | H2, schéma d'architecture | sensibilité, top 10 | Application sur le Gold, vidéo de secours |

**Jeudi 17 :** matin, diapositives (chacun ses diapositives dans le gabarit de D) ; après-midi, PDF et deux répétitions chronométrées (15 min). **Vendredi 18, 8 h :** dépôt du code et du PDF.

## Répartition orale validée - Simon, Amine, Yassine, Mehdi

**Attendus du support :** slides lisibles et graphiques, flux de traitement et choix des sources, information nouvelle créée par les croisements, résultats interprétés et apport métier. Les comparaisons H2 restent descriptives ajustées ; le scoring est une aide à la décision. Voir le [fil conducteur détaillé](presentation/deroule_oral.md#fil-conducteur--comment-la-donnée-devient-une-décision).


Les responsabilités de développement A/B/C/D restent inchangées. Ce déroulé remplace l'ancien ordre de passage et les anciennes attributions de diapositives. Détail et transitions : [déroulé oral](presentation/deroule_oral.md).

| Ordre | Sujet | Intervenant | Durée |
| --- | --- | --- | --- |
| 1 | Introduction, problème, enjeux | Simon | 1 min 15 |
| 2 | Choix des bases de données | Amine | 1 min 15 |
| 3 | Pipeline, traitements, données gardées/écartées et problèmes rencontrés | Amine | 2 min |
| 4 | Hypothèses H1 à H3 | Simon | 1 min 45 |
| 5 | Scoring, densité, groupes et zones | Yassine | 2 min 30 |
| 6 | Démonstration : statique et dynamique | Mehdi | 3 min |
| 7 | Interprétation des résultats et raisons des recommandations | Mehdi | 1 min 45 |
| 8 | Conclusion générale | Yassine | 1 min |

**Total : 14 min 30 + 30 s de marge.** Temps par personne : Simon 3 min, Amine 3 min 15, Yassine 3 min 30, Mehdi 4 min 45.

Les pages 1-2 du support B servent à Amine ; la page 3 (H2) est transmise à Mehdi pour l'interprétation. Les anciennes mentions de diapositives par rôle dans le planning initial ne définissent plus l'ordre oral.

## Règles de travail

- Après chaque étape, mettre à jour le README et la répartition des tâches : livrables, effectifs, vérifications, limites et prochaine action. Distinguer « exécuté localement », « committé » et « poussé ».
- Commentaires en français : objectif en haut de chaque notebook, une courte phrase avant chaque étape clé.
- Spark pour le nettoyage et les traitements (exigence du cours) ; pandas seulement pour les petits résultats à tracer.
- Pas d'UDF Python quand une fonction Spark existe.
- Chaque notebook lit ses entrées en Parquet et écrit ses sorties en Parquet, rien d'autre.
- Les hypothèses (10 % de partenaires, commission 20/25 %, 90 nuits) sont des paramètres en haut des notebooks, jamais des valeurs écrites en dur au milieu du code.
