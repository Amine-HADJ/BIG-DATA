"""Chargement et préparation des données affichées par l'application.

Objectif : fournir à app.py des tables propres (logements, commerces, stations, quartiers, secteur PLU).
Les données viennent pour l'instant de data/raw_parquet ; elles seront remplacées par data/gold
(annonces_indicateurs) quand le notebook 04a l'aura produite.
"""

import json

import numpy as np
import pandas as pd
import shapely
import streamlit as st
from shapely.geometry import shape

from conciergerie import PARQUET_DIR

# Paramètres
MARGE_STATIONS_M = 500  # stations gardées autour de Paris, pour ne pas pénaliser les logements en bordure
MODES_FERRES = {"Metro": "Métro", "RapidTransit": "RER", "Tramway": "Tram", "LocalTrain": "Transilien",
                "regionalRail": "TER"}

# Commerces pouvant devenir partenaires (mêmes codes que le notebook 02b)
CODES_CLES = ["CA103", "CA301", "CA302", "CA303", "CA304", "CE501", "CH402", "CH202", "SA101", "SA305"]
CODES_LINGE = ["SA104", "SA105"]

# Équipements proposés en filtre : colonne -> expression cherchée dans chaque équipement (en minuscules)
EQUIPEMENTS = {
    "Lave-linge": r"^(?:free |paid )?washer\b",
    "Arrivée autonome": r"^(?:self check-in|lockbox|keypad|smart lock)",
    "Ascenseur": r"^elevator",
    "Climatisation": r"air conditioning",
    "Wifi": r"wifi",
}


def en_metres(longitude, latitude):
    """Projection locale en mètres, centrée sur Paris : suffisante pour des distances de quelques km."""
    x = (np.asarray(longitude, dtype=float) - 2.35) * 111_195 * np.cos(np.radians(48.8566))
    y = (np.asarray(latitude, dtype=float) - 48.8566) * 111_195
    return x, y


def _points(df):
    return shapely.points(*en_metres(df.longitude, df.latitude))


def _contour_en_metres(geometrie):
    return shapely.transform(geometrie, lambda c: np.column_stack(en_metres(c[:, 0], c[:, 1])))


def compter_autour(logements, lieux, rayon_m):
    """Nombre de lieux à moins de rayon_m mètres (à vol d'oiseau) de chaque logement."""
    if logements.empty or lieux.empty:
        return np.zeros(len(logements), dtype=int)
    arbre = shapely.STRtree(_points(lieux))
    points = _points(logements)
    total = np.zeros(len(points), dtype=int)
    # Par paquets : évite de garder en mémoire des millions de couples logement-lieu
    for debut in range(0, len(points), 2000):
        paquet = points[debut:debut + 2000]
        couples = arbre.query(paquet, predicate="dwithin", distance=rayon_m)
        total[debut:debut + 2000] = np.bincount(couples[0], minlength=len(paquet))
    return total


@st.cache_data
def charger_quartiers():
    q = pd.read_parquet(PARQUET_DIR / "quartiers", columns=["c_quinsee", "l_qu", "c_ar", "geometrie_geojson"])
    q = q.rename(columns={"c_quinsee": "zone_id", "l_qu": "quartier", "c_ar": "arrondissement"})
    q["geometrie"] = q.geometrie_geojson.map(json.loads)
    return q.drop(columns="geometrie_geojson").sort_values(["arrondissement", "quartier"], ignore_index=True)


@st.cache_data
def charger_plu():
    plu = pd.read_parquet(PARQUET_DIR / "plu_touristique", columns=["geometrie_geojson"])
    return [json.loads(g) for g in plu.geometrie_geojson]


def _ajouter_quartier(df, quartiers):
    """Rattache chaque point au quartier administratif qui le contient (NaN hors de Paris)."""
    arbre = shapely.STRtree([_contour_en_metres(shape(g)) for g in quartiers.geometrie])
    i_point, i_quartier = arbre.query(_points(df), predicate="intersects")
    lien = pd.Series(i_quartier, index=i_point)
    lien = lien[~lien.index.duplicated()].reindex(range(len(df)))
    zones = quartiers[["quartier", "arrondissement"]].reindex(lien.to_numpy())
    return df.assign(quartier=zones.quartier.to_numpy(), arrondissement=zones.arrondissement.to_numpy())


def _parking(equipements):
    """Parking sur place uniquement : le stationnement dans la rue ou ailleurs ne compte pas."""
    sur_place = [e for e in equipements
                 if "on premises" in e and ("parking" in e or "garage" in e or "carport" in e)]
    if any(e.startswith("free") for e in sur_place):
        return "gratuit"
    return "payant" if sur_place else "non renseigné"


@st.cache_data(show_spinner="Chargement des logements…")
def charger_logements():
    colonnes = ["id", "latitude", "longitude", "room_type", "price", "accommodates", "bedrooms", "beds", "amenities",
                "number_of_reviews_ltm", "calculated_host_listings_count", "estimated_occupancy_l365d",
                "estimated_revenue_l365d", "review_scores_rating"]
    brut = pd.read_parquet(PARQUET_DIR / "annonces", columns=colonnes)
    brut = brut[brut.room_type == "Entire home/apt"].reset_index(drop=True)

    def nombre(colonne):
        return pd.to_numeric(brut[colonne], errors="coerce")

    df = pd.DataFrame({
        "id": brut.id,
        "latitude": nombre("latitude"),
        "longitude": nombre("longitude"),
        "prix_nuit": pd.to_numeric(brut.price.str.replace(r"[$,]", "", regex=True), errors="coerce"),
        "voyageurs": nombre("accommodates"),
        "chambres": nombre("bedrooms"),
        "lits": nombre("beds"),
        "nuits_an": nombre("estimated_occupancy_l365d"),
        "revenu_mois": nombre("estimated_revenue_l365d") / 12,
        "note": nombre("review_scores_rating"),
        "actif": nombre("number_of_reviews_ltm") > 0,
        "hote_particulier": nombre("calculated_host_listings_count") == 1,
    })

    # Équipements : liste JSON en texte, avec des espaces insécables dans certains libellés
    listes = brut.amenities.fillna("[]").map(lambda t: [e.replace("\xa0", " ").lower() for e in json.loads(t)])
    df["parking"] = listes.map(_parking)
    libelles = listes.explode().dropna()
    for nom, motif in EQUIPEMENTS.items():
        trouves = libelles.index[libelles.str.contains(motif, regex=True)]
        df[nom] = df.index.isin(trouves)

    df = _ajouter_quartier(df, charger_quartiers())
    return df.dropna(subset=["quartier"]).reset_index(drop=True)


@st.cache_data(show_spinner="Chargement des commerces…")
def charger_commerces():
    df = pd.read_parquet(PARQUET_DIR / "commerces",
                         columns=["ens", "activite", "famille", "codact", "latitude", "longitude"])
    df = df.rename(columns={"ens": "nom"})
    df["nom"] = df.nom.fillna("").str.strip().replace("", "Enseigne non renseignée")
    df["activite"] = df.activite.fillna("Activité non renseignée").str.replace(r"\s+", " ", regex=True)
    return df.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)


@st.cache_data(show_spinner="Chargement des stations…")
def charger_stations():
    """Une ligne par station ferrée (même nom = même station), avec toutes ses lignes."""
    df = pd.read_parquet(PARQUET_DIR / "arrets_lignes",
                         columns=["stop_name", "mode", "shortname", "stop_lat", "stop_lon"])
    df = df[df["mode"].isin(list(MODES_FERRES))].rename(
        columns={"stop_name": "nom", "stop_lat": "latitude", "stop_lon": "longitude"})

    # Paris et ses abords immédiats, avant de regrouper par nom (des homonymes existent en banlieue)
    paris = shapely.union_all([_contour_en_metres(shape(g)) for g in charger_quartiers().geometrie])
    df = df[shapely.dwithin(_points(df), paris, MARGE_STATIONS_M)].copy()

    df["mode"] = df["mode"].map(MODES_FERRES)

    def lignes(groupe):
        textes = []
        for mode in MODES_FERRES.values():
            noms = groupe.loc[groupe["mode"] == mode, "shortname"].dropna().unique()
            if len(noms):
                noms = sorted(noms, key=lambda n: (not n.isdigit(), int(n) if n.isdigit() else 0, n))
                textes.append(mode if list(noms) == [mode] else f"{mode} {', '.join(noms)}")
        return "\n".join(textes)

    groupes = df.groupby("nom")
    stations = groupes[["latitude", "longitude"]].mean()
    stations["lignes"] = groupes[["mode", "shortname"]].apply(lignes)
    return stations.reset_index()
