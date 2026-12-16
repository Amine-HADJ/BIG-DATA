# Application : profils, filtres, poids et algorithme

Ce document décrit comment l'application doit recommander des logements à une conciergerie : trois profils d'agence, leurs filtres, leurs poids et la construction des groupes.

> **État : deux pages.** Page principale `app/app.py` (D, version dynamique) : profil, importance des critères notée de 0 à 5, filtres modifiables, 5 meilleurs quartiers, carte et groupes au meilleur score, avec un revenu minimum S facultatif. Page « Statique » `app/pages/1_Statique.py` (A, version statique) : 3 profils en lecture seule, classement par score (section « 2. CALCUL DES POIDS ET CLASSEMENT », qui appelle `clients.noter_pandas`) et les 3 meilleurs groupes sans logement commun (section « 3. MÉTHODE DE REGROUPEMENT », `former_groupes` : le centre et ses X − 1 voisins au meilleur score, sans revenu cible pour l'instant).
>
> **Les filtres et les poids ci-dessous sont plus récents que la version statique** : les profils `CLIENTS` de [`clients.py`](../src/conciergerie/clients.py), la page « Statique » et le notebook `06a` utilisent encore la version précédente (voir [Reste à aligner](#reste-à-aligner)).

## Principe

On part d'un **profil d'agence**, pas d'une liste de critères à régler. Le profil fixe les filtres et les poids. Le calcul suit toujours le même ordre :

1. **Filtrer** : ne garder que les logements qui conviennent au profil.
2. **Noter** : donner à chaque logement restant une note de 0 à 100 par critère.
3. **Pondérer** : combiner les notes avec les poids du profil. Chaque logement a un score.
4. **Grouper** : former des groupes de X logements au meilleur score moyen.
5. **Dézoomer** : faire la moyenne des scores par quartier pour voir où s'implanter.

Un **filtre** est obligatoire : le logement est gardé ou écarté. Un **poids** est une préférence : le logement gagne ou perd des points.

On ne filtre pas sur ce que la conciergerie **peut changer facilement elle-même**. L'arrivée autonome n'est donc pas un filtre : il suffit d'installer une boîte à clés.

## Les trois profils

| | Touristique | Haut de gamme | Sans agence |
| --- | --- | --- | --- |
| Situation | voyageurs en court séjour, sans voiture | voyageurs exigeants, gros budget | conciergerie sans local pour accueillir les voyageurs |
| Besoin | rejoindre vite tout Paris | des logements qui rapportent beaucoup | des commerces tout proches où déposer les valises |
| Critère dominant | transports | revenu | partenaires |

## Filtres

**Communs à tous les profils, appliqués sans être affichés :**

| Filtre | Colonne de `gold/annonces_indicateurs` |
| --- | --- |
| Logement actif (au moins un avis sur 12 mois) | `actif` |
| Numéro d'enregistrement valide | `categorie_licence = "numéro valide"` |
| Prix publié, pas estimé | `prix_impute = false` |

**Propres à chaque profil :**

| Filtre | Touristique | Haut de gamme | Sans agence | Colonne |
| --- | --- | --- | --- | --- |
| Chambres | 0 ou 1 | – | – | `bedrooms` |
| Séjour minimum | 3 nuits ou moins (courts séjours) | – | – | `minimum_nights` |
| Note des voyageurs | – | 4,7 ou plus | – | `review_scores_rating` |
| Revenu mensuel estimé | – | 2 500 € ou plus | – | `revenu_an_90_nuits / 12` |
| Commerces pour les valises | – | – | au moins 2 partenaires attendus à moins de 200 m | à ajouter au Gold |

**Filtre Sans agence.** Sans local, un voyageur qui arrive trop tôt ou repart tard doit pouvoir laisser ses valises à côté du logement. On veut donc 2 partenaires attendus, un principal et un de secours :

```text
partenaires attendus = commerces clés/bagages à moins de 200 m × taux d'acceptation
logement gardé       = partenaires attendus ≥ 2
```

Avec un taux de 10 %, il faut donc au moins 20 commerces à moins de 200 m. Les commerces comptés sont ceux de `clean/points_interet` avec `service_partenaire = "cles_bagages"`.

Le **taux d'acceptation** est une hypothèse : 10 % par défaut, réglable seulement dans le profil Sans agence. Il agit par ce filtre. Il ne change pas la note partenaires, car multiplier tous les logements par le même taux ne change pas leur rang.

| Taux d'acceptation | Logements gardés par le profil Sans agence |
| ---: | ---: |
| 5 % | 116 (0,5 %) |
| 10 % | 5 539 (25 %) |
| 15 % | 12 242 (55 %) |
| 25 % | 18 406 (82 %) |

Sur 36 256 logements actifs, 22 406 passent les filtres communs. Il en reste ensuite :

| Profil | Logements retenus | Revenu mensuel médian |
| --- | ---: | ---: |
| Touristique | 13 349 (60 %) | 1 203 € |
| Haut de gamme | 3 667 (16 %) | 3 596 € |
| Sans agence (taux de 10 %) | 5 539 (25 %) | 1 298 € |

## Critères et poids

| Critère | Mesure | Touristique | Haut de gamme | Sans agence |
| --- | --- | ---: | ---: | ---: |
| Transports | distance à la station de métro, RER, tram ou train la plus proche (`distance_station_ferree_m`) ; plus c'est court, mieux c'est | **50** | 20 | 15 |
| Revenu | revenu mensuel estimé, plafonné à 90 nuits par an (`revenu_an_90_nuits / 12`) | 15 | **50** | 10 |
| Commerces du quotidien | commerces alimentaires et pharmacies à moins de 300 m (`nb_alimentation_300m + nb_pharmacies_300m`) | 10 | 10 | 20 |
| Partenaires possibles | Touristique et Haut de gamme : commerces à moins de 300 m selon le service, et laveries à moins de 500 m. Sans agence : commerces clés/bagages à moins de 200 m, comme dans son filtre | 15 | 5 | **45** |
| Densité | autres logements actifs à moins de 300 m (`nb_actifs_300m`) | 10 | 15 | 10 |
| **Total** | | **100** | **100** | **100** |

**Service confié aux commerces** (Touristique et Haut de gamme) :

- **remise de clés** (par défaut) : commerces clés/bagages et pharmacies comptent tous ;
- **dépôt de bagages** : pareil, mais les restaurants comptent pour 25 %, réglable ;
- **aucun** : le critère est retiré et son poids est réparti sur les autres.

Ce choix ne s'applique pas au profil Sans agence, qui a toujours besoin de commerces pour les valises.

### Page dynamique : des notes de 0 à 5 à la place des poids

Sur la page principale, le client ne saisit pas de poids. Il note l'importance de chaque critère, de 0 (pas important) à 5 (essentiel), et `poids_depuis_notes` (`clients.py`) en déduit les poids :

```text
poids d'un critère = note / somme des notes × 100
```

Le profil remplit les notes de départ (`DEPART` dans `clients.py`), modifiables ensuite :

| Profil | Transports | Revenu | Commerces | Partenaires | Densité |
| --- | ---: | ---: | ---: | ---: | ---: |
| Touristique | 5 | 2 | 1 | 2 | 1 |
| Haut de gamme | 2 | 5 | 1 | 1 | 2 |
| Sans agence | 2 | 2 | 1 | 5 | 2 |

- **Seuls les écarts comptent** : 5 partout ou 1 partout donne 20 % à chaque critère. Les poids obtenus sont affichés à côté des notes.
- **0 retire le critère du score.** Il faut au moins une note supérieure à 0.
- **Le profil remplit aussi les filtres** décrits plus haut. Pour Sans agence, les partenaires sont comptés à 300 m en attendant la mesure à 200 m dans le Gold.
- **Le score compare tous les logements retenus dans Paris.** Choisir un arrondissement ne change pas les scores, seulement la carte et les groupes. Le rang de chaque logement dans la zone est affiché en plus du score.

## Note et score d'un logement

Les critères n'ont pas la même unité (mètres, euros, nombre de commerces). On les ramène tous à un **rang de 0 à 100** parmi les logements retenus : 0 pour le moins bon, 100 pour le meilleur, rang moyen en cas d'égalité.

```text
note  = (rang − 1) / (nombre de logements retenus − 1) × 100
score = Σ (poids × note) / 100
```

**Les notes sont calculées après le filtre.** Sinon, quand un profil ne garde que des logements déjà bons sur un critère, ils auraient tous presque la même note et le poids ne départagerait plus rien. Il faut donc partir des mesures brutes du Gold, pas de notes calculées sur tout Paris.

**Exemple** : un logement de Porte-Saint-Denis, profil Touristique.

| Critère | Mesure | Note | Poids | Points |
| --- | ---: | ---: | ---: | ---: |
| Transports | 176 m | 61,7 | 50 | 30,8 |
| Revenu | 1 995 € | 82,3 | 15 | 12,4 |
| Commerces | 113 | 93,1 | 10 | 9,3 |
| Partenaires | 103 | 96,9 | 15 | 14,5 |
| Densité | 643 | 93,2 | 10 | 9,3 |
| **Score** | | | | **76** |

## Algorithme des groupes

**Entrées :** les logements notés, le nombre de logements X, le rayon et, si le client le demande, un revenu mensuel minimum S.

**Objectif :** le meilleur score moyen, avec exactement X logements, tous à moins du rayon choisi autour d'un logement central, et un revenu total d'au moins S − 10 % si un minimum est demandé.

1. Prendre chaque logement comme **centre**, à tour de rôle.
2. Lister les logements dans le rayon. S'il y en a moins de X, passer au centre suivant.
3. Prendre le centre et les X − 1 logements **au meilleur score**.
4. Si un minimum est demandé et que le revenu total est **trop bas**, **échanger un logement à la fois** : parmi les échanges qui atteignent S − 10 %, choisir celui qui fait perdre le moins de score ; sinon, celui qui augmente le plus le total. Un total supérieur à S est toujours accepté : aucune conciergerie ne refuse un groupe qui rapporte plus.
5. Écarter le centre si S − 10 % reste hors d'atteinte.
6. Classer les groupes par **score moyen** et garder les 3 premiers, sans logement en commun.

C'est une méthode **gloutonne** : elle est rapide, mais ne garantit pas le meilleur groupe possible. Si aucun groupe ne convient, l'application le dit et affiche le total le plus haut trouvé ; elle n'élargit pas les critères.

Pour chaque groupe, on affiche le revenu, la commission, les distances et les notes qui expliquent la recommandation.

## Réglages

| Réglage | Valeur |
| --- | --- |
| Profil, secteur, X, S, rayon du groupe (300 m minimum) | **choisis par l'utilisateur** |
| Taux d'acceptation des commerces | 10 % par défaut, **réglable dans le profil Sans agence** |
| Commission | fixée à **25 %** |
| Revenu minimum du groupe S | facultatif, décoché au départ ; accepté à partir de S − 10 %, sans limite au-dessus |
| Centres essayés | tous les logements retenus de la zone choisie |
| Avertissement « médianes peu fiables » | moins de 100 logements retenus dans la zone |
| Rayon des commerces | fixé à 300 m (200 m pour les valises du profil Sans agence, 500 m pour les laveries) |
| Nombre de stations affiché | à moins de 400 m |
| Plafond de location | 90 nuits par an |

La page dynamique laisse modifier les filtres du profil (type, séjour minimum, note, revenu, partenaires), plus le nombre de lits, et propose la climatisation seulement pour le Haut de gamme, décochée au départ.

**Retirés de l'interface :** arrivée autonome (une boîte à clés suffit), nombre de voyageurs (proche du nombre de lits, qui est gardé), prix par nuit (déjà dans le revenu), wifi (environ 95 % des logements l'ont), ascenseur (ne sert à aucun profil), parking (gratuit sur place dans 4 % des logements), nombres minimums de commerces et de stations (remplacés par des notes).

## Premiers résultats et limites

Moyenne des scores par quartier, pour les quartiers d'au moins 20 logements retenus :

| Rang | Touristique | Haut de gamme | Sans agence (10 %) |
| ---: | --- | --- | --- |
| 1 | Bonne-Nouvelle (74,5) | Bonne-Nouvelle (67,2) | Porte-Saint-Denis (65,1) |
| 2 | Faubourg-Montmartre (67,1) | Arts-et-Métiers (65,8) | Goutte-d'Or (62,9) |
| 3 | Arts-et-Métiers (64,5) | Sainte-Avoie (60,9) | Porte-Saint-Martin (61,6) |
| 4 | Saint-Merri (64,1) | Mail (58,9) | Clignancourt (60,7) |
| 5 | Porte-Saint-Denis (63,0) | Palais-Royal (58,5) | Bonne-Nouvelle (58,5) |

Les scores se comparent dans un même profil, pas d'un profil à l'autre, car chaque profil note ses propres logements.

- **Les profils se distinguent.** Le Touristique vise le centre rive droite (2e, 3e, 4e, 9e et 10e arrondissements), le Haut de gamme les 1er, 2e et 3e, le Sans agence surtout les 10e et 18e. Bonne-Nouvelle reste dans les trois top 5.
- **Le classement est stable.** Avec 200 tirages où chaque poids varie de ± 20 %, on retrouve en moyenne 4,8 quartiers sur 5 (Touristique), 4,4 (Haut de gamme) et 5 (Sans agence). Le premier ne change presque jamais.
- **Le profil Sans agence dépend beaucoup du taux d'acceptation**, qui est une hypothèse. À 5 %, il ne reste que 116 logements ; à 25 %, Bonne-Nouvelle repasse en tête.
- **Les positions Airbnb sont floutées d'environ 150 m**, presque autant que le rayon de 200 m du profil Sans agence : le nombre de commerces est fiable pour un quartier, moins pour un logement précis. Les distances sont à vol d'oiseau.
- **Les revenus sont des estimations** d'Inside Airbnb, en euros supposés (la source affiche `$`).
- **Les partenaires sont possibles, pas confirmés** : on connaît le type de commerce, pas son accord.

**Ce qu'on peut vérifier :** le calcul d'un logement à la main, la cohérence des logements proposés avec le profil, et la stabilité du classement quand les poids varient. On ne peut pas prouver qu'un quartier est le meilleur dans la réalité.

## Reste à aligner

La méthode de `clients.py` est la bonne : notes calculées après le filtre, rang moyen, score par logement puis moyenne par quartier, commission de 25 %. Il reste à changer :

| Où | Quoi |
| --- | --- |
| `gold/annonces_indicateurs` (`04a`) | ajouter le nombre de commerces `cles_bagages` à moins de 200 m, par exemple `nb_partenaires_cles_200m` |
| `clients.py`, Touristique | retirer le filtre d'arrivée autonome |
| `clients.py`, Haut de gamme | ajouter le filtre de revenu : 2 500 € par mois ou plus |
| `clients.py`, Sans agence | remplacer le filtre par 2 partenaires attendus à 200 m, sans arrivée autonome ; mesurer les partenaires à 200 m ; poids 15 / 10 / 20 / 45 / 10 (transports, revenu, commerces, partenaires, densité) |
| `app/pages/1_Statique.py` | retirer la ligne « Arrivée : autonome », écrite en dur dans le tableau des critères ; ajouter les profils Haut de gamme et Sans agence |
| `06a` et `README.md` principal | relancer la simulation et mettre à jour les résultats |

Les chiffres de ce document ont été calculés à part avec ces règles. Une fois `clients.py` à jour, `06a` doit retrouver les mêmes nombres de logements et les mêmes top 5.

`clients.py` reste la **seule source** des poids et des filtres pour le code : l'application l'importe au lieu de recopier les poids.
