"""Application : carte interactive et recherche de logements pour une conciergerie.

Objectif : filtrer les logements Airbnb de Paris selon le type de bien, les commerces et les transports
à proximité, puis proposer des groupes de X logements proches dont le revenu mensuel approche un montant S.
Lancement : python app/app.py (ou bouton Run de PyCharm), ou streamlit run app/app.py.
La page « Profils clients » (app/pages) s'ouvre depuis la barre latérale.

Le taux d'acceptation des commerces partenaires est réglable (10 % par défaut).
À venir : score des zones et top 5 (gold/zones).
"""

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
from shapely.geometry import shape

from donnees import (CODES_CLES, CODES_LINGE, EQUIPEMENTS, charger_commerces, charger_logements, charger_plu,
                     charger_quartiers, charger_stations, compter_autour, en_metres)
from groupes import former_groupes

# Lancé avec « python app/app.py » : on relance le fichier avec Streamlit
if __name__ == "__main__" and not st.runtime.exists():
    import sys
    from streamlit.web import cli
    sys.argv = ["streamlit", "run", __file__, *sys.argv[1:]]
    sys.exit(cli.main())

# Paramètres d'affichage
PRIX_MAX = 1000  # borne haute du curseur : à cette valeur, aucun plafond n'est appliqué
COULEURS = {"logements": [46, 111, 158], "commerces": [227, 155, 59], "stations": [122, 62, 157]}
COULEURS_GROUPES = [[200, 40, 50], [25, 135, 85], [215, 60, 150]]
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

    st.header("Groupe de logements")
    nb_logements = st.number_input("Nombre de logements (X)", 2, 20, 5)
    rayon_groupe = st.slider("Rayon du groupe (m)", 300, 1500, 400, step=50,
                             help="300 m minimum : les positions Airbnb sont approximatives.")
    viser_revenu = st.checkbox("Viser un revenu mensuel", value=True)
    revenu_cible = st.number_input("Revenu mensuel du groupe (S, en €)", 500, 200_000, 6500, step=500,
                                   disabled=not viser_revenu, help="Somme des loyers du groupe, avant commission.")
    tolerance = st.slider("Écart accepté autour de S (%)", 1, 30, 10, disabled=not viser_revenu)
    regle_90 = st.checkbox("Plafonner les revenus à 90 nuits par an", value=True,
                           help="Limite légale pour la location d'une résidence principale à Paris.")
    commission = st.radio("Commission", [0.20, 0.25], format_func=lambda c: f"{c:.0%}".replace("%", " %"),
                          horizontal=True)

    st.header("Logement")
    types = st.multiselect("Type", ["Studio", "1 chambre", "2 chambres", "3 chambres", "4 chambres et plus"],
                           placeholder="Tous")
    lits_min = st.number_input("Lits (minimum)", 1, 10, 1)
    voyageurs_min = st.number_input("Voyageurs (minimum)", 1, 16, 1)
    parking = st.selectbox("Parking sur place", ["Indifférent", "Gratuit ou payant", "Gratuit"])
    equipements = st.multiselect("Équipements", list(EQUIPEMENTS), placeholder="Indifférent")
    prix_min, prix_max = st.slider("Prix par nuit (€)", 0, PRIX_MAX, (0, PRIX_MAX), step=10,
                                   help=f"À {PRIX_MAX} €, aucun plafond n'est appliqué.")
    licences = st.multiselect("Numéro d'enregistrement", sorted(logements.categorie_licence.unique()),
                              default=["numéro valide"], placeholder="Indifférent")
    avec_prix = st.checkbox("Seulement les prix publiés", value=True,
                            help="Sinon, inclut les prix estimés par la médiane de logements comparables.")
    actifs = st.checkbox("Seulement les logements actifs", value=True, help="Au moins un avis sur 12 mois.")

    st.header("Commerces à proximité")
    familles = sorted(commerces.famille.dropna().unique())
    choix_commerces = st.multiselect("Types de commerces", [CLES, LINGE, *familles],
                                     default=["Alimentaire"], placeholder="Aucun")
    rayon_commerces = st.slider("Rayon commerces (m)", 100, 1000, 300, step=50)
    commerces_min = st.number_input("Nombre minimum de commerces", 0, 500, 0)

    st.header("Commerces partenaires")
    taux_partenaires = st.slider("Commerces qui acceptent de devenir partenaires (%)", 1, 50, 10,
                                 help="Hypothèse : part des boulangeries, supérettes, tabacs, cordonniers… "
                                      "qui accepteraient de garder des clés.") / 100
    rayon_partenaires = st.slider("Rayon partenaires (m)", 100, 1000, 300, step=50)
    partenaires_min = st.number_input("Partenaires attendus (minimum)", 0.0, 20.0, 0.0, step=0.5,
                                      help="Commerces éligibles dans le rayon × taux d'acceptation.")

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
masque &= (logements.prix_nuit >= prix_min) & ((logements.prix_nuit <= prix_max) | (prix_max == PRIX_MAX))
if avec_prix:
    masque &= ~logements.prix_impute
if licences:
    masque &= logements.categorie_licence.isin(licences)
if actifs:
    masque &= logements.actif

# Un commerce peut répondre à plusieurs choix (une boulangerie : alimentaire et remise de clés) : compté une fois
commerces_choisis = commerces[commerces.famille.isin(choix_commerces)
                              | (commerces.codact.isin(CODES_CLES) & (CLES in choix_commerces))
                              | (commerces.codact.isin(CODES_LINGE) & (LINGE in choix_commerces))]

selection = logements[masque].copy()
selection["revenu_mois"] = (selection.revenu_an_90_nuits if regle_90 else selection.revenu_an) / 12
selection["nb_commerces"] = compter_autour(selection, commerces_choisis, rayon_commerces)
selection["nb_stations"] = compter_autour(selection, stations, rayon_stations)
# Partenaires attendus = commerces éligibles (clés) dans le rayon × taux d'acceptation choisi
selection["partenaires_attendus"] = compter_autour(
    selection, commerces[commerces.codact.isin(CODES_CLES)], rayon_partenaires) * taux_partenaires
selection = selection[(selection.nb_commerces >= commerces_min) & (selection.nb_stations >= stations_min)
                      & (selection.partenaires_attendus >= partenaires_min)]


# --- Groupes --------------------------------------------------------------------------------------------------
@st.cache_data(show_spinner="Recherche des groupes…", max_entries=50)
def chercher_groupes(table, nb, rayon_m, cible, ecart):
    return former_groupes(table, nb, rayon_m, cible, ecart)


groupes, total_proche = chercher_groupes(selection, nb_logements, rayon_groupe,
                                         revenu_cible if viser_revenu else None, tolerance / 100)

# --- Indicateurs ----------------------------------------------------------------------------------------------
colonnes = st.columns(4)
colonnes[3].metric(f"Partenaires attendus à {rayon_partenaires} m (médiane)",
                   "–" if selection.empty else f"{selection.partenaires_attendus.median():.1f}".replace(".", ","),
                   help=f"Avec {taux_partenaires:.0%} d'acceptation.".replace("%", " %"))
colonnes[0].metric("Logements trouvés", nombre(len(selection)))
colonnes[1].metric("Prix médian par nuit", nombre(selection.prix_nuit.median(), " €"))
colonnes[2].metric("Revenu mensuel médian estimé", nombre(selection.revenu_mois.median(), " €"))
if selection.empty:
    st.warning("Aucun logement ne respecte tous ces critères. Réduisez un minimum ou agrandissez un rayon.")

elif not groupes and total_proche is not None:
    st.warning(f"Aucun groupe de {nb_logements} logements n'atteint {nombre(revenu_cible, ' €')} par mois à "
               f"{tolerance} % près. Le total le plus proche trouvé est {nombre(total_proche, ' €')}.")
elif not groupes:
    st.warning(f"Aucun groupe de {nb_logements} logements ne tient dans un rayon de {rayon_groupe} m avec ces "
               "critères. Réduisez X, agrandissez le rayon ou assouplissez les filtres.")

# --- Carte ----------------------------------------------------------------------------------------------------
# Emprise de la zone choisie, pour centrer la carte et n'envoyer que les lieux utiles
bornes = np.array([shape(g).bounds for g in zone.geometrie])
ouest, sud = bornes[:, :2].min(axis=0)
est, nord = bornes[:, 2:].max(axis=0)

noms_groupes = [f"Groupe {i}" for i in range(1, len(groupes) + 1)]
cadrage = st.radio("Centrer la carte sur", ["Toute la zone", *noms_groupes], horizontal=True) if groupes else None
if cadrage in noms_groupes:
    ancre = groupes[noms_groupes.index(cadrage)].iloc[0]
    marge_lat = rayon_groupe / 111_195
    ouest, est = ancre.longitude - marge_lat * 1.52, ancre.longitude + marge_lat * 1.52
    sud, nord = ancre.latitude - marge_lat, ancre.latitude + marge_lat


def dans_emprise(df, marge_m):
    """Lieux situés dans la zone affichée, élargie du rayon de recherche."""
    x, y = en_metres(df.longitude, df.latitude)
    (x0, x1), (y0, y1) = en_metres([ouest, est], [sud, nord])
    return df[(x >= x0 - marge_m) & (x <= x1 + marge_m) & (y >= y0 - marge_m) & (y <= y1 + marge_m)]


def couche_points(df, nom, rayon_m, pixels_min, couleur=None):
    couleur = couleur or [*COULEURS[nom], 190]
    # L'infobulle reprend la couleur du point ; seules les colonnes affichées sont envoyées au navigateur
    df = df[["longitude", "latitude", "titre", "details"]].assign(couleur="rgb({}, {}, {})".format(*couleur[:3]))
    return pdk.Layer("ScatterplotLayer", id=nom, data=df,
                     get_position="[longitude, latitude]", get_fill_color=couleur,
                     get_radius=rayon_m, radius_min_pixels=pixels_min, radius_max_pixels=14,
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=0.5,
                     pickable=True, auto_highlight=True,
                     highlight_color=[255, 255, 255, 90])  # point survolé éclairci, sans changer de teinte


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
        f"Prix : {nombre(l.prix_nuit, ' € / nuit')}" + (" (estimé)" if l.prix_impute else ""),
        f"Revenu estimé : {nombre(l.revenu_mois, ' € / mois')}" + (" (plafond 90 nuits)" if regle_90 else ""),
        f"Occupation estimée : {nombre(l.nuits_an, ' nuits / an')}",
        f"Parking sur place : {l.parking}",
        "Note : " + ("non renseignée" if pd.isna(l.note) else f"{l.note:.2f} / 5".replace(".", ",")),
        f"Commerces à {rayon_commerces} m : {l.nb_commerces} · Stations à {rayon_stations} m : {l.nb_stations}",
        f"Partenaires attendus à {rayon_partenaires} m : {l.partenaires_attendus:.1f}".replace(".", ","),
    ])


def avec_infobulle(df, prefixe):
    return df.assign(titre=prefixe + " · " + df.quartier, details=[details_logement(l) for l in df.itertuples()])


# Les logements hors groupe sont estompés pour faire ressortir les groupes
couches.append(couche_points(avec_infobulle(selection, "Logement Airbnb"), "logements", 14, 3,
                             [*COULEURS["logements"], 90] if groupes else None))
for nom, groupe, couleur in zip(noms_groupes, groupes, COULEURS_GROUPES):
    couches.append(pdk.Layer("ScatterplotLayer", id=f"rayon {nom}", data=groupe[["longitude", "latitude"]].head(1),
                             get_position="[longitude, latitude]", get_radius=rayon_groupe,
                             get_fill_color=[*couleur, 35], stroked=True, get_line_color=[*couleur, 220],
                             line_width_min_pixels=2, pickable=False))
    couches.append(couche_points(avec_infobulle(groupe, nom), nom, 22, 7, [*couleur, 240]))

# Stations en dernier : peu nombreuses, elles restent visibles au-dessus des logements
if voir_stations:
    s = dans_emprise(stations, rayon_stations)
    s = s.assign(titre=s.nom, details=s.lignes)
    couches.append(couche_points(s, "stations", 30, 6))

# Zoom adapté à la taille de la zone (un degré de latitude est 1,52 fois plus haut qu'un degré de longitude)
etendue = max((est - ouest) / 900, (nord - sud) * 1.52 / 600)
vue = pdk.ViewState(latitude=(sud + nord) / 2, longitude=(ouest + est) / 2,
                    zoom=float(np.log2(360 / (512 * etendue))) - 0.2)
# Bande, pastille et titre à la couleur du point survolé (titre éclairci pour rester lisible sur fond sombre)
infobulle = {"html": "<div style='border-left: 6px solid {couleur}; padding: 10px 12px'>"
                     "<span style='color: {couleur}; font-size: 18px; line-height: 1'>●</span> "
                     "<b style='color: color-mix(in srgb, {couleur} 50%, white)'>{titre}</b><br/>{details}</div>",
             "style": {"whiteSpace": "pre-line", "backgroundColor": "#1F2933", "color": "white", "fontSize": "13px",
                       "padding": "0", "borderRadius": "4px", "overflow": "hidden"}}

legende = {"logements": "Logements", "commerces": "Commerces", "stations": "Stations (métro, RER, tram, train)"}
puces = [(COULEURS[k], v) for k, v in legende.items()] + list(zip(COULEURS_GROUPES, noms_groupes))
st.markdown(" &nbsp; ".join(f"<span style='color:rgb{tuple(c)}'>●</span> {v}" for c, v in puces),
            unsafe_allow_html=True)
st.pydeck_chart(pdk.Deck(layers=couches, initial_view_state=vue, tooltip=infobulle,
                         map_style=pdk.map_styles.CARTO_ROAD), height=620)

# --- Détails --------------------------------------------------------------------------------------------------
def tableau_logements(df, colonnes_en_plus=()):
    df = df.assign(lien="https://www.airbnb.fr/rooms/" + df.id)
    st.dataframe(
        df[["lien", "quartier", "chambres", "lits", "voyageurs", "prix_nuit", "revenu_mois", *colonnes_en_plus,
            "nuits_an", "parking", "note", "nb_commerces", "nb_stations", "partenaires_attendus"]],
        hide_index=True,
        column_config={
            "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
            "quartier": "Quartier", "chambres": "Chambres", "lits": "Lits", "voyageurs": "Voyageurs",
            "prix_nuit": st.column_config.NumberColumn("Prix / nuit", format="%.0f €"),
            "revenu_mois": st.column_config.NumberColumn("Revenu estimé / mois", format="%.0f €"),
            "commission_mois": st.column_config.NumberColumn("Commission / mois", format="%.0f €"),
            "distance_ancrage_m": st.column_config.NumberColumn("Distance au centre", format="%.0f m"),
            "nuits_an": "Nuits estimées / an", "parking": "Parking", "note": "Note",
            "nb_commerces": f"Commerces à {rayon_commerces} m", "nb_stations": f"Stations à {rayon_stations} m",
            "partenaires_attendus": st.column_config.NumberColumn(f"Partenaires attendus à {rayon_partenaires} m",
                                                                  format="%.1f"),
        })


if groupes:
    with st.expander(f"Groupes proposés ({len(groupes)})", expanded=True):
        st.caption("Classés par compacité, puis par " + ("proximité avec S" if viser_revenu else "revenu") +
                   ". Aucun logement en commun. "
                   "Le centre est le premier logement de chaque groupe.")
        for onglet, groupe in zip(st.tabs(noms_groupes), groupes):
            with onglet:
                total = groupe.revenu_mois.sum()
                ecart = f"{total / revenu_cible - 1:+.1%} par rapport à S".replace(".", ",").replace("%", " %")
                fiche = st.columns(4)
                fiche[0].metric("Revenu mensuel estimé", nombre(total, " €"),
                                ecart if viser_revenu else None, delta_color="off")
                fiche[1].metric("Commission mensuelle", nombre(total * commission, " €"))
                fiche[2].metric("Logement le plus éloigné", nombre(groupe.distance_ancrage_m.max(), " m"),
                                help="Distance au centre, à partir de positions approximatives.")
                fiche[3].metric("Commerces / stations (médiane)",
                                f"{groupe.nb_commerces.median():.0f} / {groupe.nb_stations.median():.0f}")
                tableau_logements(groupe.assign(commission_mois=groupe.revenu_mois * commission),
                                  ["commission_mois", "distance_ancrage_m"])

with st.expander(f"Tous les logements trouvés ({nombre(len(selection))})"):
    st.caption("Les 200 premiers, par revenu mensuel estimé décroissant.")
    tableau_logements(selection.sort_values("revenu_mois", ascending=False).head(200))

st.caption("Revenus et occupation : estimations d'Inside Airbnb, pas des revenus réels. Prix affichés en $ dans la "
           "source et supposés en euros. Distances à vol d'oiseau ; positions Airbnb approximatives. "
           "Sources : Inside Airbnb (CC BY 4.0), Apur BDCOM 2023, Île-de-France Mobilités et Ville de Paris (ODbL). "
           "Fond de carte © OpenStreetMap, © CARTO.")
