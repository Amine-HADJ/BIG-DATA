"""Construction de groupes de X logements proches au meilleur score, avec un revenu mensuel proche de S.

Méthode gloutonne (spécification : app/README.md) : chaque logement sert tour à tour de point d'ancrage.
1. On prend l'ancrage et ses X-1 voisins au meilleur score dans le rayon.
2. Si un revenu cible S est demandé, on échange un logement à la fois pour s'en rapprocher, en perdant le moins
   de score possible, jusqu'à entrer dans la tolérance.
3. On garde les groupes au meilleur score moyen, sans logement en commun. À score égal : le plus proche de S,
   ou le plus rentable sans cible.
La méthode est rapide mais ne garantit pas de trouver le meilleur groupe possible.
"""

import numpy as np
import shapely

from donnees import en_metres

ECHANGES_MAX = 30  # garde-fou par ancrage


def _ajuster_revenu(revenus, scores, nb, cible, marge):
    """Indices de nb logements, dont l'ancrage (indice 0), au revenu total proche de la cible.

    L'ancrage vient en premier, les autres logements sont triés par score décroissant.
    """
    choisis = np.zeros(len(revenus), dtype=bool)
    choisis[:nb] = True
    total = revenus[choisis].sum()
    for _ in range(ECHANGES_MAX):
        ecart = abs(total - cible)
        if ecart <= marge:
            break
        sortants = np.flatnonzero(choisis)[1:]  # l'ancrage reste toujours dans le groupe
        entrants = np.flatnonzero(~choisis)
        if not len(sortants) or not len(entrants):
            break
        ecarts = np.abs(total - revenus[sortants][:, None] + revenus[entrants][None, :] - cible)
        dans_marge = ecarts <= marge
        if dans_marge.any():
            # Plusieurs échanges conviennent : celui qui fait perdre le moins de score
            perte = scores[sortants][:, None] - scores[entrants][None, :]
            i, j = np.unravel_index(np.where(dans_marge, perte, np.inf).argmin(), ecarts.shape)
        else:
            i, j = np.unravel_index(ecarts.argmin(), ecarts.shape)
            if ecarts[i, j] >= ecart:
                break  # plus aucun échange n'améliore le total
        total += revenus[entrants[j]] - revenus[sortants[i]]
        choisis[sortants[i]], choisis[entrants[j]] = False, True
    return np.flatnonzero(choisis)


def former_groupes(logements, nb, rayon_m, cible=None, tolerance=0.10, nb_groupes=3):
    """Renvoie (groupes, total_le_plus_proche).

    logements : table avec les colonnes score et revenu_mois.
    groupes : liste de tables, une par groupe, ancrage en premier, avec la colonne distance_ancrage_m.
    total_le_plus_proche : revenu réalisable le plus proche de la cible, None si aucun groupe de nb
    logements ne tient dans le rayon.
    """
    df = logements[logements.revenu_mois > 0].reset_index(drop=True)
    if len(df) < nb:
        return [], None
    x, y = en_metres(df.longitude, df.latitude)
    points, revenus, scores = shapely.points(x, y), df.revenu_mois.to_numpy(), df.score.to_numpy()
    arbre = shapely.STRtree(points)

    candidats, proche = [], None
    for ancrage in range(len(df)):
        voisins = arbre.query(points[ancrage], predicate="dwithin", distance=rayon_m)
        if len(voisins) < nb:
            continue
        # L'ancrage d'abord, puis ses voisins du meilleur au moins bon score
        voisins = voisins[np.lexsort((-scores[voisins], voisins != ancrage))]
        if cible is None:
            choisis = np.arange(nb)
        else:
            choisis = _ajuster_revenu(revenus[voisins], scores[voisins], nb, cible, cible * tolerance)
        total = revenus[voisins[choisis]].sum()
        if cible is not None:
            if proche is None or abs(total - cible) < abs(proche - cible):
                proche = float(total)
            if abs(total - cible) > cible * tolerance:
                continue
        membres = voisins[choisis]
        rang = (-scores[membres].mean(), -total if cible is None else abs(total - cible))
        candidats.append((rang, membres, np.hypot(x[membres] - x[ancrage], y[membres] - y[ancrage])))

    groupes, utilises = [], set()
    for _, membres, distances in sorted(candidats, key=lambda c: c[0]):
        if utilises.isdisjoint(membres):
            groupes.append(df.iloc[membres].assign(distance_ancrage_m=distances).reset_index(drop=True))
            utilises.update(membres)
        if len(groupes) == nb_groupes:
            break
    return groupes, proche
