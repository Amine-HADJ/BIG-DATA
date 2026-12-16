"""Application : carte interactive et recherche de logements pour une conciergerie.

Objectif : le client choisit un profil, note de 0 à 5 l'importance de chaque critère et ajuste les filtres.
L'application en déduit les poids, classe les logements et les quartiers par score, puis propose des groupes
de X logements proches, avec un revenu mensuel minimum S si le client le demande.
Lancement : python app/app.py (ou bouton Run de PyCharm), ou streamlit run app/app.py.
La page « Statique » (app/pages) s'ouvre depuis la barre latérale.

Réglages de départ des profils (DEPART), calcul des poids et du score : src/conciergerie/clients.py.
"""

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
from shapely.geometry import shape

from conciergerie.clients import (CLIENTS, COMMISSION, CRITERES, DEPART, NOTE_MAX, TAUX_ACCEPTATION, noter_retenus,
                                  poids_depuis_notes)
from donnees import (CODE_PHARMACIE, CODES_CLES, charger_commerces, charger_logements, charger_plu,
                     charger_quartiers, charger_stations, compter_autour, en_metres)
from groupes import former_groupes

# Lancé avec « python app/app.py » : on relance le fichier avec Streamlit
if __name__ == "__main__" and not st.runtime.exists():
    import sys
    from streamlit.web import cli
    sys.argv = ["streamlit", "run", __file__, *sys.argv[1:]]
    sys.exit(cli.main())

# Réglages fixes (app/README.md), appliqués sans être modifiables dans l'interface
TOLERANCE = 0.10  # écart accepté sous le revenu minimum S du groupe
RAYON_COMMERCES, RAYON_PARTENAIRES, RAYON_STATIONS = 300, 300, 400  # mètres

# Paramètres d'affichage
COULEURS = {"logements": [46, 111, 158], "commerces": [227, 155, 59], "stations": [122, 62, 157]}
COULEURS_GROUPES = [[200, 40, 50], [25, 135, 85], [215, 60, 150]]
TOUT_PARIS, TOUS_QUARTIERS = "Tout Paris", "Tous les quartiers"
TYPES = ["Studio", "1 chambre", "2 chambres", "3 chambres", "4 chambres et plus"]
NUITS_MAX = 365  # séjour minimum : à cette valeur, aucun plafond n'est appliqué
LOGEMENTS_FIABLES = 100  # en dessous, l'erreur sur le prix médian dépasse environ 10 %
QUARTIER_MIN = 20  # logements retenus pour qu'un quartier soit classé
NOMS_CRITERES = {"transports": "Transports", "revenu": "Revenu", "commerces": "Commerces du quotidien",
                 "partenaires": "Commerces partenaires", "densite": "Densité"}
AIDES_CRITERES = {
    "transports": "Distance à la station de métro, RER, tram ou train la plus proche.",
    "revenu": "Revenu mensuel estimé, toujours plafonné à 90 nuits par an dans le score.",
    "commerces": "Commerces alimentaires et pharmacies à moins de 300 m.",
    "partenaires": "Commerces pouvant garder les clés à moins de 300 m, laveries à moins de 500 m.",
    "densite": "Autres logements actifs à moins de 300 m : tournées de ménage plus courtes."}

st.set_page_config(page_title="Conciergeries Paris", layout="wide")
st.title("Où implanter une conciergerie à Paris ?")

quartiers = charger_quartiers()
logements = charger_logements()
commerces = charger_commerces()
stations = charger_stations()
# Mêmes commerces que le critère « Commerces du quotidien » : alimentation et pharmacies
commerces_quotidien = commerces[(commerces.famille == "Alimentaire") | (commerces.codact == CODE_PHARMACIE)]
LIEUX = {"commerces": commerces_quotidien, "stations": stations,
         "partenaires": commerces[commerces.codact.isin(CODES_CLES)]}


@st.cache_data(show_spinner="Comptage des lieux à proximité…", max_entries=20)
def nb_autour(lieux, rayon_m):
    """Nombre de lieux autour de chaque logement de Paris, gardé en mémoire pour chaque rayon déjà demandé."""
    return compter_autour(logements, LIEUX[lieux], rayon_m)


def appliquer_profil():
    """Remet les notes et les filtres du profil choisi à leurs valeurs de départ."""
    depart = DEPART[st.session_state.get("profil", next(iter(DEPART)))]
    filtres = depart["filtres"]
    for critere, importance in depart["notes"].items():
        st.session_state[f"importance_{critere}"] = importance
    st.session_state.types = TYPES[:filtres["chambres_max"] + 1] if "chambres_max" in filtres else []
    st.session_state.nuits_min_max = filtres.get("nuits_min_max", NUITS_MAX)
    st.session_state.note_min = float(filtres.get("note_min", 0))
    st.session_state.revenu_mois_min = filtres.get("revenu_mois_min", 0)
    st.session_state.partenaires_min = float(filtres.get("partenaires_min", 0))
    st.session_state.revenu_groupe_min = depart["revenu_groupe_min"]
    st.session_state.climatisation = False


if "importance_transports" not in st.session_state:  # premier affichage, ou retour depuis une autre page
    appliquer_profil()


def nombre(valeur, unite=""):
    """Nombre au format français, ou mention explicite si la valeur manque."""
    return "non renseigné" if pd.isna(valeur) else f"{valeur:,.0f}".replace(",", " ") + unite


def nom_arrondissement(a):
    return a if a == TOUT_PARIS else ("1er" if a == 1 else f"{a}e") + " arrondissement"


# --- Critères -------------------------------------------------------------------------------------------------
with st.sidebar:
    st.header("Profil du client")
    profil = st.selectbox("Type de conciergerie", list(DEPART), key="profil", on_change=appliquer_profil,
                          format_func=lambda k: CLIENTS[k]["nom"],
                          help="Remplit les notes et les filtres ; tout reste modifiable ensuite.")
    st.caption(f"Besoin : {CLIENTS[profil]['besoin']}.")

    st.header("Importance des critères")
    st.caption(f"De 0 (pas important) à {NOTE_MAX} (essentiel). Seuls les écarts comptent : "
               "la même note partout donne des poids égaux.")
    importances = {c: st.session_state[f"importance_{c}"] for c in CRITERES}
    poids = poids_depuis_notes(importances) if any(importances.values()) else None
    for critere in CRITERES:
        colonne_note, colonne_poids = st.columns([3, 1], vertical_alignment="center")
        colonne_note.slider(NOMS_CRITERES[critere], 0, NOTE_MAX, key=f"importance_{critere}",
                            help=AIDES_CRITERES[critere])
        colonne_poids.markdown(f"**{poids[critere]:.0f} %**" if poids else "–")
    st.button("Revenir aux réglages du profil", on_click=appliquer_profil)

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
    exiger_revenu = st.checkbox("Exiger un revenu minimum pour le groupe", value=False,
                                help="Décoché : les groupes sont choisis seulement sur leur score.")
    revenu_groupe_min = st.number_input("Revenu mensuel minimum du groupe (S, en €)", 500, 200_000, step=500,
                                        key="revenu_groupe_min", disabled=not exiger_revenu,
                                        help="Somme des revenus des logements du groupe, avant commission.")
    if exiger_revenu:
        st.caption(f"Groupes acceptés à partir de {nombre(revenu_groupe_min * (1 - TOLERANCE), ' €')} "
                   f"(S − {TOLERANCE * 100:.0f} %), sans limite au-dessus.")
    st.caption(f"Revenus plafonnés à 90 nuits par an, commission de {COMMISSION * 100:.0f} %.")

    st.header("Logement")
    types = st.multiselect("Type", TYPES, key="types", placeholder="Tous")
    nuits_min_max = st.number_input("Séjour minimum exigé (nuits, au plus)", 1, NUITS_MAX, key="nuits_min_max",
                                    help=f"À {NUITS_MAX}, aucun plafond n'est appliqué.")
    note_min = st.slider("Note des voyageurs (minimum)", 0.0, 5.0, step=0.1, key="note_min",
                         help="À 0, garde aussi les logements sans note.")
    revenu_mois_min = st.number_input("Revenu mensuel d'un logement (minimum, en €)", 0, 50_000, step=100,
                                      key="revenu_mois_min")
    lits_min = st.number_input("Lits (minimum)", 1, 10, 1)
    climatisation = profil == "haut_de_gamme" and st.checkbox(
        "Climatisation", key="climatisation", help="Environ la moitié des logements haut de gamme en ont une.")

    taux_partenaires, partenaires_min = TAUX_ACCEPTATION, 0.0
    if profil == "sans_agence":
        st.header("Commerces partenaires")
        taux_partenaires = st.slider("Commerces qui acceptent de devenir partenaires (%)", 1, 50,
                                     round(TAUX_ACCEPTATION * 100),
                                     help="Hypothèse : part des boulangeries, supérettes, tabacs, cordonniers… "
                                          "qui accepteraient de garder des clés.") / 100
        partenaires_min = st.number_input("Partenaires attendus (minimum)", 0.0, 20.0, step=0.5, key="partenaires_min",
                                          help=f"Commerces éligibles à {RAYON_PARTENAIRES} m × taux d'acceptation.")

    st.header("Affichage")
    voir_commerces = st.checkbox("Commerces", value=True)
    voir_stations = st.checkbox("Stations", value=True)
    voir_plu = st.checkbox("Secteur PLU encadré", value=False,
                           help="Secteur où les nouveaux hébergements touristiques sont encadrés.")

# --- Filtrage (tout Paris : la zone ne sert qu'à l'affichage et aux groupes) ------------------------------------
# Filtres communs à tous les profils : logement actif, numéro d'enregistrement valide, prix publié
masque = logements.actif & (logements.categorie_licence == "numéro valide") & ~logements.prix_impute
if types:
    chambres_voulues = [0 if t == "Studio" else int(t[0]) for t in types]
    masque &= logements.chambres.clip(upper=4).isin(chambres_voulues)
if lits_min > 1:
    masque &= logements.lits >= lits_min
if nuits_min_max < NUITS_MAX:
    masque &= logements.nuits_min <= nuits_min_max
if note_min > 0:
    masque &= logements.note >= note_min
if climatisation:
    masque &= logements["Climatisation"]

candidats = logements.assign(
    revenu_mois=logements.revenu_an_90_nuits / 12,
    nb_commerces=nb_autour("commerces", RAYON_COMMERCES),
    nb_stations=nb_autour("stations", RAYON_STATIONS),
    # Partenaires attendus = commerces éligibles (clés) dans le rayon × taux d'acceptation choisi
    partenaires_attendus=nb_autour("partenaires", RAYON_PARTENAIRES) * taux_partenaires)
masque &= candidats.partenaires_attendus >= partenaires_min
if revenu_mois_min > 0:
    masque &= candidats.revenu_mois >= revenu_mois_min

# --- Zone choisie ---------------------------------------------------------------------------------------------
zone, dans_zone, nom_zone = quartiers, pd.Series(True, index=logements.index), nom_arrondissement(arrondissement)
if arrondissement != TOUT_PARIS:
    zone, dans_zone = zone[zone.arrondissement == arrondissement], logements.arrondissement == arrondissement
if quartier != TOUS_QUARTIERS:
    zone, dans_zone = zone[zone.quartier == quartier], dans_zone & (logements.quartier == quartier)
    nom_zone = f"{quartier} ({nom_zone})"

# Toujours affiché, même sans résultat ou sans note
nb_retenus, nb_annonces = int((masque & dans_zone).sum()), int(dans_zone.sum())
st.markdown(f"#### {nom_zone} : {nombre(nb_retenus)} logement{'s' if nb_retenus > 1 else ''} "
            f"retenu{'s' if nb_retenus > 1 else ''} sur {nombre(nb_annonces)} annonces")

if poids is None:
    st.warning("Toutes les notes sont à 0 : donnez au moins 1 à un critère pour calculer un classement.")
    st.stop()

# --- Score ----------------------------------------------------------------------------------------------------
# Chaque logement est comparé à tous les logements retenus dans Paris : le score ne dépend pas de la zone affichée
retenus = noter_retenus(candidats[masque], poids)
par_quartier = (retenus.groupby(["quartier", "arrondissement"])
                .agg(nb=("score", "size"), score=("score", "mean")).reset_index())
top_quartiers = par_quartier[par_quartier.nb >= QUARTIER_MIN].nlargest(5, "score")

selection = retenus[dans_zone[retenus.index]].copy()
selection["rang"] = selection.score.rank(ascending=False, method="min").astype(int)  # 1 = meilleur de la zone


# --- Groupes --------------------------------------------------------------------------------------------------
@st.cache_data(show_spinner="Recherche des groupes…", max_entries=50)
def chercher_groupes(table, nb, rayon_m, revenu_min, tolerance):
    return former_groupes(table, nb, rayon_m, revenu_min, tolerance)


groupes, total_max = chercher_groupes(selection, nb_logements, rayon_groupe,
                                      revenu_groupe_min if exiger_revenu else None, TOLERANCE)

# --- Indicateurs ----------------------------------------------------------------------------------------------
colonnes = st.columns(3)
colonnes[2].metric(f"Partenaires attendus à {RAYON_PARTENAIRES} m (médiane)",
                   "–" if selection.empty else f"{selection.partenaires_attendus.median():.1f}".replace(".", ","),
                   help=f"Avec {taux_partenaires:.0%} d'acceptation.".replace("%", " %"))
colonnes[0].metric("Prix médian par nuit", nombre(selection.prix_nuit.median(), " €"))
colonnes[1].metric("Revenu mensuel médian estimé", nombre(selection.revenu_mois.median(), " €"))
if 0 < len(selection) < LOGEMENTS_FIABLES:
    st.warning(f"Moins de {LOGEMENTS_FIABLES} logements correspondent à ces critères : le prix et le revenu médians "
               "sont peu fiables. Élargissez la zone ou assouplissez un filtre.")
if selection.empty:
    st.warning("Aucun logement ne respecte tous ces critères. Élargissez la zone ou assouplissez un filtre.")
elif not groupes and total_max is not None:
    st.warning(f"Aucun groupe de {nb_logements} logements n'atteint {nombre(revenu_groupe_min, ' €')} par mois à "
               f"{TOLERANCE * 100:.0f} % près. Le total le plus haut trouvé est {nombre(total_max, ' €')}.")
elif not groupes:
    st.warning(f"Aucun groupe de {nb_logements} logements ne tient dans un rayon de {rayon_groupe} m avec ces "
               "critères. Réduisez X, agrandissez le rayon ou assouplissez les filtres.")

# --- Meilleurs quartiers --------------------------------------------------------------------------------------
with st.expander("Où s'implanter : les 5 meilleurs quartiers de Paris", expanded=True):
    if top_quartiers.empty:
        st.info(f"Aucun quartier n'a au moins {QUARTIER_MIN} logements retenus avec ces filtres.")
    else:
        st.dataframe(
            top_quartiers.assign(arrondissement=top_quartiers.arrondissement.map(nom_arrondissement)),
            hide_index=True, column_order=["quartier", "arrondissement", "score", "nb"],
            column_config={"quartier": "Quartier", "arrondissement": "Arrondissement", "nb": "Logements retenus",
                           "score": st.column_config.ProgressColumn("Score moyen", min_value=0, max_value=100,
                                                                    format="%.0f")})
        st.caption("Score moyen des logements retenus, sur tout Paris, quelle que soit la zone choisie. "
                   f"Quartiers d'au moins {QUARTIER_MIN} logements retenus.")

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
    c = dans_emprise(commerces_quotidien, RAYON_COMMERCES)
    c = c.assign(titre=c.nom, details="Commerce : " + c.activite)
    couches.append(couche_points(c, "commerces", 8, 2))


def details_logement(l):
    type_bien = "Studio" if l.chambres == 0 else f"Chambres : {nombre(l.chambres)}"
    return "\n".join([
        f"Score : {l.score:.0f} / 100 · rang {nombre(l.rang)} sur {nombre(len(selection))} dans la zone",
        f"{type_bien} · Lits : {nombre(l.lits)} · Voyageurs : {nombre(l.voyageurs)}",
        f"Prix : {nombre(l.prix_nuit, ' € / nuit')}",
        f"Revenu estimé : {nombre(l.revenu_mois, ' € / mois')}" + " (plafond 90 nuits)",
        f"Occupation estimée : {nombre(l.nuits_an, ' nuits / an')}",
        f"Parking sur place : {l.parking}",
        "Note : " + ("non renseignée" if pd.isna(l.note) else f"{l.note:.2f} / 5".replace(".", ",")),
        f"Commerces à {RAYON_COMMERCES} m : {l.nb_commerces} · Stations à {RAYON_STATIONS} m : {l.nb_stations}",
        f"Partenaires attendus à {RAYON_PARTENAIRES} m : {l.partenaires_attendus:.1f}".replace(".", ","),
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
    s = dans_emprise(stations, RAYON_STATIONS)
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
        df[["lien", "quartier", "score", "rang", "chambres", "lits", "voyageurs", "prix_nuit", "revenu_mois", *colonnes_en_plus,
            "nuits_an", "parking", "note", "nb_commerces", "nb_stations", "partenaires_attendus"]],
        hide_index=True,
        column_config={
            "lien": st.column_config.LinkColumn("Annonce", display_text="Ouvrir"),
            "quartier": "Quartier", "score": st.column_config.NumberColumn("Score", format="%.0f"),
            "rang": st.column_config.NumberColumn("Rang dans la zone",
                                                  help=f"Sur {nombre(len(selection))} logements retenus."),
            "chambres": "Chambres", "lits": "Lits", "voyageurs": "Voyageurs",
            "prix_nuit": st.column_config.NumberColumn("Prix / nuit", format="%.0f €"),
            "revenu_mois": st.column_config.NumberColumn("Revenu estimé / mois", format="%.0f €"),
            "commission_mois": st.column_config.NumberColumn("Commission / mois", format="%.0f €"),
            "distance_ancrage_m": st.column_config.NumberColumn("Distance au centre", format="%.0f m"),
            "nuits_an": "Nuits estimées / an", "parking": "Parking", "note": "Note",
            "nb_commerces": f"Commerces à {RAYON_COMMERCES} m", "nb_stations": f"Stations à {RAYON_STATIONS} m",
            "partenaires_attendus": st.column_config.NumberColumn(f"Partenaires attendus à {RAYON_PARTENAIRES} m",
                                                                  format="%.1f"),
        })


if groupes:
    with st.expander(f"Groupes proposés ({len(groupes)})", expanded=True):
        st.caption("Classés par score moyen. Aucun logement en commun. "
                   "Le centre est le premier logement de chaque groupe.")
        for onglet, groupe in zip(st.tabs(noms_groupes), groupes):
            with onglet:
                total = groupe.revenu_mois.sum()
                ecart = f"{total / revenu_groupe_min - 1:+.0%} par rapport au minimum".replace("%", " %")
                fiche = st.columns(5)
                fiche[0].metric("Revenu mensuel estimé", nombre(total, " €"),
                                ecart if exiger_revenu else None, delta_color="off")
                fiche[1].metric("Commission mensuelle", nombre(total * COMMISSION, " €"))
                fiche[2].metric("Logement le plus éloigné", nombre(groupe.distance_ancrage_m.max(), " m"),
                                help="Distance au centre, à partir de positions approximatives.")
                fiche[3].metric("Commerces / stations (médiane)",
                                f"{groupe.nb_commerces.median():.0f} / {groupe.nb_stations.median():.0f}")
                fiche[4].metric("Score moyen", f"{groupe.score.mean():.0f} / 100")
                tableau_logements(groupe.assign(commission_mois=groupe.revenu_mois * COMMISSION),
                                  ["commission_mois", "distance_ancrage_m"])

with st.expander(f"Tous les logements retenus ({nombre(len(selection))})"):
    st.caption("Les 200 premiers, par score décroissant.")
    tableau_logements(selection.sort_values("score", ascending=False).head(200))

st.caption("Revenus et occupation : estimations d'Inside Airbnb, pas des revenus réels. Prix affichés en $ dans la "
           "source et supposés en euros. Distances à vol d'oiseau ; positions Airbnb approximatives. "
           "Sources : Inside Airbnb (CC BY 4.0), Apur BDCOM 2023, Île-de-France Mobilités et Ville de Paris (ODbL). "
           "Fond de carte © OpenStreetMap, © CARTO.")
