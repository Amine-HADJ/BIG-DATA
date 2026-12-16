# Organisation de l'équipe — Datathon Conciergeries Paris

**Objectif :** dire à une conciergerie de location courte durée **où s'implanter à Paris**, avec un score d'opportunité par zone construit sur 4 piliers : marché et prospects, commerces partenaires (hypothèse : 10 % acceptent), accès et services, densité. On y ajoute le contexte réglementaire et immobilier (règle des 90 nuits, DPE, secteur PLU, prix DVF).

**Livrables :** code (notebooks PySpark + application Streamlit) et présentation PDF, à déposer **vendredi 18 décembre, 8 h**. Soutenance de 15 min + 5 min de questions, tout le monde parle.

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

| Rôle | Responsable | Notebooks / dossiers | Produit |
|---|---|---|---|
| A. Marché Airbnb | _à attribuer_ | `03a_nettoyage_annonces` | `clean/annonces` |
| B. Lieux et jointures spatiales | _à attribuer_ | `03b_nettoyage_points_interet`, `03c_nettoyage_transports`, `04a_voisinage_annonces` | `clean/points_interet`, `clean/stations`, `gold/annonces_indicateurs` |
| C. Contexte, scores et insights | _à attribuer_ | `03d_nettoyage_contexte`, `04b_scores_zones`, `05a_analyses_et_graphiques` | `clean/dpe`, `clean/dvf_ventes`, `clean/insee_iris`, `clean/zones`, `gold/zones`, figures |
| D. Application et démo | _à attribuer_ | `app/app.py` | carte interactive, recommandation, vidéo de secours |

Conseils : A et B sont sur le chemin critique (le Gold dépend d'eux). D démarre tout de suite sur les données brutes (l'application les affiche déjà) puis branche le Gold dès qu'il existe. C commence par le contexte, indépendant du reste.

## Contrats d'interface (tables Gold)

Les noms de colonnes ci-dessous sont fixés dès le matin : chacun peut coder contre eux sans attendre les autres.

**`gold/annonces_indicateurs`** — une ligne par logement entier
`id, latitude, longitude, cellule_id, quartier, arrondissement, iris_code, accommodates, bedrooms, prix_nuit, prix_impute, revenu_an, revenu_an_90_nuits, actif, hote_particulier, nb_annonces_hote, categorie_licence, review_scores_location, nb_alimentation_300m, nb_partenaires_cles_300m, nb_partenaires_linge_500m, nb_stations_400m, distance_station_m, dans_secteur_plu`

**`gold/zones`** — une ligne par zone (`type_zone` = `quartier` ou `cellule_250m`)
`zone_id, type_zone, nom, latitude, longitude, surface_km2, logements_actifs, prospects, revenu_total, revenu_total_90_nuits, commission_20, commission_25, partenaires_possibles, partenaires_attendus, distance_station_mediane_m, densite_km2, pct_dpe_f_g, prix_m2_median, rendement_brut, pct_residences_secondaires, part_secteur_plu, score_marche, score_partenaires, score_acces, score_densite, score_opportunite`

**`clean/points_interet`** — une ligne par lieu
`poi_id, source, nom, categorie, partenaire_possible, service_partenaire, horaires, latitude, longitude, cellule_id`

## Planning de demain (8 h)

| Heure | Tout le monde | A | B | C | D |
|---|---|---|---|---|---|
| 0 h – 0 h 30 | Installation, lecture des notebooks 02, validation des contrats | | | | |
| 0 h 30 – 4 h | | Nettoyage annonces | Nettoyage lieux + stations | Nettoyage contexte | Carte et formulaire sur données brutes |
| 4 h | Point d'équipe : tables `clean/` prêtes | | | | |
| 4 h – 6 h 30 | | Aide B sur la grille, contrôles | Voisinage (jointure spatiale) | Scores par zone | Recommandation (filtre, score pondéré, groupes de X logements) |
| 6 h 30 – 8 h | Intégration, graphiques, relecture | Insights marché | Contrôles de cohérence | Insights + comparaison presse | Application sur le Gold, vidéo de secours |

Jeudi : diapositives, PDF, répétition (15 min, chacun présente sa partie).

## Règles de travail

- Commentaires en français : objectif en haut de chaque notebook, une courte phrase avant chaque étape clé.
- Spark pour le nettoyage et les traitements (exigence du cours) ; pandas seulement pour les petits résultats à tracer.
- Pas d'UDF Python quand une fonction Spark existe.
- Chaque notebook lit ses entrées en Parquet et écrit ses sorties en Parquet, rien d'autre.
- Les hypothèses (10 % de partenaires, commission 20/25 %, 90 nuits) sont des paramètres en haut des notebooks, jamais des valeurs écrites en dur au milieu du code.
