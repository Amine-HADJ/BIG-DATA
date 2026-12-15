# Datathon Big Data — Portefeuilles locatifs pour conciergeries

Prototype d’aide à la décision pour les conciergeries de location de courte durée à Paris. Le service vise à rechercher plusieurs groupes d’appartements répondant à des contraintes de proximité, de caractéristiques, de services et de revenu locatif mensuel simulé.

Le projet est réalisé dans le cadre du Datathon CPE Lyon, avec une équipe de quatre personnes et un périmètre de réalisation de dix heures. **Spark est utilisé pour le nettoyage et les traitements de données.**

> **État au 15 décembre 2026 :** les cinq sources sont téléchargées et contrôlées. L’environnement Python / Java / Spark fonctionne et le notebook charge 77 149 annonces Airbnb. Le nettoyage métier, la recherche de groupes et l’application restent à développer.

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
| [OpenStreetMap / Overpass](https://www.openstreetmap.org/copyright) | `services/osm_services_paris.json` | 63 920 éléments | Paris et marge périphérique ; ODbL |

Le total téléchargé est d’environ **125 Mo**. Les fichiers bruts sont exclus de Git ; le manifeste reste versionnable.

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

- **Python 3.12** : environnement utilisé et lecture Spark vérifiée avec Python 3.12.14.
- **JDK 17** : nécessaire au démarrage de Spark dans la configuration retenue.
- **VS Code**, avec les extensions Python et Jupyter pour exécuter le notebook.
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
python scripts/check_datasets.py
```

Le téléchargement peut prendre plusieurs minutes. Le script réutilise un fichier existant lorsque son empreinte correspond au manifeste et refuse d’écraser un fichier non reconnu. Il vérifie les certificats HTTPS et conserve les données brutes sans nettoyage métier.

**Vérifier la sortie du script et le manifeste :** un échec est enregistré et les autres sources continuent d’être traitées. Le code de sortie seul ne suffit pas à confirmer que les cinq acquisitions ont réussi.

Si le dépôt contient un manifeste mais pas les fichiers associés, le script signale une incohérence. Pour une nouvelle acquisition, archiver le manifeste précédent hors de `data/raw/sources.json` avant de relancer ; les sources étant évolutives, les nouveaux fichiers peuvent différer de l’acquisition décrite ici. Ne pas supprimer un manifeste pour masquer une empreinte différente sans en examiner la cause.

### Exécuter le notebook

Ouvrir [Projet.ipynb](Projet.ipynb), sélectionner le noyau `.venv` du projet et exécuter les cellules dans l’ordre depuis la racine du dépôt.

La configuration actuelle du notebook :

- sélectionne Java 17 avec `/usr/libexec/java_home`, spécifique à macOS ;
- importe `setuptools` avant les composants Spark utilisant `distutils` ;
- utilise le Python du noyau pour les workers ;
- démarre Spark en `local[4]`, avec 4 Go de mémoire driver et 8 partitions de shuffle ;
- vérifie les chemins, puis lit les annonces avec `header`, `multiLine` et `FAILFAST`.

Le contrôle de lecture attendu pour les fichiers acquis est **77 149 annonces**. Il ne garantit pas encore leur éligibilité aux recherches métier.

Après une modification de Java ou des paramètres de démarrage de Spark, redémarrer le noyau avant de réexécuter le notebook. Aucune commande de lancement d’application n’est fournie à ce stade : l’interface n’est pas encore implémentée.

## Organisation du dépôt

```text
.
├── README.md
├── LICENSE
├── requirements.txt
├── Projet.ipynb
├── scripts/
│   ├── download_datasets.py
│   └── check_datasets.py
└── data/
    ├── checks.json
    ├── raw/
    │   ├── sources.json
    │   ├── airbnb/
    │   ├── commerce/
    │   ├── geography/
    │   ├── services/
    │   └── transport/
    ├── clean/                 # Réservé aux sorties du nettoyage
    └── gold/                  # Réservé aux données préparées pour le service
```

Les répertoires `clean` et `gold` sont créés par le notebook mais ne contiennent pas encore de résultats sauvegardés. Le sujet pédagogique est également conservé à la racine du dépôt.

## Prochaines étapes et critères de validation

1. **Fixer les conventions métier** : point d’ancrage, services communs ou accessibles depuis chaque logement, définition de S et tolérance.
2. **Produire CLEAN** : conversions explicites, équipements interprétables, indicateurs d’éligibilité et motifs de rejet ; vérifier la devise.
3. **Préparer les services** : harmoniser les catégories et les transports, dédoublonner les lieux et conserver leur provenance.
4. **Calculer les proximités** : présélection géographique avant calcul des distances, sans produit cartésien complet sur Paris.
5. **Construire la recherche** : vérifier les contraintes obligatoires, générer des groupes de X logements et proposer des tris explicables.
6. **Livrer une démonstration** : carte, fiches des groupes, hypothèses financières visibles et cas sans résultat.

Les vérifications métier devront couvrir les identifiants uniques, les conversions invalides, les équipements inconnus, les distances en limite de rayon, les groupes dédoublonnés et l’absence de double comptage des services ou des revenus. Une vérification manuelle de quelques groupes servira à rapprocher les résultats de leurs données sources.

## Licences

Le code du dépôt est distribué sous [licence MIT](LICENSE). Cette licence ne remplace pas celles des datasets. Les attributions et conditions propres à Inside Airbnb, à la Ville de Paris, à l’Apur, à Île-de-France Mobilités et à OpenStreetMap doivent être conservées lors de la réutilisation et de la diffusion des données.
