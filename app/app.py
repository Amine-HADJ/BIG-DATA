"""Application : carte interactive et recommandation de zones pour une conciergerie.

Objectif : à partir des tables Gold, montrer les meilleures zones de Paris pour une conciergerie
selon les critères saisis (poids des piliers, taux de partenaires, commission, groupe de logements).
Lancement depuis la racine du projet : streamlit run app/app.py

Tant que data/gold/ est vide, l'application affiche les annonces brutes pour développer l'interface.
"""

import pandas as pd
import pydeck as pdk
import streamlit as st

from conciergerie import GOLD_DIR, PARQUET_DIR

st.set_page_config(page_title="Conciergeries Paris", layout="wide")
st.title("Où implanter une conciergerie à Paris ?")


# Chargement mis en cache : Gold si disponible, sinon les annonces brutes (phase de développement)
@st.cache_data
def charger_annonces():
    if (GOLD_DIR / "annonces_indicateurs").exists():
        return pd.read_parquet(GOLD_DIR / "annonces_indicateurs"), True
    brut = pd.read_parquet(PARQUET_DIR / "annonces",
                           columns=["id", "latitude", "longitude", "room_type", "price", "neighbourhood_cleansed"])
    brut = brut[brut.room_type == "Entire home/apt"].copy()
    brut["latitude"] = brut.latitude.astype(float)
    brut["longitude"] = brut.longitude.astype(float)
    brut["prix_nuit"] = pd.to_numeric(brut.price.str.replace(r"[$,]", "", regex=True), errors="coerce")
    return brut, False


annonces, gold_pret = charger_annonces()
if not gold_pret:
    st.info("Données Gold pas encore produites : affichage des annonces brutes.")

# Critères saisis par l'utilisateur (la recommandation les utilisera)
with st.sidebar:
    st.header("Critères")
    poids_marche = st.slider("Poids : marché et prospects", 0, 100, 40)
    poids_partenaires = st.slider("Poids : commerces partenaires", 0, 100, 20)
    poids_acces = st.slider("Poids : accès et services", 0, 100, 20)
    poids_densite = st.slider("Poids : densité", 0, 100, 20)
    taux_partenaires = st.select_slider("Commerces qui acceptent", options=[0.05, 0.10, 0.20], value=0.10,
                                        format_func=lambda t: f"{t:.0%}")
    commission = st.radio("Commission", [0.20, 0.25], format_func=lambda t: f"{t:.0%}", horizontal=True)
    nb_logements = st.number_input("Logements par groupe (X)", 2, 20, 5)
    rayon = st.number_input("Rayon du groupe (m, 300 minimum)", 300, 1500, 400, step=50)

# Carte des logements (TODO : zones colorées par score, partenaires, stations, secteur PLU)
couche = pdk.Layer("ScatterplotLayer", data=annonces.dropna(subset=["latitude", "longitude"]),
                   get_position="[longitude, latitude]", get_radius=20, get_fill_color=[46, 111, 158, 120],
                   pickable=True)
vue = pdk.ViewState(latitude=48.8589, longitude=2.3469, zoom=11.3)
st.pydeck_chart(pdk.Deck(layers=[couche], initial_view_state=vue, tooltip={"text": "{neighbourhood_cleansed}"}))

# TODO : classement des 5 meilleures zones (score pondéré) et groupes de X logements dans le rayon
st.subheader("Zones recommandées")
st.write("À brancher sur `data/gold/zones` (notebook 04b).")
