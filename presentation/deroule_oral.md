# Soutenance - Répartition validée

**Durée : 15 minutes**, dont **14 min 30 de contenu et 30 secondes de marge** pour les transitions. Les responsabilités de développement A/B/C/D restent distinctes de cet ordre de parole.

| Passage | Intervenant | Sujet | Durée | Repère chronométrique |
| --- | --- | --- | --- | --- |
| 1 | **Simon** | Introduction : client, problème, enjeux et objectif | 1 min 15 | 00:00 - 01:15 |
| 2 | **Amine** | Choix des bases de données et complémentarité | 1 min 15 | 01:15 - 02:30 |
| 3 | **Amine** | Pipeline, traitements, données gardées/écartées, difficultés | 2 min | 02:30 - 04:30 |
| 4 | **Simon** | Hypothèses H1 à H4 et manière de les tester | 1 min 45 | 04:30 - 06:15 |
| 5 | **Yassine** | Scoring, densité, groupes de logements et zones | 2 min 30 | 06:15 - 08:45 |
| 6 | **Mehdi** | Démonstration : interfaces statique et dynamique | 3 min | 08:45 - 11:45 |
| 7 | **Mehdi** | Interprétation : zones recommandées, critères explicatifs et limites | 1 min 45 | 11:45 - 13:30 |
| 8 | **Yassine** | Conclusion générale et perspectives | 1 min | 13:30 - 14:30 |
| Marge | Tous | Transitions ou léger retard | 30 s | 14:30 - 15:00 |

Temps total par personne : **Simon 3 min ; Amine 3 min 15 ; Yassine 3 min 30 ; Mehdi 4 min 45**. Mehdi a davantage de temps pour manipuler la démonstration ; une répétition doit confirmer que cela tient.

## 1. Simon - Problème et enjeux

- Client : une conciergerie de location courte durée à Paris.
- Besoin : sélectionner des logements et des secteurs cohérents avec sa stratégie, en tenant compte des services et des déplacements.
- Enjeux : organisation des équipes, prospection de partenaires, revenus estimés, contraintes de proximité.
- Promesse du prototype : expliquer et comparer des recommandations à partir de données publiques, sans garantir un rendement ni des mandats disponibles.

**Transition :** « Pour répondre à ce besoin, nous avons croisé plusieurs sources complémentaires. Amine va présenter leur choix et leur préparation. »

## 2-3. Amine - Bases et pipeline

Présenter les sources par **rôle métier**, sans énumérer toutes leurs colonnes :

| Besoin | Sources | Justification |
| --- | --- | --- |
| Observer les logements et leurs prix | Inside Airbnb | Coordonnées, capacité, équipements, prix publiés et estimations d'activité |
| Décrire les services et partenaires possibles | APUR BDCOM + OSM | Référentiel de commerces complété par des services, consignes et horaires |
| Mesurer l'accès | IDFM | Arrêts, modes et lignes ; distinction entre bus et ferré |
| Définir les territoires | Quartiers, IRIS, PLU | Rattachement des annonces, statistiques et contexte géographique |
| Décrire le marché et le parc | DPE, DVF, INSEE logement | Énergie, ventes immobilières, résidences secondaires et vacance, en contexte de zone |

Puis expliquer **Raw → Clean → Gold** :

- Raw : conserver les sources et leur provenance.
- Clean : convertir les types, sélectionner les logements entiers, contrôler prix/coordonnées, conserver les indicateurs d'imputation et harmoniser les catégories.
- Transport : compter les lignes distinctes et regrouper les quais sans multiplier les stations ; conserver les arrêts physiques de bus.
- Doublons : normaliser les noms sans modifier le nom affiché ; distance et catégorie restent nécessaires. Expliquer le cas « SAINT HONORE » / « Pharmacie Saint-Honoré ».
- Gold : grille commune, voisinage adapté au rayon, haversine, compteurs distincts, rattachements aux contours et une ligne par appartement.
- Difficultés et limites : noms absents, millésimes différents, positions approximatives, partenaires seulement potentiels et doublons physiques résiduels possibles.

Dire **ce qui a été écarté** (chambres privées/hôtels, valeurs hors des règles de sélection) et **ce qui a été conservé avec un indicateur** (prix imputés pour certains usages, absence de service donnant zéro). H2 utilise seulement les prix publiés.

Supports : pages 1 et 2 de [partie_b_donnees_jointures_h2.pdf](partie_b/partie_b_donnees_jointures_h2.pdf). La page 3 sur H2 revient à **Mehdi**, pendant l'interprétation.

**Transition :** « Ces tables nous permettent ensuite de tester nos hypothèses. Simon va expliquer les questions posées et la méthode de comparaison. »

## 4. Simon - Hypothèses

Présenter les hypothèses comme des **questions à tester**, sans annoncer leur validation à l'avance :

- **H1 :** les hôtes à une seule annonce sont-ils davantage présents au nord-est ? Le statut constitue un proxy de prospection, pas une preuve d'absence de conciergerie.
- **H2 :** davantage de services ou un transport plus proche sont-ils associés à un prix ou une note plus élevés ? Comparaisons par arrondissement/capacité, puis contrôle des chambres.
- **H3 :** comment un scénario plafonné à 90 nuits modifie-t-il les revenus estimés selon les secteurs ? Ne pas qualifier tous les logements dépassant ce seuil d'illégaux.
- **H4 :** où trouve-t-on beaucoup de prospects potentiels et relativement peu de partenaires ? Présenter un résultat seulement si l'analyse est effectivement disponible.

**Transition :** « Nous utilisons aussi ces indicateurs pour construire un classement adapté aux priorités de chaque conciergerie. Yassine va présenter ce calcul. »

## 5. Yassine - Scoring, densité et groupes

- Distinguer **filtre obligatoire**, **mesure brute**, **note comparative** et **poids du client**.
- Cinq critères : transports, revenu estimé, commerces du quotidien, partenaires, densité de logements actifs.
- Importance dynamique de 0 à 5 ; poids = importance / somme des importances × 100. Le cas tout à zéro doit être expliqué ou bloqué.
- Notes comparatives calculées sur les logements retenus ; score pondéré par logement.
- Densité : autres logements actifs à moins de 300 m, pour représenter la proximité du portefeuille potentiel.
- Zone : unité de comparaison ; groupe : exactement X logements autour d'un ancrage dans le rayon choisi.
- Groupes gloutons : classement par score moyen, revenu cible avec tolérance lorsqu'il est activé, groupes sans logements communs. Pas de garantie d'optimum global.
- Ne pas confondre le score historique de `gold/zones` avec le score personnalisé de l'application.

**Transition :** « Mehdi va maintenant montrer comment ces choix se traduisent dans l'application, puis interpréter les recommandations. »

## 6-7. Mehdi - Démonstration et sens des résultats

**Démonstration préparée à l'avance :**

1. Interface statique : montrer un profil, ses règles et ses recommandations.
2. Interface dynamique : changer un profil ou l'importance d'un critère ; montrer le classement correspondant.
3. Montrer un groupe : X logements, rayon, revenu estimé et commission, avec les services proches.

**Interprétation :**

- Sélectionner deux ou trois zones issues de la version finale, pas un classement ancien mémorisé.
- Expliquer **quels indicateurs** portent leur score et **pour quel client** elles sont recommandées.
- Dire « recommandée par notre modèle pour ce profil », plutôt que « meilleure zone réelle » ou « la plus prisée » : la demande et les contrats ne sont pas observés directement.
- Mettre en perspective les hypothèses : H2 ne montre pas de prime systématique dans les comparaisons ; H1/H3/H4 seulement selon leurs résultats exécutés.
- Limites visibles : revenus estimés, partenaires non confirmés, positions approximatives, sources de millésimes différents.

Prévoir une capture ou une vidéo de secours. Ne pas faire une visite de tous les filtres.

**Transition :** « Nous disposons donc d'un outil de comparaison et de prospection. Yassine va conclure sur ce qu'il apporte et sur ses limites. »

## 8. Yassine - Conclusion

- Réponse au besoin : rapprocher logements, services et transports, puis comparer les choix selon le profil de la conciergerie.
- Apport technique : pipeline reproductible, tables contrôlées et interface explicable.
- Limite : aide à la décision, sans garantie de rentabilité, de conformité individuelle ou d'accord commercial.
- Suite réaliste : confirmer les données terrain, les partenaires et les temps de trajet avant un usage opérationnel.

## Dernière répétition

Chacun prépare son passage et sa transition. Mehdi fixe le scénario de démonstration. Un membre chronomètre : fin visée à **14 min 30**. Intégrer les figures à jour au PDF commun et vérifier les valeurs avant le dépôt.
