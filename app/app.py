"""Application : où implanter une conciergerie à Paris, et quels logements démarcher en premier.

Objectif : pour un profil de client enregistré (pour l'instant la conciergerie touristique), afficher ses
critères en lecture seule, classer les logements par score, puis proposer UN groupe de X logements proches.
Quand le groupe est choisi, la carte ne garde que ses logements, ses commerces et ses stations.

Lancement : python app/app.py (ou bouton Run de PyCharm), ou streamlit run app/app.py.

Où regarder pour comprendre :
- section « 2. CALCUL DES POIDS ET CLASSEMENT » ci-dessous, et src/conciergerie/clients.py (noter_pandas) ;
- section « 3. MÉTHODE DE REGROUPEMENT » ci-dessous (fonction former_groupe).
Les versions avec curseurs dynamiques sont gardées en local dans app/_dynamique/ (hors du dépôt).
"""

import matplotlib
import numpy as np
import pandas as pd
import pydeck as pdk
import shapely
import streamlit as st

from conciergerie import CLEAN_DIR, GOLD_DIR
from conciergerie.clients import CLIENTS, COMMISSION, CRITERES, SERVICES, TAUX_ACCEPTATION, noter_pandas
from donnees import en_metres

# Lancé avec « python app/app.py » : on relance le fichier avec Streamlit
if __name__ == "__main__" and not st.runtime.exists():
    import sys
    from streamlit.web import cli
    sys.argv = ["streamlit", "run", __file__, *sys.argv[1:]]
    sys.exit(cli.main())

# Paramètres
PROFILS_DISPONIBLES = ["touristique"]  # haut de gamme et sans agence : à venir
SERVICE = "cles"                        # service confié aux commerces pour le profil touristique
QUARTIER_MIN = 20                       # logements retenus pour qu'un quartier soit classé
CENTRES_MAX = 500                       # regroupement : centres essayés, parmi les meilleurs scores
NOMS_CRITERES = {"transports": "Transports", "revenu": "Revenu", "commerces": "Commerces du quotidien",
                 "partenaires": "Commerces partenaires", "densite": "Densité"}
MESURES = {"transports": "distance à la station de métro, RER, tram ou train la plus proche",
           "revenu": "revenu mensuel estimé, plafonné à 90 nuits par an",
           "commerces": "commerces alimentaires et pharmacies à moins de 300 m",
           "partenaires": "commerces pouvant garder les clés (pharmacies comprises) à 300 m, laveries à 500 m",
           "densite": "autres logements actifs à moins de 300 m"}
COULEUR_GROUPE, COULEUR_COMMERCE, COULEUR_STATION = [200, 40, 50], [227, 155, 59], [122, 62, 157]

st.set_page_config(page_title="Conciergeries Paris", layout="wide")


def euros(x):
    return f"{x:,.0f} €".replace(",", " ")


# --- Données (tables Gold et Clean) ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Chargement des logements…")
def charger_logements():
    logements = pd.read_parquet(GOLD_DIR / "annonces_indicateurs")
    noms = pd.read_parquet(GOLD_DIR / "zones", columns=["zone_id", "type_zone", "nom"])
    noms = noms[noms.type_zone == "quartier"].rename(columns={"zone_id": "quartier_code", "nom": "nom_quartier"})
    return logements.merge(noms[["quartier_code", "nom_quartier"]], on="quartier_code", how="left")


@st.cache_data(show_spinner="Chargement des commerces et des stations…")
def charger_lieux():
    commerces = pd.read_parquet(CLEAN_DIR / "points_interet",
                                columns=["nom", "categorie", "partenaire_possible", "latitude", "longitude"])
    commerces = commerces[commerces.partenaire_possible | commerces.categorie.isin(["alimentation", "pharmacie"])]
    stations = pd.read_parquet(CLEAN_DIR / "stations", columns=["nom", "mode", "latitude", "longitude"])
    stations = stations[stations["mode"] != "Bus"]  # même règle que le critère transports
    return commerces, stations


def dans_rayon(lieux, centre, rayon_m):
    """Lieux à moins de rayon_m mètres (à vol d'oiseau) du centre."""
    x, y = en_metres(lieux.longitude, lieux.latitude)
    cx, cy = en_metres([centre.longitude], [centre.latitude])
    return lieux[np.hypot(x - cx[0], y - cy[0]) <= rayon_m]


# ==============================================================================================================
# 1. PROFIL DU CLIENT (lecture seule) : critères et poids enregistrés dans src/conciergerie/clients.py
# ==============================================================================================================
st.title("Où implanter une conciergerie à Paris ?")
nom_profil = st.selectbox("Type de client", PROFILS_DISPONIBLES, format_func=lambda k: CLIENTS[k]["nom"],
                          help="Profils enregistrés. Haut de gamme et sans agence : à venir.")
profil = CLIENTS[nom_profil]

filtres = profil["filtres"]
criteres_profil = pd.DataFrame({
    "Critère enregistré": ["Logement actif", "Numéro d'enregistrement", "Prix", "Chambres", "Arrivée",
                           "Séjour minimum", "Commerces partenaires"],
    "Valeur": ["au moins un avis sur 12 mois", "valide", "publié (pas estimé)",
               f"{filtres['chambres_max']} au plus (studio ou 1 chambre)", "autonome",
               f"{filtres['nuits_min_max']} nuits ou moins",
               f"{SERVICES[SERVICE]['nom'].lower()}, {TAUX_ACCEPTATION:.0%} acceptent".replace("%", " %")]})
poids_profil = pd.DataFrame({"Critère": [NOMS_CRITERES[c] for c in CRITERES],
                             "Ce qui est mesuré": [MESURES[c] for c in CRITERES],
                             "Poids": [profil["poids"][c] for c in CRITERES]})

colonne_filtres, colonne_poids = st.columns([2, 3])
with colonne_filtres:
    st.markdown(f"**{profil['nom']}** : {profil['besoin']}.")
    st.dataframe(criteres_profil, hide_index=True, use_container_width=True)
with colonne_poids:
    st.dataframe(poids_profil[["Critère", "Poids", "Ce qui est mesuré"]], hide_index=True, use_container_width=True,
                 column_config={"Poids": st.column_config.NumberColumn("Poids (sur 100)", format="%d")})


# ==============================================================================================================
# 2. CALCUL DES POIDS ET CLASSEMENT
#    Le calcul est dans src/conciergerie/clients.py, fonction noter_pandas (même calcul que le notebook 06a) :
#    a. filtrer les logements du profil ;
#    b. noter chaque critère de 0 à 100 en comparant les logements retenus entre eux (rang) ;
#    c. score = somme des notes × poids / 100 ;
#    d. classer les quartiers par score moyen, les logements par score.
# ==============================================================================================================
@st.cache_data(show_spinner="Calcul des scores…")
def classer(nom):
    return noter_pandas(charger_logements(), CLIENTS[nom], TAUX_ACCEPTATION, service=SERVICE)


notes = classer(nom_profil)
par_quartier = (notes.groupby(["nom_quartier", "arrondissement"])
                .agg(logements=("score", "size"), score=("score", "mean")).reset_index())
top5 = par_quartier[par_quartier.logements >= QUARTIER_MIN].nlargest(5, "score").round(0)
top5["quartier"] = top5.nom_quartier + " (" + top5.arrondissement.astype(str) + "e)"


# ==============================================================================================================
# 3. MÉTHODE DE REGROUPEMENT : un groupe de X logements proches, au meilleur score moyen
#    a. chaque logement parmi les CENTRES_MAX meilleurs scores sert tour à tour de centre ;
#    b. on liste les logements retenus à moins du rayon autour de ce centre (index spatial STRtree) ;
#    c. le groupe = le centre + les X − 1 voisins au meilleur score ;
#    d. on garde le groupe au meilleur score moyen.
#    Méthode gloutonne : rapide, mais sans garantie d'avoir le meilleur groupe possible.
# ==============================================================================================================
@st.cache_data(show_spinner="Recherche du meilleur groupe…")
def former_groupe(table, nb, rayon_m):
    """Meilleur groupe de nb logements dans un rayon de rayon_m mètres autour d'un centre, ou None."""
    table = table.reset_index(drop=True)
    x, y = en_metres(table.longitude, table.latitude)
    points = shapely.points(x, y)
    arbre = shapely.STRtree(points)
    scores = table.score.to_numpy()
    meilleur, meilleur_score = None, -1.0
    for centre in np.argsort(-scores)[:CENTRES_MAX]:
        voisins = arbre.query(points[centre], predicate="dwithin", distance=rayon_m)
        voisins = voisins[voisins != centre]
        if len(voisins) < nb - 1:
            continue
        groupe = np.concatenate([[centre], voisins[np.argsort(-scores[voisins])][:nb - 1]])
        if scores[groupe].mean() > meilleur_score:
            meilleur, meilleur_score = groupe, scores[groupe].mean()
    if meilleur is None:
        return None
    groupe = table.iloc[meilleur].copy()
    groupe["distance_centre_m"] = np.hypot(x[meilleur] - x[meilleur[0]], y[meilleur] - y[meilleur[0]])
    return groupe


st.divider()
reglage_nb, reglage_rayon, reglage_vue = st.columns([1, 1, 2])
nb_logements = reglage_nb.number_input("Logements dans le groupe (X)", 2, 15, 5)
rayon = reglage_rayon.number_input("Rayon du groupe (m)", 300, 1500, 400, step=50,
                                   help="300 m minimum : les positions Airbnb sont approximatives.")
groupe = former_groupe(notes, nb_logements, rayon)
vue = reglage_vue.radio("Afficher", ["Tout Paris", "Groupe 1"], horizontal=True, disabled=groupe is None)
if groupe is None:
    st.warning(f"Aucun groupe de {nb_logements} logements ne tient dans un rayon de {rayon} m. "
               "Réduisez X ou agrandissez le rayon.")

# --- Indicateurs, carte et tableaux ---------------------------------------------------------------------------
palette = matplotlib.colormaps["viridis"]


def couche(df, couleur, rayon_m, pixels, nom):
    return pdk.Layer("ScatterplotLayer", id=nom, data=df, get_position="[longitude, latitude]",
                     get_fill_color=couleur, get_radius=rayon_m, radius_min_pixels=pixels, pickable=True,
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=0.5)


if vue == "Tout Paris":
    indicateurs = st.columns(3)
    indicateurs[0].metric("Logements retenus", f"{len(notes):,}".replace(",", " "))
    indicateurs[1].metric("Revenu mensuel médian", euros(notes.mesure_revenu.median()))
    indicateurs[2].metric(f"Commission médiane ({COMMISSION:.0%})".replace("%", " %"),
                          euros(notes.mesure_revenu.median() * COMMISSION))

    gauche, droite = st.columns([1, 1])
    with gauche:
        st.subheader("Les 5 meilleurs quartiers")
        st.dataframe(top5[["quartier", "score", "logements"]], hide_index=True, use_container_width=True,
                     column_config={"quartier": "Quartier", "logements": "Logements",
                                    "score": st.column_config.ProgressColumn("Score moyen", min_value=0,
                                                                             max_value=100, format="%d")})
        st.caption("Rouge sur la carte : le groupe 1. Choisissez « Groupe 1 » pour ne garder que lui.")
    carte = notes[["latitude", "longitude", "score", "nom_quartier", "mesure_revenu"]].copy()
    carte["couleur"] = [[int(255 * v) for v in palette(s / 100)[:3]] + [150] for s in carte.score]
    carte["texte"] = (carte.nom_quartier.fillna("") + " · score " + carte.score.round(0).astype(int).astype(str)
                      + " · " + carte.mesure_revenu.map(euros) + " / mois")
    couches = [couche(carte, "couleur", 25, 2, "logements")]
    if groupe is not None:
        couches.append(couche(groupe.assign(texte="Groupe 1 · " + groupe.nom_quartier.fillna("")),
                              [*COULEUR_GROUPE, 240], 60, 7, "groupe"))
    with droite:
        st.subheader("Score des logements retenus")
        st.pydeck_chart(pdk.Deck(layers=couches, tooltip={"text": "{texte}"}, map_style=pdk.map_styles.CARTO_ROAD,
                                 initial_view_state=pdk.ViewState(latitude=48.8566, longitude=2.3422, zoom=11)),
                        height=430)

else:
    # Vue du groupe : tout le reste est retiré, il ne reste que ses logements, commerces et stations
    centre = groupe.iloc[0]
    commerces, stations = charger_lieux()
    commerces_groupe = dans_rayon(commerces, centre, rayon)
    stations_groupe = dans_rayon(stations, centre, rayon)
    revenu = groupe.mesure_revenu.sum()

    fiche = st.columns(4)
    fiche[0].metric("Score moyen", f"{groupe.score.mean():.0f} / 100")
    fiche[1].metric("Revenu mensuel du groupe", euros(revenu))
    fiche[2].metric(f"Commission ({COMMISSION:.0%})".replace("%", " %"), euros(revenu * COMMISSION))
    fiche[3].metric("Commerces / stations", f"{len(commerces_groupe)} / {len(stations_groupe)}",
                    help=f"Dans un rayon de {rayon} m autour du centre du groupe.")

    couches = [
        pdk.Layer("ScatterplotLayer", id="rayon", data=groupe.head(1), get_position="[longitude, latitude]",
                  get_radius=rayon, get_fill_color=[*COULEUR_GROUPE, 25], stroked=True,
                  get_line_color=[*COULEUR_GROUPE, 200], line_width_min_pixels=2, pickable=False),
        couche(commerces_groupe.assign(texte=commerces_groupe.nom.fillna("") + " · " + commerces_groupe.categorie),
               [*COULEUR_COMMERCE, 200], 6, 3, "commerces"),
        couche(stations_groupe.assign(texte=stations_groupe.nom + " · " + stations_groupe["mode"]),
               [*COULEUR_STATION, 230], 18, 7, "stations"),
        couche(groupe.assign(texte="Logement · score " + groupe.score.round(0).astype(int).astype(str)
                             + " · " + groupe.mesure_revenu.map(euros) + " / mois"),
               [*COULEUR_GROUPE, 240], 22, 9, "groupe"),
    ]
    st.markdown(f"<span style='color:rgb{tuple(COULEUR_GROUPE)}'>●</span> Logements du groupe &nbsp; "
                f"<span style='color:rgb{tuple(COULEUR_COMMERCE)}'>●</span> Commerces &nbsp; "
                f"<span style='color:rgb{tuple(COULEUR_STATION)}'>●</span> Stations (métro, RER, tram, train)",
                unsafe_allow_html=True)
    st.pydeck_chart(pdk.Deck(layers=couches, tooltip={"text": "{texte}"}, map_style=pdk.map_styles.CARTO_ROAD,
                             initial_view_state=pdk.ViewState(latitude=centre.latitude, longitude=centre.longitude,
                                                              zoom=float(15.5 - np.log2(rayon / 400)))),
                    height=520)

    st.subheader("Les logements du groupe")
    tableau = groupe.assign(lien="https://www.airbnb.fr/rooms/" + groupe.id,
                            commission=groupe.mesure_revenu * COMMISSION)
    st.dataframe(tableau[["lien", "nom_quartier", "score", "mesure_revenu", "commission", "mesure_transports",
                          "distance_centre_m"]],
                 hide_index=True, use_container_width=True,
                 column_config={
                     "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
                     "nom_quartier": "Quartier", "score": st.column_config.NumberColumn("Score", format="%.0f"),
                     "mesure_revenu": st.column_config.NumberColumn("Revenu / mois", format="%.0f €"),
                     "commission": st.column_config.NumberColumn("Commission / mois", format="%.0f €"),
                     "mesure_transports": st.column_config.NumberColumn("Station la plus proche", format="%.0f m"),
                     "distance_centre_m": st.column_config.NumberColumn("Distance au centre", format="%.0f m"),
                 })

st.caption("Revenus estimés par Inside Airbnb (prix supposés en euros) ; positions Airbnb approximatives, distances "
           "à vol d'oiseau ; partenaires possibles, pas confirmés. Sources : Inside Airbnb, Apur, OSM, IDFM.")
