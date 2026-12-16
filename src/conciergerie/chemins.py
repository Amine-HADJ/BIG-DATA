"""Chemins du projet, valables quel que soit le dossier d'où l'on lance un notebook."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Couches de données : brut (fichiers sources), brut Parquet, nettoyé, Gold (prêt pour l'analyse)
RAW_DIR = ROOT / "data" / "raw"
PARQUET_DIR = ROOT / "data" / "raw_parquet"
CLEAN_DIR = ROOT / "data" / "clean"
GOLD_DIR = ROOT / "data" / "gold"

# Graphiques exportés pour la présentation
FIGURES_DIR = ROOT / "presentation" / "figures"
