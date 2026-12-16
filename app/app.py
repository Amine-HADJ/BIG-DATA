"""Application : carte interactive et recherche de logements pour une conciergerie.

Objectif : filtrer les logements Airbnb de Paris selon le type de bien, les commerces et les transports
à proximité, et les afficher sur une carte avec leurs détails au survol.
Lancement depuis la racine du projet : streamlit run app/app.py

À venir : groupes de X logements dans un rayon avec un revenu cible S, puis score des zones (gold/zones).
"""

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
from shapely.geometry import shape

from donnees import (CODES_CLES, CODES_LINGE, EQUIPEMENTS, charger_commerces, charger_logements, charger_plu,
                     charger_quartiers, charger_stations, compter_autour, en_metres)

# Paramètres d'affichage
PRIX_MAX = 1000  # borne haute du curseur : à cette valeur, aucun plafond n'est appliqué
COULEURS = {"logements": [46, 111, 158], "commerces": [227, 155, 59], "stations": [122, 62, 157]}
TOUT_PARIS, TOUS_QUARTIERS = "Tout Paris", "Tous les quartiers"
CLES, LINGE = "Remise de clés possible", "Laverie et pressing"

st.set_page_config(page_title="Conciergeries Paris", layout="wide")
st.title("Où implanter une conciergerie à Paris ?")

quartiers = charger_quartiers()
logements = charger_logements()
commerces = charger_commerces()
stations = charger_stations()


def nombre(valeur, unite=""):
    """Nombre au format français, ou mention explicite si la valeur manque."""
    return "non renseigné" if pd.isna(valeur) else f"{valeur:,.0f}".replace(",", " ") + unite


def nom_arrondissement(a):
    return a if a == TOUT_PARIS else ("1er" if a == 1 else f"{a}e") + " arrondissement"


# --- Critères -------------------------------------------------------------------------------------------------
with st.sidebar:
    st.header("Zone")
    arrondissement = st.selectbox("Arrondissement", [TOUT_PARIS, *range(1, 21)], index=11,
                                  format_func=nom_arrondissement)
    quartier = TOUS_QUARTIERS
    if arrondissement != TOUT_PARIS:
        noms = quartiers[quartiers.arrondissement == arrondissement].quartier.tolist()
        quartier = st.selectbox("Quartier", [TOUS_QUARTIERS, *noms])

    st.header("Logement")
    types = st.multiselect("Type", ["Studio", "1 chambre", "2 chambres", "3 chambres", "4 chambres et plus"],
                           placeholder="Tous")
    lits_min = st.number_input("Lits (minimum)", 1, 10, 1)
    voyageurs_min = st.number_input("Voyageurs (minimum)", 1, 16, 1)
    parking = st.selectbox("Parking sur place", ["Indifférent", "Gratuit ou payant", "Gratuit"])
    equipements = st.multiselect("Équipements", list(EQUIPEMENTS), placeholder="Indifférent")
    prix_min, prix_max = st.slider("Prix par nuit (€)", 0, PRIX_MAX, (0, PRIX_MAX), step=10,
                                   help=f"À {PRIX_MAX} €, aucun plafond n'est appliqué.")
    avec_prix = st.checkbox("Seulement les logements avec un prix", value=True)
    actifs = st.checkbox("Seulement les logements actifs", value=True, help="Au moins un avis sur 12 mois.")
    particuliers = st.checkbox("Seulement les hôtes à une seule annonce", value=False)

    st.header("Commerces à proximité")
    familles = sorted(commerces.famille.dropna().unique())
    choix_commerces = st.multiselect("Types de commerces", [CLES, LINGE, *familles],
                                     default=["Alimentaire"], placeholder="Aucun")
    rayon_commerces = st.slider("Rayon commerces (m)", 100, 1000, 300, step=50)
    commerces_min = st.number_input("Nombre minimum de commerces", 0, 500, 0)

    st.header("Transports à proximité")
    rayon_stations = st.slider("Rayon transports (m)", 100, 1500, 400, step=50)
    stations_min = st.number_input("Nombre minimum de stations", 0, 20, 0)

    st.header("Affichage")
    voir_commerces = st.checkbox("Commerces", value=True)
    voir_stations = st.checkbox("Stations", value=True)
    voir_plu = st.checkbox("Secteur PLU encadré", value=False,
                           help="Secteur où les nouveaux hébergements touristiques sont encadrés.")

# --- Filtrage -------------------------------------------------------------------------------------------------
zone = quartiers
masque = pd.Series(True, index=logements.index)
if arrondissement != TOUT_PARIS:
    zone = zone[zone.arrondissement == arrondissement]
    masque &= logements.arrondissement == arrondissement
if quartier != TOUS_QUARTIERS:
    zone = zone[zone.quartier == quartier]
    masque &= logements.quartier == quartier

if types:
    chambres_voulues = [0 if t == "Studio" else int(t[0]) for t in types]
    masque &= logements.chambres.clip(upper=4).isin(chambres_voulues)
if lits_min > 1:
    masque &= logements.lits >= lits_min
masque &= logements.voyageurs >= voyageurs_min
if parking != "Indifférent":
    masque &= logements.parking.isin(["gratuit"] if parking == "Gratuit" else ["gratuit", "payant"])
for equipement in equipements:
    masque &= logements[equipement]
# Un logement sans prix n'est écarté que si l'utilisateur le demande
prix_ok = (logements.prix_nuit >= prix_min) & ((logements.prix_nuit <= prix_max) | (prix_max == PRIX_MAX))
masque &= prix_ok | (logements.prix_nuit.isna() & (not avec_prix))
if actifs:
    masque &= logements.actif
if particuliers:
    masque &= logements.hote_particulier

# Un commerce peut répondre à plusieurs choix (une boulangerie : alimentaire et remise de clés) : compté une fois
commerces_choisis = commerces[commerces.famille.isin(choix_commerces)
                              | (commerces.codact.isin(CODES_CLES) & (CLES in choix_commerces))
                              | (commerces.codact.isin(CODES_LINGE) & (LINGE in choix_commerces))]

selection = logements[masque].copy()
selection["nb_commerces"] = compter_autour(selection, commerces_choisis, rayon_commerces)
selection["nb_stations"] = compter_autour(selection, stations, rayon_stations)
selection = selection[(selection.nb_commerces >= commerces_min) & (selection.nb_stations >= stations_min)]

# --- Indicateurs ----------------------------------------------------------------------------------------------
colonnes = st.columns(4)
colonnes[0].metric("Logements trouvés", nombre(len(selection)))
colonnes[1].metric("Prix médian par nuit", nombre(selection.prix_nuit.median(), " €"))
colonnes[2].metric("Revenu mensuel médian estimé", nombre(selection.revenu_mois.median(), " €"))
colonnes[3].metric("Hôtes à une seule annonce",
                   "–" if selection.empty else f"{selection.hote_particulier.mean():.0%}".replace("%", " %"))
if selection.empty:
    st.warning("Aucun logement ne respecte tous ces critères. Réduisez un minimum ou agrandissez un rayon.")

# --- Carte ----------------------------------------------------------------------------------------------------
# Emprise de la zone choisie, pour centrer la carte et n'envoyer que les lieux utiles
bornes = np.array([shape(g).bounds for g in zone.geometrie])
ouest, sud = bornes[:, :2].min(axis=0)
est, nord = bornes[:, 2:].max(axis=0)


def dans_emprise(df, marge_m):
    """Lieux situés dans la zone affichée, élargie du rayon de recherche."""
    x, y = en_metres(df.longitude, df.latitude)
    (x0, x1), (y0, y1) = en_metres([ouest, est], [sud, nord])
    return df[(x >= x0 - marge_m) & (x <= x1 + marge_m) & (y >= y0 - marge_m) & (y <= y1 + marge_m)]


def couche_points(df, nom, rayon_m, pixels_min):
    # Seules les colonnes affichées sont envoyées au navigateur
    return pdk.Layer("ScatterplotLayer", id=nom, data=df[["longitude", "latitude", "titre", "details"]],
                     get_position="[longitude, latitude]", get_fill_color=[*COULEURS[nom], 190],
                     get_radius=rayon_m, radius_min_pixels=pixels_min, radius_max_pixels=14,
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=0.5,
                     pickable=True, auto_highlight=True)


def couche_contours(geometries, nom, remplissage, trait):
    entites = [{"type": "Feature", "properties": {}, "geometry": g} for g in geometries]
    return pdk.Layer("GeoJsonLayer", id=nom, data={"type": "FeatureCollection", "features": entites},
                     get_fill_color=remplissage, get_line_color=trait, line_width_min_pixels=1.5, pickable=False)


couches = []
if voir_plu:
    couches.append(couche_contours(charger_plu(), "plu", [227, 155, 59, 60], [181, 101, 29, 160]))
couches.append(couche_contours(zone.geometrie, "quartiers", [0, 0, 0, 0], [70, 80, 90, 200]))

if voir_commerces and arrondissement == TOUT_PARIS:
    st.caption("Les commerces s'affichent quand un arrondissement est choisi ; ils sont bien pris en compte "
               "dans les filtres.")
elif voir_commerces:
    c = dans_emprise(commerces_choisis, rayon_commerces)
    c = c.assign(titre=c.nom, details="Commerce : " + c.activite)
    couches.append(couche_points(c, "commerces", 8, 2))


def details_logement(l):
    type_bien = "Studio" if l.chambres == 0 else f"Chambres : {nombre(l.chambres)}"
    return "\n".join([
        f"{type_bien} · Lits : {nombre(l.lits)} · Voyageurs : {nombre(l.voyageurs)}",
        f"Prix : {nombre(l.prix_nuit, ' € / nuit')}",
        f"Revenu estimé : {nombre(l.revenu_mois, ' € / mois')}",
        f"Occupation estimée : {nombre(l.nuits_an, ' nuits / an')}",
        f"Parking sur place : {l.parking}",
        "Note : " + ("non renseignée" if pd.isna(l.note) else f"{l.note:.2f} / 5".replace(".", ",")),
        f"Commerces à {rayon_commerces} m : {l.nb_commerces} · Stations à {rayon_stations} m : {l.nb_stations}",
    ])


points = selection.assign(titre="Logement Airbnb · " + selection.quartier,
                          details=[details_logement(l) for l in selection.itertuples()])
couches.append(couche_points(points, "logements", 14, 3))

# Stations en dernier : peu nombreuses, elles restent visibles au-dessus des logements
if voir_stations:
    s = dans_emprise(stations, rayon_stations)
    s = s.assign(titre=s.nom, details=s.lignes)
    couches.append(couche_points(s, "stations", 30, 6))

# Zoom adapté à la taille de la zone (un degré de latitude est 1,52 fois plus haut qu'un degré de longitude)
etendue = max((est - ouest) / 900, (nord - sud) * 1.52 / 600)
vue = pdk.ViewState(latitude=(sud + nord) / 2, longitude=(ouest + est) / 2,
                    zoom=float(np.log2(360 / (512 * etendue))) - 0.2)
infobulle = {"html": "<b>{titre}</b><br/>{details}",
             "style": {"whiteSpace": "pre-line", "backgroundColor": "#1F2933", "color": "white", "fontSize": "13px"}}

legende = {"logements": "Logements", "commerces": "Commerces", "stations": "Stations (métro, RER, tram, train)"}
st.markdown(" &nbsp; ".join(f"<span style='color:rgb{tuple(COULEURS[k])}'>●</span> {v}" for k, v in legende.items()),
            unsafe_allow_html=True)
st.pydeck_chart(pdk.Deck(layers=couches, initial_view_state=vue, tooltip=infobulle,
                         map_style=pdk.map_styles.CARTO_ROAD), height=620)

# --- Détails --------------------------------------------------------------------------------------------------
with st.expander(f"Détail des logements ({nombre(len(selection))})"):
    tableau = selection.sort_values("revenu_mois", ascending=False).head(200)
    tableau = tableau.assign(lien="https://www.airbnb.fr/rooms/" + tableau.id)
    st.caption("Les 200 premiers, par revenu mensuel estimé décroissant.")
    st.dataframe(
        tableau[["lien", "quartier", "chambres", "lits", "voyageurs", "prix_nuit", "revenu_mois", "nuits_an",
                 "parking", "note", "nb_commerces", "nb_stations"]],
        hide_index=True,
        column_config={
            "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
            "quartier": "Quartier", "chambres": "Chambres", "lits": "Lits", "voyageurs": "Voyageurs",
            "prix_nuit": st.column_config.NumberColumn("Prix / nuit", format="%.0f €"),
            "revenu_mois": st.column_config.NumberColumn("Revenu estimé / mois", format="%.0f €"),
            "nuits_an": "Nuits estimées / an", "parking": "Parking", "note": "Note",
            "nb_commerces": f"Commerces à {rayon_commerces} m", "nb_stations": f"Stations à {rayon_stations} m",
        })

st.caption("Revenus et occupation : estimations d'Inside Airbnb, pas des revenus réels. Prix affichés en $ dans la "
           "source et supposés en euros. Distances à vol d'oiseau ; positions Airbnb approximatives. "
           "Sources : Inside Airbnb (CC BY 4.0), Apur BDCOM 2023, Île-de-France Mobilités et Ville de Paris (ODbL). "
           "Fond de carte © OpenStreetMap, © CARTO.")
