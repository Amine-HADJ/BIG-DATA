# Datathon Big Data — Portefeuilles locatifs pour conciergeries

Prototype d’aide à la décision pour les conciergeries de location de courte durée à Paris. Le service vise à rechercher plusieurs groupes d’appartements répondant à des contraintes de proximité, de caractéristiques, de services et de revenu locatif mensuel simulé.

Le projet est réalisé dans le cadre du Datathon CPE Lyon, avec une équipe de quatre personnes et un périmètre de réalisation de dix heures. **Spark est utilisé pour le nettoyage et les traitements de données.**

> **État au 16 décembre 2026 :** dix sources sont téléchargées, versionnées et importées avec Spark (`notebooks/01_import`). Chaque source a son notebook d’exploration exécuté (`notebooks/02_exploration`). Les notebooks de nettoyage, de Gold et d’analyse sont prêts à remplir, l’application Streamlit affiche déjà la carte. La répartition du travail est dans [ORGANISATION.md](ORGANISATION.md) et l’approche retenue est décrite en fin de document : [Reformulation et approche proposée](#reformulation-et-approche-proposée).

## Besoin métier

Une conciergerie souhaite constituer un portefeuille de logements regroupés géographiquement afin de faciliter leur gestion et de disposer de services utiles aux voyageurs à proximité.

La recherche cible les paramètres suivants :

| Paramètre | Attendu |
| --- | --- |
| Secteur | Quartier ou zone de recherche à Paris |
| Logements | Exactement **X appartements** dans un rayon de **Y mètres** |
| Caractéristiques | Mode de location, type de bien, capacité, chambres et équipements, dont le parking |
| Commerces | Nombre minimal par catégorie : alimentation, restauration, laverie, etc., avec des rayons configurables |
| Transports | Nombre minimal d’arrêts ou stations dans un rayon configurable |
| Bagages | Présence de consignes explicitement renseignées, si demandée |
| Objectif financier | Montant mensuel cible **S**, avec une règle de rapprochement à préciser |
| Commission | Simulation du revenu brut de gestion à **20 % ou 25 %** |

Le résultat cible est une liste de groupes avec une carte, les appartements retenus, les distances, les services disponibles, les hypothèses financières et les critères de classement.

Les annonces sont des observations de marché : elles ne constituent pas une liste de propriétaires recherchant une conciergerie ou de mandats disponibles.

## Périmètre et conventions de calcul

### Groupes géographiques

Le terme **cluster** désigne ici un groupe de logements satisfaisant des contraintes métier. Il n’implique pas l’utilisation de K-means.

La convention proposée pour le prototype est de sélectionner un logement comme **point d’ancrage**, puis de rechercher les autres logements dans le rayon demandé. Deux logements d’un même groupe peuvent donc être distants de presque deux fois ce rayon. Cette convention reste à valider avant l’implémentation.

- Les distances seront calculées à vol d’oiseau, en mètres, et non comme des temps de marche.
- Le rayon des commerces et celui des transports seront indépendants du rayon des logements.
- Les services seront comptés par lieu distinct autour de l’ancrage ; l’accessibilité depuis chaque appartement devra rester visible.
- Un appartement ne pourra apparaître qu’une fois dans un groupe. Plusieurs propositions pourront partager des appartements.
- Les groupes identiques obtenus depuis plusieurs ancrages devront être dédoublonnés.
- Une recherche sans résultat ne devra pas élargir silencieusement les critères.

Pour tenir le délai, le moteur visera les meilleures propositions trouvées sur un périmètre limité. L’énumération exhaustive des combinaisons et la garantie d’un optimum global ne font pas partie du prototype.

### Simulation financière

L’hypothèse de travail est que **S représente le revenu locatif mensuel brut cible du groupe, avant commission**. Elle doit être confirmée avant de fixer le classement.

```text
Revenu mensuel simulé d’un logement
    = prix affiché par nuit × nombre de nuits louées supposé

Revenu mensuel simulé du groupe
    = somme des revenus simulés des logements

Commission brute simulée
    = revenu mensuel simulé du groupe × taux de commission
```

Le nombre de nuits louées sera une hypothèse saisie et affichée, pas une réservation déduite d’un calendrier. La commission brute ne représente pas un bénéfice après charges.

Une proximité avec S, assortie d’une tolérance configurable, sera plus utile qu’une égalité stricte. La possibilité d’un seuil minimal reste à arbitrer. Les critères de tri envisagés sont l’écart à S, la commission simulée, la compacité et la couverture des services.

**Les prix observés portent actuellement le symbole `$`.** La conversion du texte en nombre ne convertit pas la devise. La devise doit être confirmée avant toute restitution monétaire ou agrégation avec d’autres montants.

## Données et provenance

Les fichiers bruts ont été acquis le **15 décembre 2026**. Les volumes ci-dessous décrivent cette acquisition, pas une base mise à jour en temps réel.

| Source | Fichier local dans `data/raw/` | Volume observé | Périmètre et licence enregistrée |
| --- | --- | ---: | --- |
| [Inside Airbnb](https://insideairbnb.com/get-the-data/) | `airbnb/listings.csv.gz` | 77 149 annonces | Paris, publication de septembre 2026 ; CC BY 4.0 |
| [Ville de Paris](https://opendata.paris.fr/explore/dataset/quartier_paris/) | `geography/quartiers_paris.geojson` | 80 quartiers | Quartiers administratifs ; ODbL |
| [Apur — BDCOM](https://www.apur.org/fr/open-data-cartes/open-data/base-donnees-commerces-parisiens) | `commerce/bdcom_2023.geojson` | 60 845 enregistrements | Commerces parisiens, millésime 2023 ; ODbL |
| [Île-de-France Mobilités](https://prim.iledefrance-mobilites.fr/fr/jeux-de-donnees/arrets-lignes) | `transport/arrets_lignes_idfm.csv` | 74 974 associations arrêt–ligne | Ensemble de l’Île-de-France ; ODbL |
| [OpenStreetMap / Overpass](https://www.openstreetmap.org/copyright) | `services/osm_services_paris.json` | 63 922 éléments | Paris et marge périphérique ; ODbL |
| [Ville de Paris — PLU](https://opendata.paris.fr/explore/dataset/plub_hebtour/) | `geography/plu_hebergements_touristiques.geojson` | 12 polygones | Secteur d’encadrement des hébergements touristiques ; ODbL |
| [INSEE — contours IRIS](https://public.opendatasoft.com/explore/dataset/georef-france-iris/) | `geography/iris_paris.geojson` | 992 IRIS | Paris ; Licence Ouverte |
| [ADEME — DPE logements existants](https://data.ademe.fr/datasets/dpe03existant) | `dpe/dpe_logements_paris.csv` | 874 781 DPE | Paris, juillet 2021 à décembre 2026 ; Licence Ouverte |
| [DVF géolocalisées](https://files.data.gouv.fr/geo-dvf/latest/csv/) | `dvf/dvf_75_2021.csv.gz` … `dvf_75_2025.csv.gz` | 420 058 lignes | Paris, 2021 à 2025 ; Licence Ouverte |
| [INSEE — logement 2022 par IRIS](https://www.insee.fr/fr/statistiques/8647012) | `insee/base-ic-logement-2022.CSV` | 992 IRIS parisiens | Recensement 2022 ; Licence Ouverte |

Le total téléchargé est d’environ **300 Mo** (57 Mo une fois en Parquet). Les fichiers bruts et le Parquet brut sont versionnés dans Git pour que toute l’équipe parte des mêmes données ; aucun fichier ne dépasse la limite de 100 Mo de GitHub. Les cinq dernières sources sont téléchargées par `scripts/download_extra_datasets.py`.

- [Manifeste des sources](data/raw/sources.json) : URL exactes, dates, licences, métadonnées, requêtes et empreintes SHA-256.
- [Contrôles des données](data/checks.json) : comptages et couverture des champs utilisés par le projet.
- Les libellés des codes d’activité Apur sont conservés dans les domaines de champs de `layer_schema`, dans le manifeste.
- La date de publication Airbnb ne doit pas être confondue avec `last_scraped` : les annonces téléchargées indiquent des collectes du 17 au 24 septembre 2026.

### Limites identifiées

| Constat vérifié | Conséquence pour le traitement |
| --- | --- |
| 43 537 annonces ont un prix renseigné, sur 77 149 | Convertir et valider les montants avant de déterminer l’éligibilité financière ; ne pas remplacer les absences par zéro |
| Aucun doublon d’identifiant Airbnb et aucune coordonnée absente ou hors des bornes mondiales dans les contrôles initiaux | Conserver ces contrôles ; cela ne prouve pas l’exactitude des positions |
| Aucun champ dédié à la superficie ou au nombre total de pièces | Ne pas inventer ces critères ; utiliser les chambres, la capacité et les équipements disponibles |
| Les équipements sont stockés sous forme de texte JSON | Parser la liste et distinguer, notamment, parking gratuit, payant et informations inconnues |
| Les coordonnées Airbnb peuvent être approximatives | Présenter les résultats à 250 mètres comme une sélection fondée sur les positions publiées |
| Les transports comportent 35 525 identifiants d’arrêt distincts pour 74 974 lignes | Ne pas compter chaque association comme une station ; traiter les lignes, quais et regroupements |
| OpenStreetMap contient 31 éléments explicitement étiquetés pour les bagages | Ce n’est ni un inventaire exhaustif, ni nécessairement 31 établissements distincts, ni une liste de partenaires commerciaux |
| Les sources ont des millésimes différents et des couvertures différentes | Afficher les dates ; filtrer le périmètre et éviter les doubles comptes entre Apur et OpenStreetMap |

Le calendrier et les avis Airbnb ne sont pas téléchargés dans le périmètre actuel. Aucun revenu locatif réalisé ni taux d’occupation réel n’est démontré par ces fichiers.

## Architecture cible

```mermaid
flowchart LR
    A[Sources publiques] --> B[RAW : fichiers et manifeste]
    B --> C[Spark : nettoyage et contrôles]
    C --> D[CLEAN : tables Parquet]
    D --> E[Spark : proximités et enrichissement]
    E --> F[GOLD : tables pour la recherche]
    F --> G[Moteur de recherche sous contraintes]
    G --> H[Classement des groupes]
    H --> I[Streamlit : cartes et résultats]
```

Les scripts d’acquisition et de contrôle initial utilisent la bibliothèque standard Python. Le nettoyage métier et les traitements de proximité sont prévus avec Spark. L’application consommera les résultats préparés sans relancer toute l’acquisition à chaque recherche.

### Étapes de la pipeline

| Couche | Responsabilité | État |
| --- | --- | --- |
| RAW | Télécharger, conserver les données sources et enregistrer leur provenance | Réalisé |
| Contrôles initiaux | Compter les lignes, examiner les identifiants et la couverture des champs | Réalisé, couverture partielle |
| Lecture Spark | Lire le CSV Airbnb compressé, avec gestion des champs multilignes | Exécuté dans le notebook |
| CLEAN | Sélectionner les colonnes, convertir les types, contrôler prix, équipements et géographie | À développer |
| Enrichissement | Harmoniser les services, dédoublonner les lieux et calculer les voisinages | À développer |
| GOLD | Exposer des tables stables au moteur de recherche | À développer |
| Recherche et interface | Construire les groupes, vérifier les contraintes et afficher les résultats | À développer |

### Contrat de données à définir pour GOLD

| Table envisagée | Granularité | Clé ou contrainte attendue |
| --- | --- | --- |
| `listings` | Une annonce par instantané | `(listing_id, snapshot_date)` unique |
| `points_of_interest` | Un lieu harmonisé | `poi_id` unique et provenance conservée |
| `listing_neighbors` | Une relation logement–voisin dans le rayon maximal préparé | Pas de logement lié à lui-même ; distance en mètres |
| `listing_services` | Une relation logement–service | Couple unique après dédoublonnage des lieux |

Les groupes dépendront de la recherche utilisateur ; ils ne correspondent pas à une partition unique et permanente de Paris. Les statistiques financières devront être calculées au niveau des logements, sans multiplication des montants par les jointures avec leurs services.

## Installation locale

### Prérequis

- **Python 3.12** : PySpark 3.5.2 ne fonctionne pas avec Python 3.13 ou 3.14.
- **JDK 17 ou 21** : Spark 3.5 ne démarre pas avec les versions plus récentes (`brew install openjdk@21`). Le paquet `conciergerie` choisit automatiquement Java 17 ou 21.
- **PyCharm** (interpréteur `.venv/bin/python`) ou VS Code avec les extensions Python et Jupyter.
- Accès réseau pour installer les dépendances et acquérir les sources publiques.

Depuis la racine du dépôt, vérifier que `python3` désigne la version attendue, puis créer l’environnement si nécessaire :

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

Les dépendances et contraintes de version sont déclarées dans [requirements.txt](requirements.txt). PySpark est fixé à **3.5.2** ; certaines autres dépendances utilisent des plages de versions. Il n’existe pas encore de fichier de verrouillage garantissant des installations strictement identiques.

### Télécharger et contrôler les sources

```bash
python scripts/download_datasets.py
python scripts/download_extra_datasets.py
python scripts/check_datasets.py
```

Les données étant versionnées, cette étape n’est utile que pour rafraîchir les sources. `download_extra_datasets.py` accepte des noms de sources (`plu iris dvf insee dpe`) pour n’en télécharger qu’une partie.

Le téléchargement peut prendre plusieurs minutes. Le script réutilise un fichier existant lorsque son empreinte correspond au manifeste et refuse d’écraser un fichier non reconnu. Il vérifie les certificats HTTPS et conserve les données brutes sans nettoyage métier.

**Vérifier la sortie du script et le manifeste :** un échec est enregistré et les autres sources continuent d’être traitées. Le code de sortie seul ne suffit pas à confirmer que les cinq acquisitions ont réussi.

Si le dépôt contient un manifeste mais pas les fichiers associés, le script signale une incohérence. Pour une nouvelle acquisition, archiver le manifeste précédent hors de `data/raw/sources.json` avant de relancer ; les sources étant évolutives, les nouveaux fichiers peuvent différer de l’acquisition décrite ici. Ne pas supprimer un manifeste pour masquer une empreinte différente sans en examiner la cause.

### Exécuter les notebooks

Ouvrir les notebooks de `notebooks/` dans l’ordre des numéros avec l’interpréteur `.venv`. Tous démarrent Spark avec le paquet local `conciergerie` (`src/conciergerie`, installé par `requirements.txt`). Le paquet est installé en mode standard pour que les imports ne dépendent pas de l’activation d’un fichier `.pth`. Ses chemins de données sont résolus depuis le dépôt source enregistré par pip, indépendamment du dossier de travail.

Après une modification du code dans `src/conciergerie`, réinstaller le paquet depuis la racine du dépôt, puis redémarrer les noyaux des notebooks concernés :

```bash
python -m pip install --no-deps --no-build-isolation .
```

Les imports utilisés par les notebooks restent :

- `creer_session_spark()` sélectionne Java 17 ou 21, utilise le Python de l’environnement pour les workers et démarre Spark en `local[*]`, avec 8 Go de mémoire driver et 8 partitions de shuffle ;
- les chemins (`RAW_DIR`, `PARQUET_DIR`, `CLEAN_DIR`, `GOLD_DIR`, `FIGURES_DIR`) sont calculés depuis la racine du dépôt, quel que soit le dossier d’exécution.

`01_import_donnees.ipynb` lit les dix sources et les écrit dans `data/raw_parquet/` (environ 1 minute). Les contrôles attendus sont 77 149 annonces, 60 845 commerces, 63 922 éléments OSM, 74 974 associations arrêt–ligne, 874 781 DPE et 420 058 lignes DVF.

L’application se lance depuis la racine avec `streamlit run app/app.py`.

## Organisation du dépôt

```text
.
├── README.md
├── ORGANISATION.md            # Rôles, contrats des tables Gold, planning
├── requirements.txt
├── pyproject.toml
├── app/app.py                 # Application Streamlit (carte + recommandation)
├── src/conciergerie/          # Chemins et session Spark communs
├── scripts/                   # Téléchargement et contrôle des sources
├── notebooks/
│   ├── 01_import/             # Import des dix sources
│   ├── 02_exploration/        # Une exploration par source, avec constats
│   ├── 03_nettoyage/          # RAW -> CLEAN
│   ├── 04_gold/               # Jointures spatiales et scores par zone
│   └── 05_analyses/           # Insights et graphiques
├── presentation/figures/      # Graphiques exportés
└── data/
    ├── checks.json
    ├── raw/                   # Sources et manifeste sources.json
    ├── raw_parquet/           # Sources en Parquet (notebook 01)
    ├── clean/                 # Sorties du nettoyage (hors Git)
    └── gold/                  # Tables finales (hors Git)
```

## Prochaines étapes et critères de validation

1. **Fixer les conventions métier** : point d’ancrage, services communs ou accessibles depuis chaque logement, définition de S et tolérance.
2. **Produire CLEAN** : conversions explicites, équipements interprétables, indicateurs d’éligibilité et motifs de rejet ; vérifier la devise.
3. **Préparer les services** : harmoniser les catégories et les transports, dédoublonner les lieux et conserver leur provenance.
4. **Calculer les proximités** : présélection géographique avant calcul des distances, sans produit cartésien complet sur Paris.
5. **Construire la recherche** : vérifier les contraintes obligatoires, générer des groupes de X logements et proposer des tris explicables.
6. **Livrer une démonstration** : carte, fiches des groupes, hypothèses financières visibles et cas sans résultat.

Les vérifications métier devront couvrir les identifiants uniques, les conversions invalides, les équipements inconnus, les distances en limite de rayon, les groupes dédoublonnés et l’absence de double comptage des services ou des revenus. Une vérification manuelle de quelques groupes servira à rapprocher les résultats de leurs données sources.

## Licences

Les attributions et conditions propres à Inside Airbnb, à la Ville de Paris, à l’Apur, à Île-de-France Mobilités, à OpenStreetMap, à l’ADEME, à la DGFiP (DVF) et à l’INSEE doivent être conservées lors de la réutilisation et de la diffusion des données.

## Reformulation et approche proposée

La recherche exacte de groupes de X logements est coûteuse (combinatoire) et ne produit pas d’analyse. Nous proposons de la garder comme fonctionnalité de l’application, mais de centrer le projet sur une question plus large : **où une conciergerie doit-elle s’implanter à Paris ?**

### Score d’opportunité par zone

Chaque zone (80 quartiers et grille de cellules de 250 m) reçoit un score construit sur quatre piliers, chacun ramené en rang centile de 0 à 100, puis pondéré (poids réglables dans l’application) :

| Pilier | Ce que l’on mesure | Sources |
| --- | --- | --- |
| Marché et prospects | Logements entiers actifs, hôtes qui n’ont qu’un logement, revenu avec et sans la règle des 90 nuits, commission à 20 % ou 25 % | Inside Airbnb |
| Commerces partenaires | Commerces pouvant garder des clés ou des bagages, laveries et pressings ; hypothèse : **10 % acceptent** | Apur, OSM |
| Accès et services | Distance au métro, RER et tram, commerces alimentaires et pharmacies à pied | IDFM, OSM, Apur |
| Densité | Logements actifs au km² : une équipe de ménage est plus rentable quand les logements sont proches | Inside Airbnb, quartiers, IRIS |

Le contexte réglementaire et immobilier complète le score : secteur PLU encadré, part de passoires énergétiques (DPE F et G, loi Le Meur), prix au m² et rendement brut pour le propriétaire (DVF), part de résidences secondaires (INSEE).

### Méthode

- Jointure spatiale par identifiant de cellule (latitude et longitude arrondies) sur les 9 cellules voisines, puis distance haversine avec les fonctions Spark : pas de produit cartésien ni d’UDF Python.
- Prix et revenus manquants (43,6 % des annonces) complétés par la médiane des logements comparables du même quartier, avec une colonne qui le signale.
- Recommandation dans l’application : filtres saisis, score pondéré, puis groupes de X logements construits de façon gloutonne dans un rayon d’au moins 300 m (les positions Airbnb sont floutées).

### Hypothèses à vérifier

1. Les prospects (hôtes à un seul logement) sont concentrés dans le nord-est : 79 % des hôtes à Ménilmontant contre 34 % à l’Élysée.
2. À taille et arrondissement égaux, les services proches augmentent le prix ou la note d’emplacement.
3. La règle des 90 nuits redistribue le marché : 53 % des logements actifs la dépassent aujourd’hui.
4. Certaines zones ont beaucoup de prospects mais peu de partenaires : c’est là qu’une conciergerie apporte le plus.

### Validation

Les résultats sont comparés à des chiffres publics : nombre d’annonces (AirDNA, Ville de Paris, Apur), part des logements au-delà de 90 et 120 nuits (presse spécialisée), commissions des conciergeries (Xerfi, sites des acteurs). La stabilité du classement est testée en faisant varier les poids et le taux d’acceptation des commerces.

## État du projet (mercredi 16 décembre, 12 h)

| Étape | Notebook | Responsable | État | Sortie |
| --- | --- | --- | --- | --- |
| Nettoyage des annonces | `03a` | A | fait | `clean/annonces` (68 161 logements, poussée) |
| Nettoyage des points d'intérêt | `03b` | B | fait | `clean/points_interet` (85 490 lieux, poussée) |
| Nettoyage des transports | `03c` | B | fait | `clean/stations` (3 589 arrêts, poussée) |
| Contexte et zones | `03d` | C | fait | `clean/zones` (80 quartiers + 1 690 cellules, poussée) |
| Gold des logements | `04a` | B | fait, contrôlé | `gold/annonces_indicateurs` (poussée, avec transports ferrés) |
| Gold des zones (version 1) | `04b` | C | fait | `gold/zones` (1 770 zones, 4 notes + score) |
| Marché, H1, H3 | `05a_marche_h1_h3` | A | fait | 4 figures |
| H2, H4 | `05b`, `05c` | B, C | à faire | |
| Simulation des clients | `06a` | A | client 1 fait (A1, A2) | `clients.py`, 2 figures |
| Application | `app/` | D | carte, filtres, groupes, taux de partenaires | branchée sur `clean/annonces` |

### Contrôle de `gold/annonces_indicateurs` (fait par A)

- 68 161 lignes, comme `clean/annonces`, et 68 161 `id` distincts : aucun logement perdu ni dupliqué.
- Toutes les colonnes du contrat sont présentes ; les colonnes de A sont identiques avant et après l'enrichissement.
- Valeurs manquantes : seulement celles héritées de A (notes absentes pour les 13 321 logements sans avis, 1 492 `beds`), plus 7 `iris_code` et 123 `zone_cellule_id` en bordure de Paris.
- **Corrigé :** `nb_stations_400m` comptait aussi les arrêts de bus (médiane de 17 à 400 m). `04a` ajoute `nb_stations_ferrees_400m` (médiane 2) et `distance_station_ferree_m` (médiane 208 m, maximum 2,3 km), à utiliser pour la note d'accès. Les tables clean de B et le Gold des logements sont poussés, `build/` est retiré du dépôt.

## Score pondéré selon les préférences du client

Le score n'est pas figé : il dépend de ce que veut le client (la conciergerie). Chaque zone (quartier ou cellule de 250 m) et chaque logement reçoivent une note de 0 à 100 sur chaque critère, puis :

```
score = Σ poids_i × note_i        avec Σ poids_i = 1
```

- **Les notes** sont stockées dans le Gold (`gold/zones`, `gold/annonces_indicateurs`) en **rang centile** (0 = pire zone de Paris, 100 = meilleure), pour que des critères d'unités différentes (euros, mètres, nombres de commerces) soient comparables.
- **Les poids ne sont jamais stockés** dans le Gold : ils décrivent un client et sont appliqués au moment du calcul (notebook de simulation, puis application).
- Le pilier partenaires est recalculé avec le taux d'acceptation choisi (`partenaires_possibles × taux`), comme dans l'application.

| Critère (note de 0 à 100) | Calcul | Table |
| --- | --- | --- |
| Marché | logements actifs, part d'hôtes particuliers, revenu médian avec la règle des 90 nuits | `gold/zones` |
| Partenaires | commerces éligibles × taux d'acceptation | `gold/zones` |
| Accès | stations à moins de 400 m, distance à la station la plus proche | `gold/zones` |
| Densité | logements actifs au km² | `gold/zones` |
| Contexte (option) | rendement brut DVF, part de résidences secondaires, malus secteur PLU | `gold/zones` |

### Feuille de route

1. **Un client simulé.** On écrit ses préférences sous forme de poids et de filtres, on calcule le score de toutes les zones, puis on sort son top 5 des zones et ses 10 logements à contacter, avec une explication (quels critères font monter la zone).
2. **Deux autres clients.** Mêmes données, poids différents : on montre que le classement change, et quelles zones restent en tête pour tous (zones robustes).
3. **Si le temps le permet : le processus dynamique.** Les poids deviennent des curseurs dans l'application, le score et la carte se recalculent en direct.

### Les trois clients simulés

| Client | Besoin | Marché | Partenaires | Accès | Densité | Filtres |
| --- | --- | --- | --- | --- | --- | --- |
| **1. Conciergerie touristique** | séjours courts de touristes, logements au pied du métro, du RER ou du tram | 0,35 | 0,10 | 0,40 | 0,15 | hôtes particuliers, logements actifs, durée minimale ≤ 3 nuits, station ferrée à moins de 400 m |
| **2. Conciergerie haut de gamme** | revenus élevés, voyageurs exigeants, bien desservi | 0,45 | 0,10 | 0,30 | 0,15 | revenu avec règle des 90 nuits ≥ 2 500 € / mois, note ≥ 4,7 |
| **3. Conciergerie sans agence** | remise des clés uniquement par des commerces partenaires ou l'arrivée autonome | 0,15 | 0,45 | 0,25 | 0,15 | arrivée autonome ou partenaire à moins de 300 m |

Le taux d'acceptation des commerces reste à 10 % pour les trois clients ; un test de sensibilité (5 %, 10 %, 20 %) vérifie que le top 5 tient.

## Répartition des tâches (de mercredi midi à jeudi soir)

Chaque tâche indique ce qu'elle lit, ce qu'elle produit et le critère qui permet de la déclarer terminée. Une tâche n'est finie que lorsqu'elle est **poussée sur `Yassine`** et que le notebook s'exécute de bout en bout.

### A — Simulation des clients (Yassine)

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| A1 | ✅ fait — Écrire les 3 profils de client : poids des 4 critères (somme = 1), filtres, taux d'acceptation | – | `src/conciergerie/clients.py` (`CLIENTS`, `score_pondere(poids, colonne)`, `condition_logements(client, colonne, taux)`, `logement_couvert(taux, colonne)` ; `colonne` = `F.col` avec Spark ou `df.__getitem__` avec pandas) | les poids de chaque client somment à 1 (`verifier_poids`) | mer. 14 h |
| A2 | ✅ fait — Client 1 (conciergerie touristique) : score de toutes les zones, top 5 des quartiers et des cellules, 10 logements à contacter (filtres du client, triés par score de leur cellule puis revenu) | `gold/zones`, `gold/annonces_indicateurs` | `notebooks/06_simulation/06a_simulation_clients.ipynb` section 1, carte du score | le top 5 est expliqué par ses notes (quel critère le porte) | mer. 17 h |
| A3 | Clients 2 et 3, comparaison des trois classements, zones en tête pour tous | idem | section 2, figure `clients_top5.png` | un tableau montre le rang des mêmes zones pour les 3 clients | jeu. 11 h |
| A4 | Sensibilité : poids ± 0,10, taux de 5, 10 et 20 % | idem | section 3 | on sait quelle part du top 5 reste stable | jeu. 14 h |
| A5 | Slides : le client, le marché (H1, H3, évolution), les 3 clients | figures de `05a` et `06a` | 4 slides | relues par l'équipe | jeu. 17 h |

### B — Gold des logements et H2

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| B1 | ✅ fait (A) — Pousser `clean/points_interet`, `clean/stations`, `gold/annonces_indicateurs` (`git add -f`) ; retirer `build/` et l'ajouter au `.gitignore` | – | tables sur la branche | un coéquipier lit les tables sans relancer `03b` à `04a` | mer. 13 h |
| B2 | ✅ fait (A) — Ajouter les transports ferrés seuls : `nb_stations_ferrees_400m`, `distance_station_ferree_m` | `clean/stations` | `04a`, `gold/annonces_indicateurs` | médiane de la distance au ferré entre 200 et 400 m | mer. 15 h |
| B3 | H2 : à taille et arrondissement égaux, les services proches augmentent-ils le prix ou la note d'emplacement ? (comparaison par quartiles de commerces et de distance au ferré) | `gold/annonces_indicateurs` | `05b_services_h2.ipynb`, 1 ou 2 figures | conclusion écrite, avec la taille des écarts | jeu. 12 h |
| B4 | Slides : architecture Raw → Clean → Gold et jointure spatiale par grille | – | 3 slides | relues | jeu. 17 h |

### C — Gold des zones et H4

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| C1 | `gold/zones` version 2 : notes de 0 à 100 en rang centile, la note d'accès calculée sur le ferré (après B2), `partenaires_possibles` gardé brut | `gold/annonces_indicateurs`, `clean/zones` | `04b`, `gold/zones` | les 4 notes vont de 0 à 100 ; aucune zone sans note ; poussé avec `git add -f` | mer. 18 h |
| C2 | Garder `score_opportunite` comme score « équipe » (poids égaux), sans en faire le seul score | idem | `04b` | documenté dans le notebook | mer. 18 h |
| C3 | H4 : zones avec beaucoup de prospects et peu de partenaires (quadrants note marché × note partenaires) | `gold/zones` | `05c_zones_h4.ipynb`, carte des quadrants | liste des quartiers concernés | jeu. 12 h |
| C4 | Slides : le score, le contexte réglementaire (PLU, DPE, DVF, résidences secondaires) | – | 3 slides | relues | jeu. 17 h |

### D — Application

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| D1 | Lire `gold/annonces_indicateurs` au lieu de `clean/annonces` (compteurs déjà calculés, pas de recalcul au démarrage) | `gold/annonces_indicateurs` | `app/donnees.py` | même nombre de logements affichés qu'avant | mer. 17 h |
| D2 | Couche « score des zones » sur la carte (couleur selon le score) | `gold/zones` | `app/app.py` | la carte affiche les quartiers ou les cellules colorés | jeu. 11 h |
| D3 | Choix « Client 1, 2, 3 » qui charge ses poids et ses filtres depuis `clients.py` (même calcul que A) | `src/conciergerie/clients.py` | `app/app.py` | le top 5 de l'appli est identique à celui de `06a` | jeu. 14 h |
| D4 | Étape 3 : curseurs de poids réglables en direct, score et carte recalculés | idem | `app/app.py` | bouger un curseur change le classement sans relancer | jeu. 17 h |
| D5 | Démonstration de 3 minutes (scénario écrit) et slides | – | 2 slides + scénario | répétée une fois | jeu. 18 h |

### Dépendances et points de rendez-vous

- **A2 et D1 dépendent de B1** (tables poussées). En attendant, chacun peut relancer `03b`, `03c` et `04a` en local.
- **C1 dépend de B2** (fait) pour la note d'accès. Attention : `04b` lit maintenant `clean/stations` de B, qui contient aussi les bus ; filtrer `mode != "Bus"` ou lire `distance_station_ferree_m` de `gold/annonces_indicateurs`.
- **Note partenaires du client :** avec des rangs centiles, le taux d'acceptation ne change pas `score_partenaires` de C. `06a` la remplace par la part des logements visés qui ont au moins 2 partenaires attendus à 300 m (`logement_couvert`), qui, elle, dépend du taux. D doit utiliser la même règle pour les curseurs (D3, D4).
- **Nouveau module `clients.py` :** si le paquet est installé en mode standard (`pip install .`), le réinstaller (`python -m pip install --no-deps --no-build-isolation .`) pour pouvoir l'importer.
- **D3 dépend de A1** : `clients.py` est la seule source des poids, pour que l'appli et le notebook donnent le même classement.
- **Points d'équipe :** mercredi 18 h (Gold définitifs), jeudi 14 h (résultats des clients et de l'appli), jeudi 18 h (répétition de la présentation, 15 minutes, ordre A, B, C, D).
