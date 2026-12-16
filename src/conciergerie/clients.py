"""Profils de clients (conciergeries) : filtres, critères, poids et score de chaque logement.

Objectif : une seule source pour le notebook 06a et l'application (spécification : app/README.md).
Ordre du calcul : filtrer les logements du profil, noter chaque critère de 0 à 100 parmi les logements retenus
(rang moyen en cas d'égalité), puis score = Σ poids × note / 100. Les fonctions de filtre prennent `colonne`,
qui renvoie une colonne à partir de son nom : `F.col` avec Spark, `df.__getitem__` avec pandas.
Le service confié aux commerces (clés, bagages ou aucun) change les commerces comptés comme partenaires ;
avec « aucun », le critère partenaires disparaît et son poids est réparti sur les autres critères.
Page dynamique : le client note l'importance de chaque critère de 0 à 5, `poids_depuis_notes` en déduit les poids.
"""

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# Un partenaire principal et un de secours : un logement est couvert à partir de 2 partenaires attendus
PARTENAIRES_MIN = 2
TAUX_ACCEPTATION = 0.10
COMMISSION = 0.25

# Service confié aux commerces partenaires -> colonne de gold/annonces_indicateurs et part qui compte.
# Dépôt de bagages : un restaurant a rarement la place de stocker des valises, il ne compte que pour une part
# (25 % par défaut, réglable dans l'application). Les pharmacies (toutes) comptent pour les deux services.
# Aucun : la conciergerie ne confie rien aux commerces.
SERVICES = {
    "cles": {"nom": "Remise de clés",
             "types": {"nb_cles_alimentation_300m": 1.0, "nb_cles_commerce_300m": 1.0,
                       "nb_cles_restauration_300m": 1.0, "nb_pharmacies_300m": 1.0}},
    "bagages": {"nom": "Dépôt de bagages",
                "types": {"nb_cles_alimentation_300m": 1.0, "nb_cles_commerce_300m": 1.0,
                          "nb_cles_restauration_300m": None, "nb_pharmacies_300m": 1.0}},
    "aucun": {"nom": "Aucun", "types": {}},
}
PART_RESTAURANTS = 0.25


def partenaires_cles(colonne, service="cles", part_restaurants=PART_RESTAURANTS):
    """Commerces partenaires à moins de 300 m, chaque type compté selon le service choisi."""
    types = SERVICES[service]["types"]
    return sum((part_restaurants if part is None else part) * colonne(c) for c, part in types.items())


def poids_effectifs(poids, service="cles"):
    """Sans service confié aux commerces, le poids des partenaires est réparti sur les autres critères."""
    if service != "aucun":
        return dict(poids)
    reste = 100 - poids["partenaires"]
    return {c: (0 if c == "partenaires" else p * 100 / reste) for c, p in poids.items()}


# Critère -> (mesure de gold/annonces_indicateurs, True si une petite valeur est meilleure)
CRITERES = {
    "transports": (lambda c, r: c("distance_station_ferree_m"), True),
    "revenu": (lambda c, r: c("revenu_an_90_nuits") / 12, False),
    "commerces": (lambda c, r: c("nb_alimentation_300m") + c("nb_pharmacies_300m"), False),
    "partenaires": (lambda c, r: partenaires_cles(c, **r) + c("nb_partenaires_linge_500m"), False),
    "densite": (lambda c, r: c("nb_actifs_300m"), False),
}

CLIENTS = {
    "touristique": {
        "nom": "Conciergerie touristique",
        "besoin": "voyageurs en court séjour, sans voiture, qui veulent rejoindre vite tout Paris",
        "poids": {"transports": 50, "revenu": 15, "commerces": 10, "partenaires": 15, "densite": 10},
        "filtres": {"chambres_max": 1, "arrivee_autonome": True, "nuits_min_max": 3},
    },
    "haut_de_gamme": {
        "nom": "Conciergerie haut de gamme",
        "besoin": "voyageurs exigeants et gros budget : des logements qui rapportent beaucoup",
        "poids": {"transports": 20, "revenu": 50, "commerces": 10, "partenaires": 5, "densite": 15},
        "filtres": {"note_min": 4.7},
    },
    "sans_agence": {
        "nom": "Conciergerie sans agence",
        "besoin": "pas de local pour accueillir les voyageurs : des commerces gardent les clés et gèrent le linge",
        "poids": {"transports": 15, "revenu": 15, "commerces": 5, "partenaires": 50, "densite": 15},
        "filtres": {"cles_sans_agence": True},
    },
}


# Page dynamique : réglages de départ de chaque profil, que le client peut ensuite modifier.
# notes : importance de chaque critère, de 0 (pas important) à NOTE_MAX. filtres : ceux d'app/README.md.
# revenu_groupe_min : revenu mensuel minimum S proposé pour un groupe de 5 logements (environ 5 fois la médiane).
NOTE_MAX = 5
DEPART = {
    "touristique": {
        "notes": {"transports": 5, "revenu": 2, "commerces": 1, "partenaires": 2, "densite": 1},
        "filtres": {"chambres_max": 1, "nuits_min_max": 3},
        "revenu_groupe_min": 6500,
    },
    "haut_de_gamme": {
        "notes": {"transports": 2, "revenu": 5, "commerces": 1, "partenaires": 1, "densite": 2},
        "filtres": {"note_min": 4.7, "revenu_mois_min": 2500},
        "revenu_groupe_min": 18000,
    },
    "sans_agence": {
        "notes": {"transports": 2, "revenu": 2, "commerces": 1, "partenaires": 5, "densite": 2},
        "filtres": {"partenaires_min": PARTENAIRES_MIN},
        "revenu_groupe_min": 6500,
    },
}


def poids_depuis_notes(notes):
    """Poids sur 100 à partir des notes d'importance du client : poids = note / somme des notes × 100."""
    if set(notes) != set(CRITERES):
        raise ValueError(f"Critères attendus : {sorted(CRITERES)}")
    if any(not 0 <= n <= NOTE_MAX for n in notes.values()):
        raise ValueError(f"Chaque note doit être comprise entre 0 et {NOTE_MAX}")
    total = sum(notes.values())
    if total == 0:
        raise ValueError("Au moins un critère doit avoir une note supérieure à 0")
    return {c: n * 100 / total for c, n in notes.items()}


def verifier_poids(poids):
    """Les poids couvrent les 5 critères et somment à 100."""
    assert set(poids) == set(CRITERES), f"Critères attendus : {sorted(CRITERES)}"
    assert abs(sum(poids.values()) - 100) < 1e-9, f"Les poids somment à {sum(poids.values())}, pas à 100"


def logement_couvert(taux, colonne, service="cles", part_restaurants=PART_RESTAURANTS):
    """Vrai si le logement a au moins PARTENAIRES_MIN partenaires attendus (partenaires à 300 m × taux)."""
    if service == "aucun":
        return colonne("nb_actifs_300m") < 0  # toujours faux (Spark et pandas) : aucun commerce ne garde les clés
    return partenaires_cles(colonne, service, part_restaurants) * taux >= PARTENAIRES_MIN


def condition_logements(client, colonne, taux=TAUX_ACCEPTATION, service="cles", part_restaurants=PART_RESTAURANTS):
    """Filtres communs (actif, numéro valide, prix publié) puis filtres du profil."""
    f = client["filtres"]
    conditions = [colonne("actif"), colonne("categorie_licence") == "numéro valide", ~colonne("prix_impute")]
    if "chambres_max" in f:
        conditions.append(colonne("bedrooms") <= f["chambres_max"])
    if f.get("arrivee_autonome"):
        conditions.append(colonne("arrivee_autonome"))
    if "nuits_min_max" in f:
        conditions.append(colonne("minimum_nights") <= f["nuits_min_max"])
    if "note_min" in f:
        conditions.append(colonne("review_scores_rating") >= f["note_min"])
    if f.get("cles_sans_agence"):
        conditions.append(colonne("arrivee_autonome") | logement_couvert(taux, colonne, service, part_restaurants))
    condition = conditions[0]
    for c in conditions[1:]:
        condition = condition & c
    return condition


def noter_spark(logements, client, taux=TAUX_ACCEPTATION, poids=None, service="cles", part_restaurants=PART_RESTAURANTS):
    """Logements retenus (DataFrame Spark) avec une note de 0 à 100 par critère et le score du client."""
    poids, reglages = poids or client["poids"], {"service": service, "part_restaurants": part_restaurants}
    verifier_poids(poids)
    poids = poids_effectifs(poids, service)
    retenus = logements.filter(condition_logements(client, F.col, taux, **reglages))
    n = retenus.count()
    for critere, (mesure, petit_est_mieux) in CRITERES.items():
        m = f"mesure_{critere}"
        retenus = retenus.withColumn(m, mesure(F.col, reglages))
        # Rang moyen en cas d'égalité : moyenne du premier et du dernier rang des ex aequo
        rang_min = F.rank().over(Window.orderBy(F.col(m)))
        rang_max = n + 1 - F.rank().over(Window.orderBy(F.col(m).desc()))
        note = ((rang_min + rang_max) / 2 - 1) / max(n - 1, 1) * 100
        retenus = retenus.withColumn(f"note_{critere}", F.round(100 - note if petit_est_mieux else note, 1))
    score = sum(poids[c] * F.col(f"note_{c}") for c in CRITERES) / 100
    return retenus.withColumn("score", F.round(score, 1))


def noter_pandas(logements, client, taux=TAUX_ACCEPTATION, poids=None, service="cles", part_restaurants=PART_RESTAURANTS):
    """Même calcul que noter_spark, sur un DataFrame pandas (application)."""
    condition = condition_logements(client, logements.__getitem__, taux, service, part_restaurants)
    return noter_retenus(logements[condition.fillna(False)], poids or client["poids"], service, part_restaurants)


def noter_retenus(retenus, poids, service="cles", part_restaurants=PART_RESTAURANTS):
    """Notes et score de logements déjà filtrés (page dynamique : les filtres viennent de l'interface)."""
    reglages = {"service": service, "part_restaurants": part_restaurants}
    verifier_poids(poids)
    poids = poids_effectifs(poids, service)
    retenus, n = retenus.copy(), len(retenus)
    for critere, (mesure, petit_est_mieux) in CRITERES.items():
        retenus[f"mesure_{critere}"] = mesure(retenus.__getitem__, reglages)
        note = (retenus[f"mesure_{critere}"].rank(method="average") - 1) / max(n - 1, 1) * 100
        retenus[f"note_{critere}"] = (100 - note if petit_est_mieux else note).round(1)
    retenus["score"] = (sum(poids[c] * retenus[f"note_{c}"] for c in CRITERES) / 100).round(1)
    return retenus
