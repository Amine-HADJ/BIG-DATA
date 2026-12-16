# Datathon Big Data — Portefeuilles locatifs pour conciergeries

Prototype d’aide à la décision pour les conciergeries de location de courte durée à Paris. Le service vise à rechercher plusieurs groupes d’appartements répondant à des contraintes de proximité, de caractéristiques, de services et de revenu locatif mensuel simulé.

Le projet est réalisé dans le cadre du Datathon CPE Lyon, avec une équipe de quatre personnes et un périmètre de réalisation de dix heures. **Spark est utilisé pour le nettoyage et les traitements de données.**

> **État au 16 décembre 2026 :** imports et explorations réalisés ; tables Clean des annonces, lieux et transports et Gold des logements disponibles. H2 est exécutée et vérifiée localement, avec deux figures et une analyse de sensibilité. Les profils clients et les interfaces sont décrits dans [app/README.md](app/README.md) ; l’état des livrables et la répartition actuelle figurent plus bas dans ce document et dans [ORGANISATION.md](ORGANISATION.md).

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

**Prix :** le [dictionnaire officiel Inside Airbnb](https://docs.google.com/spreadsheets/d/1iWCNJcSutYqpULSQHlNyGInUvHg2BoUGoNRIGa6Szc4/edit) indique une devise locale et précise que `$` est un artefact d’export : les prix parisiens sont en euros. H2 conserve un indice pour comparer les écarts relatifs ; ces prix restent des prix publiés, pas des montants encaissés.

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
| CLEAN | Sélectionner les colonnes, convertir les types, contrôler prix, équipements et géographie | Annonces, lieux, transports et zones disponibles ; contexte détaillé suivi par C |
| Enrichissement | Harmoniser les services, dédoublonner les lieux et calculer les voisinages | Réalisé dans 03b, 03c et 04a |
| GOLD | Exposer des tables stables au moteur de recherche | Tables logements et zones disponibles ; suivi détaillé ci-dessous |
| Recherche et interface | Construire les groupes, vérifier les contraintes et afficher les résultats | Implémentation partielle, intégration et validation selon tâches de D |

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

L’application se lance avec `python app/app.py` (ou le bouton Run de PyCharm sur `app/app.py`), qui démarre Streamlit tout seul ; `streamlit run app/app.py` marche toujours. Elle a deux pages : la **page principale** de D (`app/app.py` : carte, filtres, groupes de X logements au revenu proche de S) et **« Statique »** (A, `app/pages/1_Statique.py`) : le type de client (touristique, haut de gamme ou sans agence) avec ses poids et le tableau des filtres appliqués aux Airbnb (logements restants après chaque filtre), dont un filtre de lieu propre à la page : les 10 arrondissements avec le plus de séjours par km² pour le touristique (1er à 6e, 9e, 10e, 11e, 18e), les 20 quartiers les plus chers au m² (DVF) avec commerces, pharmacie et station à proximité pour le haut de gamme, les 20 quartiers où les logements ont le plus de partenaires possibles pour le sans agence ; le classement et **les 3 meilleurs groupes** de X logements (revenu et commission de chacun) ; choisir un groupe ne garde que ses logements, ses commerces et ses stations. Profils et paramètres : `src/conciergerie/clients.py` (`CLIENTS` : poids et filtres ; `CRITERES`, `SERVICES`, `TAUX_ACCEPTATION`, `COMMISSION`), et en haut de `app/pages/1_Statique.py` les filtres de lieu (`NB_ARRONDISSEMENTS_TOURISTIQUES`, `QUANTILE_PRIX_M2`, `SERVICES_MIN`, `STATION_MAX_M`, `QUANTILE_PARTENAIRES`). Pour comprendre « Statique » : sections « 2. CALCUL DES POIDS ET CLASSEMENT » (qui appelle `noter_pandas` de `src/conciergerie/clients.py`) et « 3. MÉTHODE DE REGROUPEMENT » (`former_groupes`). Ma version avec curseurs est gardée en local dans `app/_dynamique/`, ignoré par git.

## Organisation du dépôt

```text
.
├── README.md
├── ORGANISATION.md            # Rôles, contrats des tables Gold, planning
├── requirements.txt
├── pyproject.toml
├── app/app.py                 # Application Streamlit, page principale de D (carte, filtres, groupes)
├── app/pages/1_Statique.py  # Page de A : profil client en lecture seule, score, 3 groupes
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

## Soutenance - Répartition nominative

[Déroulé et transitions](presentation/deroule_oral.md), pour **14 min 30 de contenu + 30 s de marge** :

- **Simon :** introduction/problème/enjeux, puis hypothèses (3 min au total).
- **Amine :** choix des bases, pipeline, traitements et difficultés (3 min 15).
- **Yassine :** scoring, densité, groupes/zones, puis conclusion générale (3 min 30).
- **Mehdi :** démonstration statique/dynamique, puis interprétation des zones recommandées (4 min 45).

L'ordre exact alterne les intervenants : Simon → Amine → Simon → Yassine → Mehdi → Yassine. Les rôles techniques A/B/C/D restent distincts de cette répartition orale. Les pages 1-2 du support B reviennent à Amine ; H2 est interprétée par Mehdi.

## État du projet (16 décembre 2026)

| Étape | Notebook | Responsable | État | Sortie |
| --- | --- | --- | --- | --- |
| Nettoyage des annonces | `03a` | A | fait | `clean/annonces` (68 161 logements, poussée) |
| Nettoyage des points d'intérêt | `03b` | B | fait | `clean/points_interet` (85 693 enregistrements après correction locale, à pousser) |
| Nettoyage des transports | `03c` | B | fait | `clean/stations` (3 589 arrêts, poussée) |
| Contexte et zones | `03d` | C | fait | `clean/zones` (80 quartiers + 1 690 cellules, poussée) |
| Gold des logements | `04a` | B | fait, contrôlé | `gold/annonces_indicateurs` (poussée, avec transports ferrés, densité `nb_actifs_300m`, pharmacies et partenaires par type de commerce) |
| Gold des zones (version 1) | `04b` | C | fait | `gold/zones` (1 770 zones, 4 notes + score) |
| Marché, H1, H3 | `05a_marche_h1_h3` | A | fait | 4 figures |
| H2 — services, prix et note d'emplacement | `05b_services_h2` | B | exécuté et contrôlé localement ; à committer/pousser | 2 figures, conclusion, sensibilité avec chambres |
| H4 — zones à prospecter | `05c` | C | à faire selon la répartition | |
| Simulation des clients | `06a` | A | 3 clients et comparaison faits (A1 à A3), alignés sur `app/README.md` | `clients.py`, 3 figures |
| Application | `app/` | D, A | page principale (D, dynamique : profil, importance des critères de 0 à 5, score, top 5 des quartiers, carte, groupes) ; page « Statique » (A : 3 profils en lecture seule, score, 3 groupes et vue d'un groupe seul) | les deux pages lisent le Gold |

### Contrôle de `gold/annonces_indicateurs` (fait par A)

- 68 161 lignes, comme `clean/annonces`, et 68 161 `id` distincts : aucun logement perdu ni dupliqué.
- Toutes les colonnes du contrat sont présentes ; les colonnes de A sont identiques avant et après l'enrichissement.
- Valeurs manquantes : seulement celles héritées de A (notes absentes pour les 13 321 logements sans avis, 1 492 `beds`), plus 7 `iris_code` et 123 `zone_cellule_id` en bordure de Paris.
- **Corrigé :** `nb_stations_400m` comptait aussi les arrêts de bus (médiane de 17 à 400 m). `04a` ajoute `nb_stations_ferrees_400m` (médiane 2) et `distance_station_ferree_m` (médiane 208 m, maximum 2,3 km), à utiliser pour la note d'accès. Les tables clean de B et le Gold des logements sont poussés, `build/` est retiré du dépôt.

### Correction du rapprochement des pharmacies — 16 décembre 2026

`03b` compare désormais des clés de noms spécifiques aux pharmacies : termes génériques retirés, accents/ponctuation et St/Saint harmonisés, libellés inconnus traités comme absents. Les noms affichés restent inchangés. Même catégorie + nom compatible : 30 m maximum ; nom inconnu : 10 m maximum et un seul candidat admissible. Les noms différents ne sont pas fusionnés automatiquement.

**Impact :** 1 658 → **1 226 pharmacies** ; table POI finale **85 693 enregistrements**, dont les identifiants sont uniques. Ce total n'est pas un inventaire certifié d'établissements physiques : des doublons résiduels subsistent. La règle des noms inconnus est aussi plus prudente, ce qui peut conserver davantage de lignes dans d'autres catégories ; on ne cherche pas à forcer un total officiel.

Contrôles : 10 variantes de noms, quatre paires réelles et sept cas de rapprochement (distance, catégorie, inconnu unique/ambigu). `03b`, `03c`, `03d`, `04a`, `04b`, H2 et `06a` ont été réexécutés. Les tables Clean/Gold, figures et supports B sont régénérés localement ; redémarrer Streamlit pour vider ses caches. La modification utilisateur de `03a` est conservée et n'a pas été exécutée ni modifiée par cette correction.

### H2 — Services proches, prix et note d'emplacement (B)

[Notebook exécuté](notebooks/05_analyses/05b_services_h2.ipynb) : 27 069 logements actifs avec prix publié ; 25 470 conservés sur un support commun de 107 strates arrondissement × capacité (1 599 exclus faute de support). Quartiles calculés à l'intérieur des strates, mêmes poids de strates pour les quatre groupes ; prix géométrique en indice pour comparer les écarts relatifs.

| Comparaison Q4 / Q1 | Prix ajusté | Note d'emplacement (points sur 5) | Sensibilité avec chambres : prix / note |
| --- | ---: | ---: | --- |
| Plus de commerces alimentaires et pharmacies à 300 m | −3,12 % | −0,009 | −2,92 % / −0,008 |
| Transport ferré plus proche | +0,79 % | −0,002 | +1,67 % / −0,004 |

Le contrôle supplémentaire des chambres porte sur 22 380 annonces et 133 strates. **H2 n'est pas soutenue comme affirmation générale** : aucune prime systématique de prix et de note ne ressort de ces comparaisons. Il s'agit d'associations descriptives, sans effet causal ni conclusion de significativité ; la capacité n'est pas la surface et les autres caractéristiques ne sont pas toutes contrôlées.

Figures : [commerces](presentation/figures/h2_commerces_prix_note.png), [transport ferré](presentation/figures/h2_transports_prix_note.png). Les calculs Spark ont été reproduits indépendamment en pandas ; les figures ont été inspectées visuellement. Livrables locaux, pas encore commit/push dans cette étape. **Partie B prête localement :** [trois diapositives PDF](presentation/partie_b/partie_b_donnees_jointures_h2.pdf) et [guide oral/passation](presentation/partie_b/oral_et_passation.md), avec source régénérable. Restent relecture équipe, intégration au support collectif, répétition chronométrée et commit/push. Les sauvegardes `data/backups/` sont exclues de Git.

## Score selon le profil du client

La méthode détaillée est dans [`app/README.md`](app/README.md) (spécification de D) ; [`src/conciergerie/clients.py`](src/conciergerie/clients.py) en est la **seule implémentation**, utilisée par le notebook `06a` (Spark) et par l'application (pandas). Un contrôle de `06a` vérifie que les deux donnent les mêmes scores.

1. **Filtrer :** filtres communs (logement actif, numéro d'enregistrement valide, prix publié), puis filtres du profil.
2. **Noter :** 5 critères, chacun ramené à un rang de 0 à 100 **parmi les logements retenus**.
3. **Pondérer :** `score = Σ poids × note / 100`, les poids d'un profil somment à 100.
4. **Dézoomer :** score moyen par quartier (au moins 20 logements retenus) pour savoir où s'implanter ; les groupes de X logements sont formés dans l'application.

| Critère | Mesure (`gold/annonces_indicateurs`) |
| --- | --- |
| Transports | `distance_station_ferree_m` (plus courte = mieux) |
| Revenu | `revenu_an_90_nuits / 12` |
| Commerces | `nb_alimentation_300m + nb_pharmacies_300m` |
| Partenaires | selon le service : `nb_cles_<type>_300m` + `nb_pharmacies_300m` + `nb_partenaires_linge_500m` |
| Densité | `nb_actifs_300m` |

### Les trois clients simulés

| Client | Besoin | Transports | Revenu | Commerces | Partenaires | Densité | Filtres du profil | Logements retenus |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| **1. Touristique** | courts séjours, voyageurs sans voiture | **50** | 15 | 10 | 15 | 10 | 0 ou 1 chambre, arrivée autonome, séjour minimum ≤ 3 nuits | 6 293 |
| **2. Haut de gamme** | logements qui rapportent beaucoup | 20 | **50** | 10 | 5 | 15 | note ≥ 4,7 | 16 406 |
| **3. Sans agence** | pas de local : les commerces gardent les clés | 15 | 15 | 5 | **50** | 15 | arrivée autonome ou logement couvert (≥ 2 partenaires attendus = partenaires à 300 m × taux) | 20 791 (clés) |

Le taux d'acceptation des commerces (10 % par défaut) n'agit que sur le filtre du profil sans agence ; la commission est fixée à 25 %.

**Service confié aux commerces partenaires** (`SERVICES` dans `clients.py`, choisi dans l'application) : **remise de clés** (commerces éligibles et toutes les pharmacies à 300 m, plus laveries à 500 m) ; **dépôt de bagages** (pareil, mais les restaurants ne comptent que pour 25 %, réglable) ; **aucun** (le critère partenaires est retiré et son poids est réparti sur les autres critères au prorata ; le profil sans agence ne garde alors que les logements à arrivée autonome).

### Feuille de route

1. **Un client simulé** (fait) : client touristique, top 5 des quartiers et 10 logements à contacter. Top 5 : Bonne-Nouvelle, Faubourg-Montmartre, Porte-Saint-Martin, Arts-et-Métiers, Porte-Saint-Denis, identique à celui de l'application.
2. **Deux autres clients** (fait) : Bonne-Nouvelle est premier pour les trois ; le haut de gamme préfère le Marais, le touristique et le sans agence le nord des 9e et 10e (figure `clients_comparaison_rangs.png`).
2 bis. **Premier test statique dans l'interface** (fait) : page « Statique » (`app/pages/1_Statique.py`), avec les profils touristique et haut de gamme en lecture seule, le top 5 des quartiers, la carte des scores et les 3 meilleurs groupes de X logements, chacun affichable seul.
3. **Processus dynamique** : profils et poids réglables dans l'application.

### Rôle de `gold/zones` (C)

Le score des clients se calcule par logement et n'utilise plus les notes de `gold/zones`. La table reste utile pour le **contexte** (DPE, prix au m², rendement brut, résidences secondaires, secteur PLU), pour **H4** et pour les **noms des quartiers**. `score_opportunite` reste le score « équipe » par zone, à présenter comme vue d'ensemble.

## Répartition des tâches (de mercredi midi à jeudi soir)

Chaque tâche indique ce qu'elle lit, ce qu'elle produit et le critère qui permet de la déclarer terminée. Une tâche n'est finie que lorsqu'elle est **poussée sur `Yassine`** et que le notebook s'exécute de bout en bout.

### A — Simulation des clients (Yassine)

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| A1 | ✅ fait — Profils, critères, filtres et score dans `clients.py`, alignés sur `app/README.md` | `gold/annonces_indicateurs` | `src/conciergerie/clients.py` (`CLIENTS`, `CRITERES`, `condition_logements`, `noter_spark`, `noter_pandas`) | Spark et pandas donnent les mêmes scores (contrôle dans `06a`) | mer. 14 h |
| A2 | ✅ fait — Client 1 (touristique) : top 5 des quartiers, 10 logements à contacter, contributions des critères, carte | idem | `06a` section 2, `client1_top5_quartiers.png`, `client1_carte_score.png` | le top 5 est expliqué par ses notes | mer. 17 h |
| A3 | ✅ fait — Clients 2 et 3, comparaison des trois classements, service clés ou bagages | idem | `06a` section 3, `clients_comparaison_rangs.png` | un tableau montre le rang des mêmes quartiers pour les 3 clients | jeu. 11 h |
| A3 bis | ✅ fait — Page « Statique » (deuxième page de l'application, celle de D reste la principale) : 3 profils en lecture seule (filtres et poids), classement, filtres de lieu (arrondissements touristiques, quartiers chics avec services, quartiers riches en partenaires) et tableau des filtres avec logements restants, top 3 des groupes de X logements avec revenu et commission (indicateurs du groupe 1 qui suivent X), vue d'un groupe seul avec ses commerces et stations | `clients.py`, Gold | `app/pages/1_Profils_clients.py` | même top 5 que `06a` pour les 3 profils | mer. 15 h |
| A4 | Sensibilité : poids ± 10 points, taux de 5, 10 et 25 % | idem | `06a` section 4 | on sait quelle part du top 5 reste stable | jeu. 14 h |
| A5 | Slides : le client, le marché (H1, H3, évolution), les 3 clients | figures de `05a` et `06a` | 4 slides | relues par l'équipe | jeu. 17 h |

### B — Gold des logements et H2

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| B1 | ✅ fait (A) — Tables clean et Gold poussées, `build/` retiré | – | tables sur la branche | lisibles sans relancer `03b` à `04a` | mer. 13 h |
| B2 | ✅ fait (A) — Transports ferrés seuls et densité : `nb_stations_ferrees_400m`, `distance_station_ferree_m`, `nb_actifs_300m` | `clean/stations`, `clean/annonces` | `04a`, `gold/annonces_indicateurs` | médiane du ferré à 208 m, densité médiane 182 | mer. 15 h |
| B3 | ✅ fait (A) — Ajouter les pharmacies aux commerces du quotidien (`nb_pharmacies_300m`) et les partenaires par type de commerce (`nb_cles_<type>_300m`) | `clean/points_interet` | `04a` | colonne présente, sans valeur manquante | mer. 17 h |
| B4 | ✅ réalisé et vérifié localement — H2 : association entre services, prix et note, par arrondissement/capacité ; sensibilité avec chambres | `gold/annonces_indicateurs` | `05b_services_h2.ipynb`, 2 figures | exécution complète, calcul indépendant concordant, conclusion écrite ; reste commit/push et relecture équipe | jeu. 12 h |
| B5 | ✅ préparé et vérifié localement — sources, pipeline, jointures par grille et résultat H2 | Gold et notebook H2 exécuté | `presentation/partie_b/` : PDF de 3 pages, oral et générateur | pages inspectées ; restent intégration au PDF collectif, répétition et commit/push | jeu. 17 h |

### C — Gold des zones et H4

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| C1 | `04b` : lire `gold/annonces_indicateurs` (B) au lieu de recalculer stations et partenaires ; accès sur `distance_station_ferree_m` (`clean/stations` contient aussi les bus) | `gold/annonces_indicateurs`, `clean/zones` | `gold/zones` | notes de 0 à 100 ; poussé avec `git add -f` | mer. 18 h |
| C2 | H4 : quartiers avec beaucoup de prospects et peu de partenaires ou de professionnels | `gold/zones` | `05c_zones_h4.ipynb`, carte | liste des quartiers concernés | jeu. 12 h |
| C3 | Contexte des quartiers recommandés aux 3 clients (DPE, prix au m², rendement, PLU) | `gold/zones`, top 5 de `06a` | tableau dans `05c` | chaque quartier du top 5 a son contexte | jeu. 14 h |
| C4 | Slides : contexte réglementaire et immobilier, H4 | – | 3 slides | relues | jeu. 17 h |

### D — Application

| # | Tâche | Lit | Produit | Terminé quand | Pour |
| --- | --- | --- | --- | --- | --- |
| D1 | ✅ fait — Spécification des profils, filtres, poids et groupes | – | `app/README.md` | – | mer. 12 h |
| D2 | ✅ fait — Lire `gold/annonces_indicateurs` au lieu de `clean/annonces` | `gold/annonces_indicateurs` | `app/donnees.py` | même nombre de logements affichés qu'avant | mer. 17 h |
| D4 | ✅ fait — Score de `clients.py` dans la page principale : groupes au meilleur score, revenu minimum S facultatif, sans logement commun. Reste possible : utiliser la même fonction de groupes dans « Statique » | idem | `app/app.py`, `app/pages/1_Statique.py` | 3 groupes sans logement commun, ou message clair | jeu. 14 h |
| D5 | ✅ fait sur la page principale — Importance des critères de 0 à 5, transformée en poids (`poids_depuis_notes`), et taux d'acceptation pour le profil sans agence. Le choix du service n'y est pas | idem | `app/app.py` | bouger un curseur change le classement sans relancer | jeu. 17 h |
| D6 | Démonstration de 3 minutes (scénario écrit) et slides | – | 2 slides + scénario | répétée une fois | jeu. 18 h |

### Dépendances et points de rendez-vous

- **D3 à D5 dépendent de `clients.py`** : c'est la seule source des profils. Un changement de poids ou de filtre se fait là, puis on relance `06a`.
- **C1 dépend de B2** (fait).
- **Nouveau module `clients.py` :** si le paquet est installé en mode standard (`pip install .`), le réinstaller (`python -m pip install --no-deps --no-build-isolation .`) pour pouvoir l'importer.
- **Points d'équipe :** mercredi 18 h (Gold définitifs), jeudi 14 h (résultats des clients et de l'appli), jeudi 18 h (répétition de la présentation, 15 minutes, ordre A, B, C, D).
