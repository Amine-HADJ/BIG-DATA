"""Générer les trois diapositives PDF de B depuis le Gold et les sorties H2.

Depuis la racine : python presentation/partie_b/generer_support.py
N'altère ni les données ni les notebooks. Dépendances du projet uniquement.
"""
from pathlib import Path
import json
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyArrowPatch
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
SORTIE = Path(__file__).resolve().parent
TEMP = Path('/tmp/datathon_partie_b_apercus')
TEMP.mkdir(exist_ok=True)
BLEU, ORANGE, ENCRE, GRIS = '#25628C', '#A45717', '#15293B', '#506273'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'pdf.fonttype': 42, 'font.size': 15})


def texte(ax, x, y, contenu, taille=17, couleur=ENCRE, gras=False, **kwargs):
    return ax.text(x, y, contenu, fontsize=taille, color=couleur,
                   fontweight='bold' if gras else 'normal', va='top', **kwargs)


def page(titre, numero):
    fig = plt.figure(figsize=(13.3333, 7.5), facecolor='white')
    ax = fig.add_axes([0, 0, 1, 1]); ax.set(xlim=(0, 1), ylim=(0, 1)); ax.axis('off')
    texte(ax, .055, .94, titre, 29, gras=True)
    ax.plot([.055, .945], [.835, .835], color=BLEU, linewidth=2)
    texte(ax, .055, .045, 'PARTIE B  |  Données, jointures spatiales et H2', 10, GRIS)
    texte(ax, .945, .045, f'{numero}/3', 10, GRIS, ha='right')
    return fig, ax


def fleche(ax, debut, fin):
    ax.add_patch(FancyArrowPatch(debut, fin, arrowstyle='-|>', mutation_scale=18,
                                linewidth=2, color=BLEU))


def lire_h2():
    n = json.loads((RACINE/'notebooks/05_analyses/05b_services_h2.ipynb').read_text())
    codes = [c for c in n['cells'] if c['cell_type'] == 'code']
    assert all(c.get('execution_count') is not None for c in codes), 'Exécuter H2 avant de générer les slides.'
    assert not any(o.get('output_type') == 'error' for c in codes for o in c.get('outputs', []))
    markdown = '\n'.join(''.join(o.get('data', {}).get('text/markdown', [])) for c in codes for o in c.get('outputs', []))
    streams = '\n'.join(''.join(o.get('text', [])) for c in codes for o in c.get('outputs', []) if o.get('output_type') == 'stream')
    valeurs = re.findall(r'prix géométrique ajusté \*\*([+-][\d.]+) %\*\*, note d.emplacement \*\*([+-][\d.]+)', markdown)
    support = re.search(r'Support commun : ([\d,]+) annonces / ([\d,]+), (\d+) strates', streams)
    assert len(valeurs) == 2 and support, 'Sorties H2 inattendues : vérifier la source avant de présenter.'
    return valeurs, int(support[1].replace(',', '')), int(support[3])


def nombre(n): return f'{n:,}'.replace(',', ' ')


def main():
    gold = pd.read_parquet(RACINE/'data/gold/annonces_indicateurs')
    assert gold.id.is_unique, 'Gold dupliqué : ne pas produire une présentation trompeuse.'
    poi = pd.read_parquet(RACINE/'data/clean/points_interet')
    assert poi.poi_id.is_unique, 'Points d’intérêt dupliqués : vérifier les anciens fichiers locaux.'
    valeurs, n_h2, n_strates = lire_h2()
    figures = []
    fig, ax = page('Données et pipeline Spark', 1)
    texte(ax, .055, .785, 'Objectif : une ligne enrichie par appartement', 21, BLEU, True)
    xs = [.065, .39, .715]
    sections = [
        ('RAW', 'Sources publiques', ['APUR : 60 845 locaux', 'OSM : 63 922 lieux', 'IDFM : 74 974 associations', 'arrêt-ligne']),
        ('CLEAN', 'Nettoyer et harmoniser', [f'{nombre(len(poi))} enregistrements', '3 589 transports', 'APUR prioritaire', 'Doublons : nom + catégorie', '+ distance de 30 m']),
        ('GOLD', 'Enrichir les logements', [f'{nombre(len(gold))} appartements', f'{len(gold.columns)} colonnes', 'Services et transports proches', 'Quartier, IRIS et secteur PLU']),
    ]
    for x, (etape, titre, lignes) in zip(xs, sections):
        texte(ax, x, .66, etape, 16, BLEU, True)
        texte(ax, x, .59, titre, 18, gras=True)
        for j, ligne in enumerate(lignes): texte(ax, x, .50-j*.055, ligne, 15, GRIS)
    fleche(ax, (.285, .64), (.35, .64)); fleche(ax, (.61, .64), (.675, .64))
    ax.plot([.055, .945], [.205, .205], color='#DBE3EA')
    texte(ax, .065, .175, 'Contrôles : identifiants uniques, effectifs, types et relecture Parquet', 17, gras=True)
    texte(ax, .065, .115, 'Rapprochement probabiliste : doublons résiduels possibles. Colonnes de A conservées.', 14, GRIS)
    figures.append(fig)

    fig, ax = page('Jointures spatiales par grille', 2)
    geo = fig.add_axes([.055, .24, .38, .52]); geo.set(xlim=(-875, 875), ylim=(-875, 875)); geo.set_aspect('equal')
    for v in range(-875, 876, 250):
        geo.axvline(v, color='#D5DFE8', linewidth=.8); geo.axhline(v, color='#D5DFE8', linewidth=.8)
    geo.add_patch(Circle((0, 0), 500, facecolor='#E8F1F7', edgecolor=BLEU, alpha=.7, linewidth=2))
    geo.scatter([0], [0], color=ENCRE, s=90, zorder=4)
    geo.scatter([180, -300, 410], [160, 220, -110], color=ORANGE, s=55, zorder=4)
    geo.scatter([650, -600], [400, -550], color='#A8B4BF', s=45, zorder=4)
    geo.annotate('Appartement', (0, 0), xytext=(-95, -32), textcoords='offset points', fontsize=13)
    geo.annotate('500 m', (0, -500), xytext=(0, -20), textcoords='offset points', ha='center', color=BLEU, fontsize=13)
    geo.set_xticks([]); geo.set_yticks([])
    for spine in geo.spines.values(): spine.set_visible(False)
    texte(ax, .065, .18, 'Schéma de principe : cellules d’environ 250 m', 12, GRIS)
    for y, t, detail in [
        (.76, '1. Présélectionner les cellules voisines', 'Voisinage adapté au rayon : pas seulement 9 cellules'),
        (.60, '2. Calculer la distance haversine', 'Fonctions Spark natives ; distances à vol d’oiseau'),
        (.44, '3. Compter les identifiants distincts', '300 m : alimentation / clés ; 400 m : transports ; 500 m : linge'),
    ]:
        texte(ax, .47, y, t, 19, gras=True); texte(ax, .47, y-.065, detail, 13, GRIS)
    texte(ax, .47, .255, 'Bus conservés ; indicateurs ferrés séparés pour le score', 15, BLEU, True)
    texte(ax, .47, .18, 'Jointures à gauche : aucun appartement perdu ou dupliqué', 14, GRIS)
    texte(ax, .055, .095, 'Rattachement aux vrais contours : quartier, IRIS, PLU. Limites signalées : 7 IRIS inconnus, 123 cellules non référencées.', 11, GRIS)
    figures.append(fig)

    fig, ax = page('H2 : aucune prime de prix systématique observée', 3)
    texte(ax, .055, .785, f'{nombre(n_h2)} annonces comparables - {n_strates} groupes arrondissement / capacité', 19, BLEU, True)
    texte(ax, .055, .715, 'Q4 contre Q1 : davantage de commerces, ou transport ferré plus proche', 15, GRIS)
    for x, titre in [(.065, 'Comparaison'), (.59, 'Prix ajusté'), (.79, 'Note sur 5')]:
        texte(ax, x, .61, titre, 15, GRIS, True)
    for y, lib, (prix, note) in zip([.53, .42], ['Commerces du quotidien', 'Proximité du ferré'], valeurs):
        texte(ax, .065, y, lib, 20, gras=True)
        texte(ax, .59, y, prix.replace('.', ',')+' %', 23, BLEU, True)
        texte(ax, .79, y, note.replace('.', ',')+' pt', 22, ORANGE, True)
    ax.plot([.055, .945], [.32, .32], color='#DBE3EA')
    texte(ax, .065, .275, 'Avec le nombre de chambres : mêmes directions observées', 18, gras=True)
    texte(ax, .065, .205, 'Les services peuvent guider l’organisation et la prospection ;', 17, GRIS)
    texte(ax, .065, .155, 'ils ne justifient pas de promettre une hausse du prix.', 18, ENCRE, True)
    texte(ax, .055, .09, 'Prix géométrique standardisé ; note en points sur 5. Associations descriptives, sans causalité ni test de significativité.', 10.5, GRIS)
    figures.append(fig)

    with PdfPages(SORTIE/'partie_b_donnees_jointures_h2.pdf', metadata={
        'Title': 'Partie B - Données, jointures spatiales et H2',
        'Subject': 'Datathon conciergeries Paris - trois diapositives',
        'Author': 'Équipe Datathon CPE Lyon',
    }) as pdf:
        for i, fig in enumerate(figures, 1):
            pdf.savefig(fig)
            fig.savefig(TEMP/f'slide_{i}.png', dpi=120)
            plt.close(fig)
    print('PDF :', SORTIE/'partie_b_donnees_jointures_h2.pdf')
    print('Aperçus :', TEMP)


if __name__ == '__main__':
    main()
