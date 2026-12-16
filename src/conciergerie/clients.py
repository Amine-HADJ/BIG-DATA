"""Profils de clients simulés et score pondéré.

Objectif : décrire chaque client (une conciergerie) par ses poids sur les 4 critères et ses filtres de logements,
puis calculer son score. Une seule source pour le notebook 06a et l'application, pour qu'ils donnent le même
classement. Les fonctions prennent `colonne`, qui renvoie une colonne à partir de son nom : `F.col` avec Spark,
`df.__getitem__` avec pandas.
"""

# Critère -> note de 0 à 100 dans gold/zones
NOTES = {"marche": "score_marche", "partenaires": "score_partenaires", "acces": "score_acces",
         "densite": "score_densite"}

# Un partenaire de secours en plus du premier : un logement est couvert à partir de 2 partenaires attendus
PARTENAIRES_MIN = 2

CLIENTS = {
    "touristique": {
        "nom": "Conciergerie touristique",
        "besoin": "séjours courts de touristes, logements proches du métro, du RER ou du tram",
        "poids": {"marche": 0.35, "partenaires": 0.10, "acces": 0.40, "densite": 0.15},
        "taux_acceptation": 0.10,
        "filtres": {"actif": True, "hote_particulier": True, "nuits_min_max": 3, "station_ferree_max_m": 400},
    },
    "haut_de_gamme": {
        "nom": "Conciergerie haut de gamme",
        "besoin": "revenus élevés, voyageurs exigeants, logements bien desservis",
        "poids": {"marche": 0.45, "partenaires": 0.10, "acces": 0.30, "densite": 0.15},
        "taux_acceptation": 0.10,
        "filtres": {"actif": True, "hote_non_professionnel": True, "revenu_mois_min": 2500, "note_min": 4.7},
    },
    "sans_agence": {
        "nom": "Conciergerie sans agence",
        "besoin": "remise des clés uniquement par des commerces partenaires ou l'arrivée autonome",
        "poids": {"marche": 0.15, "partenaires": 0.45, "acces": 0.25, "densite": 0.15},
        "taux_acceptation": 0.10,
        "filtres": {"actif": True, "hote_particulier": True, "cles_sans_agence": True},
    },
}


def verifier_poids(poids):
    """Les poids couvrent les 4 critères et somment à 1."""
    assert set(poids) == set(NOTES), f"Critères attendus : {sorted(NOTES)}"
    assert abs(sum(poids.values()) - 1) < 1e-9, f"Les poids somment à {sum(poids.values())}, pas à 1"


def score_pondere(poids, colonne):
    """Score de 0 à 100 = somme des notes multipliées par les poids du client."""
    verifier_poids(poids)
    return sum(poids[critere] * colonne(note) for critere, note in NOTES.items())


def logement_couvert(taux, colonne):
    """Vrai si le logement a au moins PARTENAIRES_MIN partenaires attendus (commerces clés à 300 m × taux)."""
    return colonne("nb_partenaires_cles_300m") * taux >= PARTENAIRES_MIN


def condition_logements(client, colonne, taux=None):
    """Condition sur gold/annonces_indicateurs qui garde les logements que le client veut démarcher."""
    f, taux = client["filtres"], taux if taux is not None else client["taux_acceptation"]
    conditions = []
    if f.get("actif"):
        conditions.append(colonne("actif"))
    if f.get("hote_particulier"):
        conditions.append(colonne("hote_particulier"))
    if f.get("hote_non_professionnel"):
        conditions.append(colonne("nb_annonces_hote") < 10)
    if "nuits_min_max" in f:
        conditions.append(colonne("minimum_nights") <= f["nuits_min_max"])
    if "station_ferree_max_m" in f:
        conditions.append(colonne("distance_station_ferree_m") <= f["station_ferree_max_m"])
    if "revenu_mois_min" in f:
        conditions.append(colonne("revenu_an_90_nuits") >= 12 * f["revenu_mois_min"])
    if "note_min" in f:
        conditions.append(colonne("review_scores_rating") >= f["note_min"])
    if f.get("cles_sans_agence"):
        conditions.append(colonne("arrivee_autonome") | logement_couvert(taux, colonne))
    condition = conditions[0]
    for c in conditions[1:]:
        condition = condition & c
    return condition
