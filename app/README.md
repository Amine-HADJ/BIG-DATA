# Application : profils, filtres, poids et algorithme

Ce document décrit comment l'application doit recommander des logements à une conciergerie : trois profils d'agence, leurs filtres, leurs poids et la construction des groupes.

> **État : version statique en ligne** (`app/app.py`) : profil touristique en lecture seule, classement par score (section « 2. CALCUL DES POIDS ET CLASSEMENT », qui appelle `clients.noter_pandas`) et un seul groupe (section « 3. MÉTHODE DE REGROUPEMENT », `former_groupe` : le centre et ses X − 1 voisins au meilleur score, sans revenu cible pour l'instant). Les versions avec curseurs sont gardées en local dans `app/_dynamique/`.

## Principe

On part d'un **profil d'agence**, pas d'une liste de critères à régler. Le profil fixe les filtres et les poids. Le calcul suit toujours le même ordre :

1. **Filtrer** : ne garder que les logements qui conviennent au profil.
2. **Noter** : donner à chaque logement restant une note de 0 à 100 par critère.
3. **Pondérer** : combiner les notes avec les poids du profil. Chaque logement a un score.
4. **Grouper** : former des groupes de X logements au meilleur score moyen.
5. **Dézoomer** : faire la moyenne des scores par quartier pour voir où s'implanter.

Un **filtre** est obligatoire : le logement est gardé ou écarté. Un **poids** est une préférence : le logement gagne ou perd des points.

## Les trois profils

| | Touristique | Haut de gamme | Sans agence |
| --- | --- | --- | --- |
| Situation | voyageurs en court séjour, sans voiture | voyageurs exigeants, gros budget | conciergerie sans local pour accueillir les voyageurs |
| Besoin | rejoindre vite tout Paris | des logements qui rapportent beaucoup | des commerces qui gardent les clés et gèrent le linge |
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
| Arrivée autonome | oui | – | oui, **ou** logement couvert | `arrivee_autonome` |
| Note des voyageurs | – | 4,7 ou plus | – | `review_scores_rating` |

**Logement couvert** (même règle que `logement_couvert` dans `clients.py`) : au moins 2 partenaires attendus pour les clés, un principal et un de secours.

```text
partenaires attendus = commerces clés à moins de 300 m × taux d'acceptation
logement couvert     = partenaires attendus ≥ 2
```

Le **taux d'acceptation** est une hypothèse : 10 % par défaut, réglable seulement dans le profil Sans agence. Il agit par ce filtre. Il ne change pas la note partenaires, car multiplier tous les logements par le même taux ne change pas leur rang.

| Taux d'acceptation | Logements gardés par le profil Sans agence |
| ---: | ---: |
| 5 % | 13 161 (59 %) |
| 10 % | 19 657 (88 %) |
| 25 % | 21 947 (98 %) |

Sur 36 256 logements actifs, 22 406 passent les filtres communs. Il en reste ensuite :

| Profil | Logements retenus | Revenu mensuel médian |
| --- | ---: | ---: |
| Touristique | 6 293 | 1 338 € |
| Haut de gamme | 16 406 | 1 425 € |
| Sans agence (taux de 10 %) | 19 657 | 1 368 € |

## Critères et poids

| Critère | Mesure | Touristique | Haut de gamme | Sans agence |
| --- | --- | ---: | ---: | ---: |
| Transports | distance à la station de métro, RER, tram ou train la plus proche (`distance_station_ferree_m`) ; plus c'est court, mieux c'est | **50** | 20 | 15 |
| Revenu | revenu mensuel estimé, plafonné à 90 nuits par an (`revenu_an_90_nuits / 12`) | 15 | **50** | 15 |
| Commerces du quotidien | commerces alimentaires à moins de 300 m (`nb_alimentation_300m`) | 10 | 10 | 5 |
| Partenaires possibles | commerces pouvant garder des clés à moins de 300 m, pharmacies comprises, et s'occuper du linge à moins de 500 m. Selon le service : remise de clés (tout compte), dépôt de bagages (restaurants à 25 %, réglable), aucun (critère retiré, poids réparti sur les autres) | 15 | 5 | **50** |
| Densité | autres logements actifs à moins de 300 m (`nb_actifs_300m`) | 10 | 15 | 15 |
| **Total** | | **100** | **100** | **100** |

Les commerces du quotidien comptent les commerces alimentaires et les pharmacies (`nb_alimentation_300m + nb_pharmacies_300m`).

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
| Transports | 176 m | 59,7 | 50 | 29,9 |
| Revenu | 1 995 € | 80,5 | 15 | 12,1 |
| Commerces | 101 | 93,3 | 10 | 9,3 |
| Partenaires | 91 | 97,2 | 15 | 14,6 |
| Densité | 643 | 91,7 | 10 | 9,2 |
| **Score** | | | | **75** |

## Algorithme des groupes

**Entrées :** les logements notés, le nombre de logements X, le rayon et le revenu mensuel visé S.

**Objectif :** le meilleur score moyen, avec exactement X logements, tous à moins du rayon choisi autour d'un logement central, et un revenu total égal à S à 10 % près.

1. Prendre chaque logement comme **centre**, à tour de rôle.
2. Lister les logements dans le rayon. S'il y en a moins de X, passer au centre suivant.
3. Prendre le centre et les X − 1 logements **au meilleur score**.
4. Si le revenu total est trop loin de S, **échanger un logement à la fois** : parmi les échanges qui atteignent S ± 10 %, choisir celui qui fait perdre le moins de score ; sinon, celui qui rapproche le plus de S.
5. Écarter le centre si S reste hors d'atteinte.
6. Classer les groupes par **score moyen** et garder les 3 premiers, sans logement en commun.

C'est une méthode **gloutonne** : elle est rapide, mais ne garantit pas le meilleur groupe possible. Si aucun groupe ne convient, l'application le dit et affiche le total le plus proche ; elle n'élargit pas les critères.

Pour chaque groupe, on affiche le revenu, la commission, les distances et les notes qui expliquent la recommandation.

## Réglages

| Réglage | Valeur |
| --- | --- |
| Profil, secteur, X, S, rayon du groupe (300 m minimum) | **choisis par l'utilisateur** |
| Taux d'acceptation des commerces | 10 % par défaut, **réglable dans le profil Sans agence** |
| Commission | fixée à **25 %** |
| Écart accepté autour de S | fixé à 10 % |
| Rayon des commerces | fixé à 300 m |
| Nombre de stations affiché | à moins de 400 m |
| Plafond de location | 90 nuits par an |

**Retirés de l'interface :** lits (proche du nombre de voyageurs), prix par nuit (déjà dans le revenu), wifi (environ 95 % des logements l'ont), ascenseur et climatisation (ne servent à aucun profil), parking (gratuit sur place dans 4 % des logements), nombres minimums de commerces et de stations (remplacés par des notes).

## Premiers résultats et limites

Moyenne des scores par quartier, pour les quartiers d'au moins 20 logements retenus :

| Rang | Touristique | Haut de gamme | Sans agence (10 %) |
| ---: | --- | --- | --- |
| 1 | Bonne-Nouvelle | Bonne-Nouvelle | Bonne-Nouvelle |
| 2 | Faubourg-Montmartre | Arts-et-Métiers | Porte-Saint-Denis |
| 3 | Porte-Saint-Martin | Saint-Merri | Folie-Méricourt |
| 4 | Arts-et-Métiers | Sainte-Avoie | Faubourg-Montmartre |
| 5 | Porte-Saint-Denis | Mail | Rochechouart |

- **Les profils se ressemblent encore en tête.** Bonne-Nouvelle est premier partout ; Touristique et Sans agence partagent trois quartiers sur cinq. Commerces, partenaires et densité vont souvent ensemble (corrélations de 0,58 à 0,81) et favorisent tous le centre. Les poids sont un point de départ à ajuster.
- **Le filtre Haut de gamme est trop large.** Une note de 4,7 garde 73 % des logements, pour un revenu médian de 1 425 €. Avec 2 500 € par mois au minimum, comme dans `clients.py`, il en resterait 3 667.
- **Le taux d'acceptation pèse peu au-delà de 10 %** : presque tous les logements sont alors couverts. Les quatre premiers quartiers sont les mêmes à 5, 10 et 25 %.
- **Les revenus sont des estimations** d'Inside Airbnb, en euros supposés (la source affiche `$`).
- **Les positions Airbnb sont approximatives** et les distances sont à vol d'oiseau.
- **Les partenaires sont possibles, pas confirmés** : on connaît le type de commerce, pas son accord.

**Ce qu'on peut vérifier :** le calcul d'un logement à la main, la cohérence des logements proposés avec le profil, et la stabilité du classement quand les poids varient. On ne peut pas prouver qu'un quartier est le meilleur dans la réalité.

## Alignement avec `clients.py`

`clients.py` suit ce document : 5 critères, poids sur 100, notes calculées après le filtre (rang moyen), score par logement puis moyenne par quartier, taux d'acceptation seulement dans le filtre Sans agence, commission de 25 %. Seul ajout : le profil Touristique garde aussi les logements réservables pour **3 nuits ou moins**, pour viser les courts séjours. Le top 5 Touristique de `06a` est identique à celui du tableau ci-dessus.

`clients.py` est la **seule source** des poids et des filtres : pour changer un profil, le modifier là, puis relancer `06a`.
