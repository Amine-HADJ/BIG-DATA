"""Page : où s'implanter selon le profil de la conciergerie.

Objectif : pour un des 3 profils de clients.py, afficher le top 5 des quartiers, la carte des scores et les
10 logements à contacter, avec le moins de réglages possible. Même calcul que le notebook 06a
(clients.noter_pandas). Lancement : python app/app.py, puis page « Profils clients » dans la barre latérale.
"""

import matplotlib
import pandas as pd
import pydeck as pdk
import streamlit as st

from conciergerie import GOLD_DIR
from conciergerie.clients import (CLIENTS, COMMISSION, CRITERES, PART_RESTAURANTS, SERVICES, TAUX_ACCEPTATION,
                                  noter_pandas, poids_effectifs)

QUARTIER_MIN = 20  # logements retenus pour qu'un quartier soit classé
NOMS_CRITERES = {"transports": "Transports", "revenu": "Revenu", "commerces": "Commerces du quotidien",
                 "partenaires": "Commerces partenaires", "densite": "Densité"}
AIDE_SERVICES = {"cles": "Les commerces proches gardent les clés pour les voyageurs.",
                 "bagages": "Les commerces proches gardent aussi les valises : les restaurants comptent moins.",
                 "aucun": "Rien n'est confié aux commerces : ce critère est retiré du score."}

st.set_page_config(page_title="Profils clients", layout="wide")


@st.cache_data(show_spinner="Chargement des logements…")
def charger_gold():
    logements = pd.read_parquet(GOLD_DIR / "annonces_indicateurs")
    noms = pd.read_parquet(GOLD_DIR / "zones", columns=["zone_id", "type_zone", "nom"])
    noms = noms[noms.type_zone == "quartier"].rename(columns={"zone_id": "quartier_code", "nom": "nom_quartier"})
    return logements.merge(noms[["quartier_code", "nom_quartier"]], on="quartier_code", how="left")


@st.cache_data(show_spinner="Calcul des scores…")
def noter(nom_profil, taux, service, part_restaurants):
    return noter_pandas(charger_gold(), CLIENTS[nom_profil], taux, service=service, part_restaurants=part_restaurants)


def euros(x):
    return f"{x:,.0f} €".replace(",", " ")


def decrire_filtres(filtres, service):
    textes = {"chambres_max": lambda v: f"{v} chambre au plus", "arrivee_autonome": lambda v: "arrivée autonome",
              "nuits_min_max": lambda v: f"séjours de {v} nuits minimum ou moins",
              "note_min": lambda v: f"note des voyageurs de {v} ou plus".replace(".", ","),
              "cles_sans_agence": lambda v: ("arrivée autonome" if service == "aucun"
                                                    else "arrivée autonome ou au moins 2 commerces partenaires attendus")}
    return ", ".join(textes[k](v) for k, v in filtres.items())


# --- Deux choix, le reste est réglé par défaut -----------------------------------------------------------------
with st.sidebar:
    st.header("1. Votre conciergerie")
    nom_profil = st.radio("Profil", list(CLIENTS), format_func=lambda k: CLIENTS[k]["nom"],
                          label_visibility="collapsed")
    profil = CLIENTS[nom_profil]
    st.caption(profil["besoin"].capitalize() + ".")

    st.header("2. Rôle des commerces")
    service = st.radio("Service confié aux commerces", list(SERVICES), format_func=lambda k: SERVICES[k]["nom"],
                       label_visibility="collapsed")
    st.caption(AIDE_SERVICES[service])

    with st.expander("Réglages avancés"):
        taux = st.slider("Commerces qui acceptent (%)", 1, 50, int(TAUX_ACCEPTATION * 100),
                         disabled=service == "aucun",
                         help="Hypothèse. Un logement est couvert s'il a au moins 2 partenaires attendus "
                              "(commerces à 300 m × ce taux).") / 100
        part_restaurants = PART_RESTAURANTS
        if service == "bagages":
            part_restaurants = st.slider("Restaurants comptés (%)", 0, 100, int(PART_RESTAURANTS * 100),
                                         step=5) / 100

notes = noter(nom_profil, taux, service, part_restaurants)
poids = poids_effectifs(profil["poids"], service)
criteres = [c for c in CRITERES if poids[c] > 0]

st.title(f"{profil['nom']} : où s'implanter ?")
st.caption(f"Logements actifs, avec un numéro d'enregistrement valide et un prix publié ; "
           f"{decrire_filtres(profil['filtres'], service)}.")

indicateurs = st.columns(3)
indicateurs[0].metric("Logements retenus", f"{len(notes):,}".replace(",", " "))
indicateurs[1].metric("Revenu mensuel médian", euros(notes.mesure_revenu.median()),
                      help="Estimation Inside Airbnb, plafonnée à 90 nuits par an.")
indicateurs[2].metric(f"Commission médiane ({COMMISSION:.0%})".replace("%", " %"),
                      euros(notes.mesure_revenu.median() * COMMISSION))

# --- Top 5 des quartiers --------------------------------------------------------------------------------------
par_quartier = (notes.groupby(["nom_quartier", "arrondissement"])
                .agg(logements=("score", "size"), score=("score", "mean"),
                     **{c: (f"note_{c}", "mean") for c in criteres})
                .reset_index())
top5 = par_quartier[par_quartier.logements >= QUARTIER_MIN].nlargest(5, "score").round(0)
top5["quartier"] = top5.nom_quartier + " (" + top5.arrondissement.astype(str) + "e)"

gauche, droite = st.columns([1, 1])
with gauche:
    st.subheader("Les 5 meilleurs quartiers")
    st.dataframe(top5[["quartier", "score", "logements"]], hide_index=True, use_container_width=True,
                 column_config={"quartier": "Quartier",
                                "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100,
                                                                         format="%d"),
                                "logements": "Logements"})
    with st.expander("Pourquoi ce classement ?"):
        st.caption("Note moyenne des logements du quartier sur chaque critère (0 à 100), et poids du profil.")
        st.dataframe(top5.set_index("quartier")[criteres].rename(
                         columns={c: f"{NOMS_CRITERES[c]} ({poids[c]:.0f})" for c in criteres}),
                     use_container_width=True)

# --- Carte ----------------------------------------------------------------------------------------------------
a_contacter = notes.sort_values(["score", "mesure_revenu"], ascending=False).head(10)
palette = matplotlib.colormaps["viridis"]
carte = notes[["latitude", "longitude", "score", "nom_quartier", "mesure_revenu"]].copy()
carte["couleur"] = [[int(255 * v) for v in palette(s / 100)[:3]] + [160] for s in carte.score]
carte["texte"] = (carte.nom_quartier.fillna("") + " · score " + carte.score.round(0).astype(int).astype(str)
                  + " · " + carte.mesure_revenu.map(euros) + " / mois")
with droite:
    st.subheader("Carte des logements")
    st.caption("Jaune : meilleur score. Rouge : les 10 logements à contacter.")
    st.pydeck_chart(pdk.Deck(
        layers=[pdk.Layer("ScatterplotLayer", data=carte, get_position="[longitude, latitude]",
                          get_fill_color="couleur", get_radius=25, radius_min_pixels=2, pickable=True),
                pdk.Layer("ScatterplotLayer", data=a_contacter.assign(texte="À contacter · " + a_contacter.nom_quartier),
                          get_position="[longitude, latitude]", get_fill_color=[200, 40, 50, 240], get_radius=60,
                          radius_min_pixels=7, stroked=True, get_line_color=[255, 255, 255],
                          line_width_min_pixels=1.5, pickable=True)],
        map_style=pdk.map_styles.CARTO_ROAD, tooltip={"text": "{texte}"},
        initial_view_state=pdk.ViewState(latitude=48.8566, longitude=2.3422, zoom=11)), height=430)

# --- Logements à contacter ------------------------------------------------------------------------------------
st.subheader("Les 10 logements à contacter en premier")
tableau = a_contacter.assign(lien="https://www.airbnb.fr/rooms/" + a_contacter.id,
                             commission=a_contacter.mesure_revenu * COMMISSION)
st.dataframe(tableau[["lien", "nom_quartier", "score", "mesure_revenu", "commission", "mesure_transports"]],
             hide_index=True, use_container_width=True,
             column_config={
                 "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
                 "nom_quartier": "Quartier", "score": st.column_config.NumberColumn("Score", format="%.0f"),
                 "mesure_revenu": st.column_config.NumberColumn("Revenu / mois", format="%.0f €"),
                 "commission": st.column_config.NumberColumn("Commission / mois", format="%.0f €"),
                 "mesure_transports": st.column_config.NumberColumn("Station la plus proche", format="%.0f m"),
             })

# --- Méthode --------------------------------------------------------------------------------------------------
with st.expander("Comment le score est calculé"):
    st.markdown(f"""
1. **Filtrer** les logements qui conviennent au profil (voir sous le titre).
2. **Noter** chaque logement de 0 à 100 sur chaque critère, en le comparant aux autres logements retenus :
   0 pour le moins bon, 100 pour le meilleur.
3. **Pondérer** : score = somme des notes × poids du profil ÷ 100.
4. **Classer les quartiers** par score moyen (au moins {QUARTIER_MIN} logements retenus).

| Critère | Ce qui est mesuré | Poids |
| --- | --- | ---: |
| Transports | distance à la station de métro, RER, tram ou train la plus proche | {poids['transports']:.0f} |
| Revenu | revenu mensuel estimé, plafonné à 90 nuits par an | {poids['revenu']:.0f} |
| Commerces du quotidien | commerces alimentaires et pharmacies à moins de 300 m | {poids['commerces']:.0f} |
| Commerces partenaires | commerces pouvant garder clés ou valises à 300 m, pharmacies comprises, et laveries à 500 m | {poids['partenaires']:.0f} |
| Densité | autres logements actifs à moins de 300 m | {poids['densite']:.0f} |

Avec le service « Aucun », le critère partenaires est retiré et son poids réparti sur les autres.
Revenus estimés par Inside Airbnb ; partenaires possibles, pas confirmés.
""")
