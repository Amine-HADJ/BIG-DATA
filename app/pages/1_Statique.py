"""Page « Statique » : où implanter une conciergerie à Paris, et quels logements démarcher en premier.

Objectif : pour un profil de client enregistré (touristique ou haut de gamme), afficher ses critères en lecture
seule, classer les logements par score, puis proposer les 3 meilleurs groupes de X logements proches, sans
logement en commun. Quand un groupe est choisi, la carte ne garde que ses logements, ses commerces et ses stations.

Lancement : python app/app.py (ou bouton Run de PyCharm), puis page « Statique » dans la barre latérale.

Où regarder pour comprendre :
- section « 2. CALCUL DES POIDS ET CLASSEMENT » de ce fichier, et src/conciergerie/clients.py (noter_pandas) ;
- section « 3. MÉTHODE DE REGROUPEMENT » de ce fichier (fonction former_groupes).
La version avec curseurs (ancienne page « Profils clients ») est gardée en local dans app/_dynamique/ (hors du dépôt).
"""

import matplotlib
import numpy as np
import pandas as pd
import pydeck as pdk
import shapely
import streamlit as st

from conciergerie import CLEAN_DIR, GOLD_DIR
from conciergerie.clients import (CLIENTS, COMMISSION, CRITERES, PARTENAIRES_MIN, SERVICES, TAUX_ACCEPTATION,
                                  logement_couvert, noter_pandas)
from donnees import en_metres

# Paramètres
PROFILS_DISPONIBLES = ["touristique", "haut_de_gamme", "sans_agence"]
SERVICE = "cles"                        # service confié aux commerces
NB_GROUPES = 3                          # groupes proposés
QUARTIER_MIN = 20                       # logements retenus pour qu'un quartier soit classé
CENTRES_MAX = 500                       # regroupement : centres essayés, parmi les meilleurs scores
NOMS_CRITERES = {"transports": "Transports", "revenu": "Revenu", "commerces": "Commerces du quotidien",
                 "partenaires": "Commerces partenaires", "densite": "Densité"}
MESURES = {"transports": "distance à la station de métro, RER, tram ou train la plus proche",
           "revenu": "revenu mensuel estimé, plafonné à 90 nuits par an",
           "commerces": "commerces alimentaires et pharmacies à moins de 300 m",
           "partenaires": "commerces pouvant garder les clés (pharmacies comprises) à 300 m, laveries à 500 m",
           "densite": "autres logements actifs à moins de 300 m"}
# Lieux visés par profil (en plus des filtres de clients.py ; propres à cette page)
NB_ARRONDISSEMENTS_TOURISTIQUES = 10  # touristique : les arrondissements avec le plus de séjours par km²
QUANTILE_PRIX_M2 = 0.75               # haut de gamme : quartiers dans le quart le plus cher (prix DVF au m²)
SERVICES_MIN = {"nb_alimentation_300m": 10, "nb_pharmacies_300m": 1}  # haut de gamme : services à 300 m
STATION_MAX_M = 400                   # haut de gamme : station de métro, RER, tram ou train à 400 m au plus
QUANTILE_PARTENAIRES = 0.75           # sans agence : quartiers dans le quart le plus riche en partenaires
COULEURS_GROUPES = [[200, 40, 50], [230, 110, 30], [40, 110, 200]]
COULEUR_COMMERCE, COULEUR_STATION = [227, 155, 59], [122, 62, 157]

st.set_page_config(page_title="Statique", layout="wide")


def euros(x):
    return f"{x:,.0f} €".replace(",", " ")


# --- Données (tables Gold et Clean) ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Chargement des logements…")
def charger_logements():
    logements = pd.read_parquet(GOLD_DIR / "annonces_indicateurs")
    noms = pd.read_parquet(GOLD_DIR / "zones", columns=["zone_id", "type_zone", "nom"])
    noms = noms[noms.type_zone == "quartier"].rename(columns={"zone_id": "quartier_code", "nom": "nom_quartier"})
    return logements.merge(noms[["quartier_code", "nom_quartier"]], on="quartier_code", how="left")


@st.cache_data
def lieux_vises():
    """Arrondissements touristiques et quartiers chics, calculés à partir des données."""
    logements, zones = charger_logements(), pd.read_parquet(GOLD_DIR / "zones")
    quartiers = zones[zones.type_zone == "quartier"]
    # Touristique : avis des 12 derniers mois (≈ séjours) par km², par arrondissement
    sejours = (logements[logements.actif].groupby("arrondissement").number_of_reviews_ltm.sum()
               / quartiers.groupby("arrondissement").surface_km2.sum())
    touristiques = sorted(sejours.nlargest(NB_ARRONDISSEMENTS_TOURISTIQUES).index.astype(int))
    # Haut de gamme : prix médian au m² des ventes (DVF) dans le quart le plus cher
    seuil = quartiers.prix_m2_median.quantile(QUANTILE_PRIX_M2)
    chics = quartiers[quartiers.prix_m2_median >= seuil]
    # Sans agence : nombre médian de partenaires possibles (clés à 300 m + linge à 500 m) des logements du quartier
    actifs = logements[logements.actif]
    partenaires = (actifs.nb_partenaires_cles_300m + actifs.nb_partenaires_linge_500m).groupby(actifs.quartier_code).median()
    seuil_partenaires = partenaires.quantile(QUANTILE_PARTENAIRES)
    riches = partenaires[partenaires >= seuil_partenaires].index
    noms_riches = sorted(quartiers[quartiers.zone_id.isin(riches)].nom)
    return (touristiques, chics.zone_id.tolist(), sorted(chics.nom), seuil,
            list(riches), noms_riches, seuil_partenaires)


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
                          help="Profils enregistrés dans src/conciergerie/clients.py.")
profil = CLIENTS[nom_profil]

# Filtres appliqués aux Airbnb, un par un, avec le nombre de logements restants
@st.cache_data(show_spinner="Application des filtres…")
def etapes_filtres(nom):
    logements, f = charger_logements(), CLIENTS[nom]["filtres"]
    touristiques, chics, noms_chics, seuil, riches, noms_riches, seuil_partenaires = lieux_vises()
    etapes = [("Logement actif", "au moins un avis sur 12 mois", logements.actif),
              ("Numéro d'enregistrement", "valide", logements.categorie_licence == "numéro valide"),
              ("Prix", "publié (pas estimé)", ~logements.prix_impute)]
    if "chambres_max" in f:
        etapes.append(("Chambres", f"{f['chambres_max']} au plus", logements.bedrooms <= f["chambres_max"]))
    if f.get("arrivee_autonome"):
        etapes.append(("Arrivée", "autonome", logements.arrivee_autonome == True))  # noqa: E712 (valeurs manquantes)
    if "nuits_min_max" in f:
        etapes.append(("Séjour minimum", f"{f['nuits_min_max']} nuits ou moins",
                       logements.minimum_nights <= f["nuits_min_max"]))
    if "note_min" in f:
        etapes.append(("Note des voyageurs", f"{f['note_min']} / 5 ou plus".replace(".", ","),
                       logements.review_scores_rating >= f["note_min"]))
    if f.get("cles_sans_agence"):
        couvert = logement_couvert(TAUX_ACCEPTATION, lambda c: logements[c], SERVICE)
        etapes.append(("Remise des clés", f"arrivée autonome, ou au moins {PARTENAIRES_MIN} commerces partenaires attendus"
                       f" à 300 m ({TAUX_ACCEPTATION:.0%} des commerces acceptent)".replace("%", " %"),
                       (logements.arrivee_autonome == True) | couvert))  # noqa: E712
    # Lieux visés : propres à cette page
    if nom == "touristique":
        etapes.append(("Arrondissement touristique",
                       ", ".join(f"{a}e" for a in touristiques) + " (le plus de séjours par km²)",
                       logements.arrondissement.isin(touristiques)))
    if nom == "haut_de_gamme":
        etapes.append(("Quartier chic", f"prix DVF ≥ {seuil:,.0f} €/m² : {len(noms_chics)} quartiers".replace(",", " "),
                       logements.quartier_code.isin(chics)))
        etapes.append(("Services autour", f"≥ {SERVICES_MIN['nb_alimentation_300m']} commerces alimentaires et "
                       f"≥ {SERVICES_MIN['nb_pharmacies_300m']} pharmacie à 300 m, station à {STATION_MAX_M} m au plus",
                       (logements.nb_alimentation_300m >= SERVICES_MIN["nb_alimentation_300m"])
                       & (logements.nb_pharmacies_300m >= SERVICES_MIN["nb_pharmacies_300m"])
                       & (logements.distance_station_ferree_m <= STATION_MAX_M)))
    if nom == "sans_agence":
        etapes.append(("Quartier riche en partenaires",
                       f"≥ {seuil_partenaires:.0f} partenaires possibles par logement (médiane) : {len(noms_riches)} quartiers",
                       logements.quartier_code.isin(riches)))
    garde, lignes = pd.Series(True, index=logements.index), []
    for critere, valeur, masque in etapes:
        garde &= masque.fillna(False).astype(bool)
        lignes.append((critere, valeur, int(garde.sum())))
    return pd.DataFrame(lignes, columns=["Filtre", "Valeur", "Logements restants"]), garde


criteres_profil, garde_profil = etapes_filtres(nom_profil)
poids_profil = pd.DataFrame({"Critère": [NOMS_CRITERES[c] for c in CRITERES],
                             "Ce qui est mesuré": [MESURES[c] for c in CRITERES],
                             "Poids": [profil["poids"][c] for c in CRITERES]})

colonne_filtres, colonne_poids = st.columns([2, 3])
with colonne_filtres:
    st.markdown(f"**{profil['nom']}** : {profil['besoin']}.")
    st.dataframe(criteres_profil, hide_index=True, use_container_width=True,
                 column_config={"Logements restants": st.column_config.NumberColumn(format="%d")})
    st.caption(f"Commerces partenaires : {SERVICES[SERVICE]['nom'].lower()}, "
               f"{TAUX_ACCEPTATION:.0%} acceptent.".replace("%", " %"))
    if nom_profil == "haut_de_gamme":
        st.caption("Quartiers chics : " + ", ".join(lieux_vises()[2]) + ".")
    if nom_profil == "sans_agence":
        st.caption("Quartiers riches en partenaires : " + ", ".join(lieux_vises()[5]) + ".")
with colonne_poids:
    st.dataframe(poids_profil[["Critère", "Poids", "Ce qui est mesuré"]], hide_index=True, use_container_width=True,
                 column_config={"Poids": st.column_config.NumberColumn("Poids (sur 100)", format="%d")})


# ==============================================================================================================
# 2. CALCUL DES POIDS ET CLASSEMENT
#    Le calcul est dans src/conciergerie/clients.py, fonction noter_pandas (même calcul que le notebook 06a) :
#    a. filtrer les logements du profil (clients.py, plus les lieux visés de la section 1) ;
#    b. noter chaque critère de 0 à 100 en comparant les logements retenus entre eux (rang) ;
#    c. score = somme des notes × poids / 100 ;
#    d. classer les quartiers par score moyen, les logements par score.
# ==============================================================================================================
@st.cache_data(show_spinner="Calcul des scores…")
def classer(nom):
    # Les filtres de lieu de cette page s'ajoutent à ceux de clients.py
    logements = charger_logements()[etapes_filtres(nom)[1]]
    return noter_pandas(logements, CLIENTS[nom], TAUX_ACCEPTATION, service=SERVICE)


notes = classer(nom_profil)
par_quartier = (notes.groupby(["nom_quartier", "arrondissement"])
                .agg(logements=("score", "size"), score=("score", "mean")).reset_index())
top5 = par_quartier[par_quartier.logements >= QUARTIER_MIN].nlargest(5, "score").round(0)
top5["quartier"] = top5.nom_quartier + " (" + top5.arrondissement.astype(str) + "e)"


# ==============================================================================================================
# 3. MÉTHODE DE REGROUPEMENT : les NB_GROUPES meilleurs groupes de X logements proches, sans logement commun
#    a. chaque logement parmi les CENTRES_MAX meilleurs scores sert tour à tour de centre ;
#    b. on liste les logements retenus à moins du rayon autour de ce centre (index spatial STRtree) ;
#    c. groupe candidat = le centre + les X − 1 voisins au meilleur score ;
#    d. on trie les candidats par score moyen et on garde les meilleurs sans logement en commun.
#    Méthode gloutonne : rapide, mais sans garantie d'avoir les meilleurs groupes possibles.
# ==============================================================================================================
@st.cache_data(show_spinner="Recherche des meilleurs groupes…")
def former_groupes(table, nb, rayon_m, nb_groupes=NB_GROUPES):
    """Liste d'au plus nb_groupes groupes de nb logements (un DataFrame chacun, le centre en premier)."""
    table = table.reset_index(drop=True)
    x, y = en_metres(table.longitude, table.latitude)
    points = shapely.points(x, y)
    arbre = shapely.STRtree(points)
    scores = table.score.to_numpy()

    # a à c. Un groupe candidat par centre
    candidats = []
    for centre in np.argsort(-scores)[:CENTRES_MAX]:
        voisins = arbre.query(points[centre], predicate="dwithin", distance=rayon_m)
        voisins = voisins[voisins != centre]
        if len(voisins) < nb - 1:
            continue
        membres = np.concatenate([[centre], voisins[np.argsort(-scores[voisins])][:nb - 1]])
        candidats.append((scores[membres].mean(), membres))

    # d. Les meilleurs candidats sans logement en commun
    groupes, pris = [], set()
    for _, membres in sorted(candidats, key=lambda c: -c[0]):
        if pris.isdisjoint(membres):
            groupe = table.iloc[membres].copy()
            groupe["distance_centre_m"] = np.hypot(x[membres] - x[membres[0]], y[membres] - y[membres[0]])
            groupes.append(groupe)
            pris.update(membres)
        if len(groupes) == nb_groupes:
            break
    return groupes


st.divider()
reglage_nb, reglage_rayon, reglage_vue = st.columns([1, 1, 2])
nb_logements = reglage_nb.number_input("Logements dans le groupe (X)", 2, 15, 5)
rayon = reglage_rayon.number_input("Rayon du groupe (m)", 300, 1500, 400, step=50,
                                   help="300 m minimum : les positions Airbnb sont approximatives.")
groupes = former_groupes(notes, nb_logements, rayon)
noms_groupes = [f"Groupe {i + 1}" for i in range(len(groupes))]
vue = reglage_vue.radio("Afficher", ["Tout Paris", *noms_groupes], horizontal=True)
if not groupes:
    st.warning(f"Aucun groupe de {nb_logements} logements ne tient dans un rayon de {rayon} m. "
               "Réduisez X ou agrandissez le rayon.")

# Revenu et commission de chaque groupe : ils dépendent de X, contrairement aux médianes de tout Paris
resume = pd.DataFrame({
    "groupe": noms_groupes,
    "quartier": [g.nom_quartier.mode().iat[0] if g.nom_quartier.notna().any() else "" for g in groupes],
    "score": [g.score.mean() for g in groupes],
    "revenu": [g.mesure_revenu.sum() for g in groupes],
    "commission": [g.mesure_revenu.sum() * COMMISSION for g in groupes],
    "etendue": [g.distance_centre_m.max() for g in groupes]})

# --- Indicateurs, carte et tableaux ---------------------------------------------------------------------------
palette = matplotlib.colormaps["viridis"]


def couche(df, couleur, rayon_m, pixels, nom):
    return pdk.Layer("ScatterplotLayer", id=nom, data=df, get_position="[longitude, latitude]",
                     get_fill_color=couleur, get_radius=rayon_m, radius_min_pixels=pixels, pickable=True,
                     stroked=True, get_line_color=[255, 255, 255], line_width_min_pixels=0.5)


if vue == "Tout Paris":
    # Médianes : un logement typique, indépendant de X. Totaux du groupe 1 : ils suivent X
    indicateurs = st.columns(4)
    indicateurs[0].metric("Logements retenus", f"{len(notes):,}".replace(",", " "),
                          help="Logements qui passent les filtres du profil.")
    indicateurs[1].metric("Revenu médian d'un logement", euros(notes.mesure_revenu.median()) + " / mois",
                          help=f"Commission médiane : {euros(notes.mesure_revenu.median() * COMMISSION)} / mois. "
                               "Ne dépend pas du nombre de logements du groupe.")
    if groupes:
        indicateurs[2].metric(f"Revenu total du groupe 1 ({nb_logements} logements)",
                              euros(resume.revenu.iat[0]) + " / mois")
        indicateurs[3].metric(f"Commission totale du groupe 1 ({COMMISSION:.0%})".replace("%", " %"),
                              euros(resume.commission.iat[0]) + " / mois")

    gauche, droite = st.columns([1, 1])
    with gauche:
        st.subheader("Les 5 meilleurs quartiers")
        st.dataframe(top5[["quartier", "score", "logements"]], hide_index=True, use_container_width=True,
                     column_config={"quartier": "Quartier", "logements": "Logements",
                                    "score": st.column_config.ProgressColumn("Score moyen", min_value=0,
                                                                             max_value=100, format="%d")})
        st.subheader(f"Les {len(groupes)} meilleurs groupes de {nb_logements} logements")
        st.dataframe(resume, hide_index=True, use_container_width=True,
                     column_config={"groupe": "Groupe", "quartier": "Quartier",
                                    "score": st.column_config.NumberColumn("Score moyen", format="%.0f"),
                                    "revenu": st.column_config.NumberColumn("Revenu / mois", format="%.0f €"),
                                    "commission": st.column_config.NumberColumn(
                                        f"Commission ({COMMISSION:.0%})".replace("%", " %"), format="%.0f €"),
                                    "etendue": st.column_config.NumberColumn("Logement le plus loin", format="%.0f m")})
        st.caption("Choisissez un groupe dans « Afficher » pour ne garder que lui sur la carte.")
    carte = notes[["latitude", "longitude", "score", "nom_quartier", "mesure_revenu"]].copy()
    carte["couleur"] = [[int(255 * v) for v in palette(s / 100)[:3]] + [150] for s in carte.score]
    carte["texte"] = (carte.nom_quartier.fillna("") + " · score " + carte.score.round(0).astype(int).astype(str)
                      + " · " + carte.mesure_revenu.map(euros) + " / mois")
    couches = [couche(carte, "couleur", 25, 2, "logements")]
    for i, g in enumerate(groupes):
        couches.append(couche(g.assign(texte=f"Groupe {i + 1} · " + g.nom_quartier.fillna("")),
                              [*COULEURS_GROUPES[i], 240], 60, 7, f"groupe{i + 1}"))
    with droite:
        st.subheader("Score des logements retenus")
        st.pydeck_chart(pdk.Deck(layers=couches, tooltip={"text": "{texte}"}, map_style=pdk.map_styles.CARTO_ROAD,
                                 initial_view_state=pdk.ViewState(latitude=48.8566, longitude=2.3422, zoom=11)),
                        height=430)

else:
    # Vue du groupe : tout le reste est retiré, il ne reste que ses logements, commerces et stations
    numero = noms_groupes.index(vue)
    groupe, COULEUR_GROUPE = groupes[numero], COULEURS_GROUPES[numero]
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

    st.subheader(f"Les logements du groupe {numero + 1}")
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
