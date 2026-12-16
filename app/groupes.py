"""Construction de groupes de X logements proches au meilleur score, avec un revenu mensuel minimum S si demandé.

Méthode gloutonne (spécification : app/README.md) : chaque logement sert tour à tour de point d'ancrage.
1. On prend l'ancrage et ses X-1 voisins au meilleur score dans le rayon.
2. Si un minimum S est demandé et que le total est trop bas, on échange un logement à la fois, en perdant le moins
   de score possible, jusqu'à atteindre S moins la tolérance. Un total supérieur à S est toujours accepté.
3. On garde les groupes au meilleur score moyen, sans logement en commun. À score égal : le plus rentable.
La méthode est rapide mais ne garantit pas de trouver le meilleur groupe possible.
"""

import numpy as np
import shapely

from donnees import en_metres

ECHANGES_MAX = 30  # garde-fou par ancrage


def _relever_revenu(revenus, scores, nb, seuil):
    """Indices de nb logements, dont l'ancrage (indice 0), au revenu total d'au moins seuil si c'est possible.

    L'ancrage vient en premier, les autres logements sont triés par score décroissant.
    """
    choisis = np.zeros(len(revenus), dtype=bool)
    choisis[:nb] = True
    for _ in range(ECHANGES_MAX):
        total = revenus[choisis].sum()
        if total >= seuil:
            break
        sortants = np.flatnonzero(choisis)[1:]  # l'ancrage reste toujours dans le groupe
        entrants = np.flatnonzero(~choisis)
        if not len(sortants) or not len(entrants):
            break
        gains = revenus[entrants][None, :] - revenus[sortants][:, None]
        suffisants = total + gains >= seuil
        if suffisants.any():
            # Plusieurs échanges conviennent : celui qui fait perdre le moins de score
            perte = scores[sortants][:, None] - scores[entrants][None, :]
            i, j = np.unravel_index(np.where(suffisants, perte, np.inf).argmin(), gains.shape)
        else:
            i, j = np.unravel_index(gains.argmax(), gains.shape)
            if gains[i, j] <= 0:
                break  # plus aucun échange n'augmente le total
        choisis[sortants[i]], choisis[entrants[j]] = False, True
    return np.flatnonzero(choisis)


def former_groupes(logements, nb, rayon_m, revenu_min=None, tolerance=0.10, nb_groupes=3):
    """Renvoie (groupes, total_max).

    logements : table avec les colonnes score et revenu_mois.
    groupes : liste de tables, une par groupe, ancrage en premier, avec la colonne distance_ancrage_m.
    revenu_min : revenu mensuel minimum du groupe, accepté à la tolérance près ; None pour ne rien exiger.
    total_max : plus haut revenu trouvé, None sans minimum ou si aucun groupe de nb logements ne tient
    dans le rayon.
    """
    df = logements[logements.revenu_mois > 0].reset_index(drop=True)
    if len(df) < nb:
        return [], None
    x, y = en_metres(df.longitude, df.latitude)
    points, revenus, scores = shapely.points(x, y), df.revenu_mois.to_numpy(), df.score.to_numpy()
    arbre = shapely.STRtree(points)

    seuil = None if revenu_min is None else revenu_min * (1 - tolerance)
    candidats, total_max = [], None
    for ancrage in range(len(df)):
        voisins = arbre.query(points[ancrage], predicate="dwithin", distance=rayon_m)
        if len(voisins) < nb:
            continue
        # L'ancrage d'abord, puis ses voisins du meilleur au moins bon score
        voisins = voisins[np.lexsort((-scores[voisins], voisins != ancrage))]
        if seuil is None:
            choisis = np.arange(nb)
        else:
            choisis = _relever_revenu(revenus[voisins], scores[voisins], nb, seuil)
        total = revenus[voisins[choisis]].sum()
        if seuil is not None:
            total_max = float(total) if total_max is None else max(total_max, float(total))
            if total < seuil:
                continue
        membres = voisins[choisis]
        rang = (-scores[membres].mean(), -total)
        candidats.append((rang, membres, np.hypot(x[membres] - x[ancrage], y[membres] - y[ancrage])))

    groupes, utilises = [], set()
    for _, membres, distances in sorted(candidats, key=lambda c: c[0]):
        if utilises.isdisjoint(membres):
            groupes.append(df.iloc[membres].assign(distance_ancrage_m=distances).reset_index(drop=True))
            utilises.update(membres)
        if len(groupes) == nb_groupes:
            break
    return groupes, total_max
