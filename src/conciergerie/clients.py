"""Profils de clients (conciergeries) : filtres, critères, poids et score de chaque logement.

Objectif : une seule source pour le notebook 06a et l'application (spécification : app/README.md).
Ordre du calcul : filtrer les logements du profil, noter chaque critère de 0 à 100 parmi les logements retenus
(rang moyen en cas d'égalité), puis score = Σ poids × note / 100. Les fonctions de filtre prennent `colonne`,
qui renvoie une colonne à partir de son nom : `F.col` avec Spark, `df.__getitem__` avec pandas.
"""

from pyspark.sql import functions as F
from pyspark.sql.window import Window

# Un partenaire principal et un de secours : un logement est couvert à partir de 2 partenaires attendus
PARTENAIRES_MIN = 2
TAUX_ACCEPTATION = 0.10
COMMISSION = 0.25

# Critère -> (mesure de gold/annonces_indicateurs, True si une petite valeur est meilleure)
CRITERES = {
    "transports": (lambda c: c("distance_station_ferree_m"), True),
    "revenu": (lambda c: c("revenu_an_90_nuits") / 12, False),
    "commerces": (lambda c: c("nb_alimentation_300m"), False),
    "partenaires": (lambda c: c("nb_partenaires_cles_300m") + c("nb_partenaires_linge_500m"), False),
    "densite": (lambda c: c("nb_actifs_300m"), False),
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


def verifier_poids(poids):
    """Les poids couvrent les 5 critères et somment à 100."""
    assert set(poids) == set(CRITERES), f"Critères attendus : {sorted(CRITERES)}"
    assert abs(sum(poids.values()) - 100) < 1e-9, f"Les poids somment à {sum(poids.values())}, pas à 100"


def logement_couvert(taux, colonne):
    """Vrai si le logement a au moins PARTENAIRES_MIN partenaires attendus (commerces clés à 300 m × taux)."""
    return colonne("nb_partenaires_cles_300m") * taux >= PARTENAIRES_MIN


def condition_logements(client, colonne, taux=TAUX_ACCEPTATION):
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
        conditions.append(colonne("arrivee_autonome") | logement_couvert(taux, colonne))
    condition = conditions[0]
    for c in conditions[1:]:
        condition = condition & c
    return condition


def noter_spark(logements, client, taux=TAUX_ACCEPTATION, poids=None):
    """Logements retenus (DataFrame Spark) avec une note de 0 à 100 par critère et le score du client."""
    poids = poids or client["poids"]
    verifier_poids(poids)
    retenus = logements.filter(condition_logements(client, F.col, taux))
    n = retenus.count()
    for critere, (mesure, petit_est_mieux) in CRITERES.items():
        m = f"mesure_{critere}"
        retenus = retenus.withColumn(m, mesure(F.col))
        # Rang moyen en cas d'égalité : moyenne du premier et du dernier rang des ex aequo
        rang_min = F.rank().over(Window.orderBy(F.col(m)))
        rang_max = n + 1 - F.rank().over(Window.orderBy(F.col(m).desc()))
        note = ((rang_min + rang_max) / 2 - 1) / max(n - 1, 1) * 100
        retenus = retenus.withColumn(f"note_{critere}", F.round(100 - note if petit_est_mieux else note, 1))
    score = sum(poids[c] * F.col(f"note_{c}") for c in CRITERES) / 100
    return retenus.withColumn("score", F.round(score, 1))


def noter_pandas(logements, client, taux=TAUX_ACCEPTATION, poids=None):
    """Même calcul que noter_spark, sur un DataFrame pandas (application)."""
    poids = poids or client["poids"]
    verifier_poids(poids)
    retenus = logements[condition_logements(client, logements.__getitem__, taux).fillna(False)].copy()
    n = len(retenus)
    for critere, (mesure, petit_est_mieux) in CRITERES.items():
        retenus[f"mesure_{critere}"] = mesure(retenus.__getitem__)
        note = (retenus[f"mesure_{critere}"].rank(method="average") - 1) / max(n - 1, 1) * 100
        retenus[f"note_{critere}"] = (100 - note if petit_est_mieux else note).round(1)
    retenus["score"] = (sum(poids[c] * retenus[f"note_{c}"] for c in CRITERES) / 100).round(1)
    return retenus
