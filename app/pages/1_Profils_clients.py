"""Page : score des logements selon le profil de la conciergerie (premier test statique).

Objectif : pour un des 3 profils fixes de clients.py, afficher les logements retenus, leur score, le top 5 des
quartiers et les 10 logements à contacter. Même calcul que le notebook 06a (clients.noter_pandas).
Lancement depuis la racine du projet : streamlit run app/app.py, puis page « Profils clients ».
"""

import matplotlib
import pandas as pd
import pydeck as pdk
import streamlit as st

from conciergerie import GOLD_DIR
from conciergerie.clients import (CLIENTS, COMMISSION, CRITERES, PART_RESTAURANTS, SERVICES, TAUX_ACCEPTATION,
                                  noter_pandas)

QUARTIER_MIN = 20  # logements retenus pour qu'un quartier soit classé
NOMS_CRITERES = {"transports": "Transports", "revenu": "Revenu", "commerces": "Commerces",
                 "partenaires": "Partenaires", "densite": "Densité"}

st.set_page_config(page_title="Profils clients", layout="wide")
st.title("Où s'implanter selon le profil de la conciergerie ?")


@st.cache_data(show_spinner="Chargement de gold/annonces_indicateurs…")
def charger_gold():
    logements = pd.read_parquet(GOLD_DIR / "annonces_indicateurs")
    noms = pd.read_parquet(GOLD_DIR / "zones", columns=["zone_id", "type_zone", "nom"])
    noms = noms[noms.type_zone == "quartier"].rename(columns={"zone_id": "quartier_code", "nom": "nom_quartier"})
    return logements.merge(noms[["quartier_code", "nom_quartier"]], on="quartier_code", how="left")


@st.cache_data(show_spinner="Calcul des scores…")
def noter(nom_profil, taux, service, part_restaurants):
    return noter_pandas(charger_gold(), CLIENTS[nom_profil], taux, service=service, part_restaurants=part_restaurants)


def decrire_filtres(filtres):
    """Filtres du profil en clair."""
    textes = {"chambres_max": lambda v: f"{v} chambre au plus", "arrivee_autonome": lambda v: "arrivée autonome",
              "nuits_min_max": lambda v: f"séjour minimum de {v} nuits ou moins",
              "note_min": lambda v: f"note de {v} ou plus".replace(".", ","),
              "cles_sans_agence": lambda v: "arrivée autonome ou au moins 2 partenaires attendus à 300 m"}
    return ", ".join(textes[k](v) for k, v in filtres.items())


def pourcent(x):
    return f"{x:.0%}".replace("%", " %")


# --- Réglages -------------------------------------------------------------------------------------------------
with st.sidebar:
    st.header("Profil")
    nom_profil = st.radio("Conciergerie", list(CLIENTS), format_func=lambda k: CLIENTS[k]["nom"])
    profil = CLIENTS[nom_profil]
    st.caption(profil["besoin"])

    st.header("Commerces partenaires")
    service = st.radio("Service confié aux commerces", list(SERVICES), format_func=lambda k: SERVICES[k]["nom"])
    part_restaurants = PART_RESTAURANTS
    if service == "bagages":
        part_restaurants = st.slider("Restaurants comptés comme partenaires (%)", 0, 100,
                                     int(PART_RESTAURANTS * 100), step=5,
                                     help="Un restaurant a rarement la place de garder des valises.") / 100
    taux = st.slider("Commerces qui acceptent (%)", 1, 50, int(TAUX_ACCEPTATION * 100),
                     help="Sert au filtre du profil sans agence : un logement est couvert à partir de "
                          "2 partenaires attendus.") / 100

notes = noter(nom_profil, taux, service, part_restaurants)

# --- Profil et indicateurs ------------------------------------------------------------------------------------
gauche, droite = st.columns([2, 3])
with gauche:
    st.subheader(profil["nom"])
    st.dataframe(pd.DataFrame({"Critère": [NOMS_CRITERES[c] for c in CRITERES],
                               "Poids": [profil["poids"][c] for c in CRITERES]}),
                 hide_index=True, use_container_width=True)
    st.caption("Filtres communs : logement actif, numéro d'enregistrement valide, prix publié. "
               f"Filtres du profil : {decrire_filtres(profil['filtres'])}.")
with droite:
    c = st.columns(3)
    c[0].metric("Logements retenus", f"{len(notes):,}".replace(",", " "))
    c[1].metric("Revenu mensuel médian", f"{notes.mesure_revenu.median():,.0f} €".replace(",", " "),
                help="Estimation Inside Airbnb, plafonnée à 90 nuits par an.")
    c[2].metric("Commission médiane", f"{notes.mesure_revenu.median() * COMMISSION:,.0f} €".replace(",", " "),
                help=f"Commission de {pourcent(COMMISSION)}.")

    # Top 5 des quartiers : score moyen des logements retenus
    par_quartier = (notes.groupby(["nom_quartier", "arrondissement"])
                    .agg(logements=("score", "size"), score=("score", "mean"),
                         **{NOMS_CRITERES[c]: (f"note_{c}", "mean") for c in CRITERES})
                    .reset_index())
    top5 = (par_quartier[par_quartier.logements >= QUARTIER_MIN].sort_values("score", ascending=False).head(5)
            .round(1).rename(columns={"nom_quartier": "Quartier", "arrondissement": "Arr.",
                                      "logements": "Logements", "score": "Score moyen"}))
    st.markdown("**Top 5 des quartiers** (score moyen, quartiers d'au moins 20 logements retenus)")
    st.dataframe(top5, hide_index=True, use_container_width=True)

# --- Carte ----------------------------------------------------------------------------------------------------
a_contacter = notes.sort_values(["score", "mesure_revenu"], ascending=False).head(10)
palette = matplotlib.colormaps["viridis"]
carte = notes[["latitude", "longitude", "score", "nom_quartier", "mesure_revenu"]].copy()
carte["couleur"] = [[int(255 * v) for v in palette(s / 100)[:3]] + [170] for s in carte.score]
carte["texte"] = (carte.nom_quartier.fillna("") + " · score " + carte.score.round(0).astype(int).astype(str)
                  + " · " + carte.mesure_revenu.round(0).astype(int).astype(str) + " € / mois")
couches = [
    pdk.Layer("ScatterplotLayer", data=carte, get_position="[longitude, latitude]", get_fill_color="couleur",
              get_radius=25, radius_min_pixels=2, pickable=True),
    pdk.Layer("ScatterplotLayer", data=a_contacter.assign(texte="À contacter · " + a_contacter.nom_quartier.fillna("")),
              get_position="[longitude, latitude]", get_fill_color=[200, 40, 50, 240], get_radius=60,
              radius_min_pixels=7, stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=1.5,
              pickable=True),
]
st.markdown("**Score des logements retenus** (jaune = meilleur ; rouge = les 10 à contacter)")
st.pydeck_chart(pdk.Deck(layers=couches, map_style=pdk.map_styles.CARTO_ROAD, tooltip={"text": "{texte}"},
                         initial_view_state=pdk.ViewState(latitude=48.8566, longitude=2.3422, zoom=11.3)),
                height=520)

# --- Logements à contacter ------------------------------------------------------------------------------------
st.markdown("**Les 10 logements à contacter en premier**")
tableau = a_contacter.assign(lien="https://www.airbnb.fr/rooms/" + a_contacter.id,
                             commission=a_contacter.mesure_revenu * COMMISSION)
st.dataframe(
    tableau[["lien", "nom_quartier", "score", "mesure_revenu", "commission", "mesure_transports",
             "mesure_partenaires", "mesure_densite"]],
    hide_index=True, use_container_width=True,
    column_config={
        "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
        "nom_quartier": "Quartier", "score": st.column_config.NumberColumn("Score", format="%.1f"),
        "mesure_revenu": st.column_config.NumberColumn("Revenu / mois", format="%.0f €"),
        "commission": st.column_config.NumberColumn(f"Commission ({pourcent(COMMISSION)})", format="%.0f €"),
        "mesure_transports": st.column_config.NumberColumn("Station ferrée", format="%.0f m"),
        "mesure_partenaires": st.column_config.NumberColumn("Partenaires possibles", format="%.1f"),
        "mesure_densite": st.column_config.NumberColumn("Logements actifs à 300 m", format="%.0f"),
    })
st.caption("Premier test statique : profils fixes de src/conciergerie/clients.py, mêmes résultats que le notebook "
           "06a. Revenus estimés par Inside Airbnb ; partenaires possibles, pas confirmés.")
