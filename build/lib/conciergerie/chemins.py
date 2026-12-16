"""Chemins du projet, valables quel que soit le dossier d'où l'on lance un notebook."""

import json
from importlib.metadata import distribution
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname


def _racine_projet():
    # Import depuis les sources (installation éditable).
    racine = Path(__file__).resolve().parents[2]
    if (racine / "pyproject.toml").is_file() and (racine / "src" / "conciergerie").is_dir():
        return racine

    # Une installation standard copie le paquet dans site-packages.
    # pip conserve l'emplacement du dépôt source dans direct_url.json (PEP 610).
    provenance = distribution("conciergerie").read_text("direct_url.json")
    if provenance:
        url = urlparse(json.loads(provenance)["url"])
        if url.scheme == "file" and url.netloc in ("", "localhost"):
            racine = Path(url2pathname(url.path)).resolve()
            if (racine / "pyproject.toml").is_file() and (racine / "src" / "conciergerie").is_dir():
                return racine

    raise RuntimeError(
        "Dépôt source introuvable. Depuis sa racine, réinstaller avec : "
        "python -m pip install ."
    )


ROOT = _racine_projet()

# Couches de données : brut (fichiers sources), brut Parquet, nettoyé, Gold (prêt pour l'analyse)
RAW_DIR = ROOT / "data" / "raw"
PARQUET_DIR = ROOT / "data" / "raw_parquet"
CLEAN_DIR = ROOT / "data" / "clean"
GOLD_DIR = ROOT / "data" / "gold"

# Graphiques exportés pour la présentation
FIGURES_DIR = ROOT / "presentation" / "figures"
