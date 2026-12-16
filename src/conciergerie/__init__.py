"""Outils communs du projet : chemins des données, session Spark et grille de 250 m."""

from conciergerie.chemins import ROOT, RAW_DIR, PARQUET_DIR, CLEAN_DIR, GOLD_DIR, FIGURES_DIR
from conciergerie.spark import creer_session_spark
from conciergerie.grille import PAS_LAT, PAS_LON, ajouter_cellule
