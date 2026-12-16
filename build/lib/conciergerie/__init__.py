"""Outils communs du projet : chemins des données et session Spark."""

from conciergerie.chemins import ROOT, RAW_DIR, PARQUET_DIR, CLEAN_DIR, GOLD_DIR, FIGURES_DIR
from conciergerie.spark import creer_session_spark
