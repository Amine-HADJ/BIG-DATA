"""Téléchargement des sources complémentaires (DPE, DVF, PLU, INSEE, IRIS), sans nettoyage.

Objectif : enrichir le projet avec deux jeux officiels du cours (DPE ADEME, DVF)
et des couches de contexte (zone d'encadrement touristique, logements par IRIS).
Les fichiers vont dans data/raw/ et sont enregistrés dans le manifeste data/raw/sources.json.
"""

import csv
import gzip
import io
import json
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "sources.json"
USER_AGENT = "CPE-Lyon-Datathon/1.0 (educational dataset download)"


def now():
    return datetime.now(timezone.utc).isoformat()


def get(url, timeout=300):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except Exception:
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    print(f"OK {path.relative_to(ROOT)} ({len(content) / 1e6:.1f} Mo)", flush=True)


def record(key, **details):
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"datasets": {}}
    manifest["datasets"][key] = {"status": "downloaded", "downloaded_at_utc": now(), **details}
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))


# DPE ADEME : diagnostics des logements existants de Paris, colonnes utiles uniquement (API paginée)
def dpe():
    columns = ["numero_dpe", "date_etablissement_dpe", "etiquette_dpe", "etiquette_ges", "type_batiment",
               "periode_construction", "annee_construction", "surface_habitable_logement",
               "conso_5_usages_par_m2_ep", "code_postal_ban", "code_insee_ban", "_geopoint"]
    url = ("https://data.ademe.fr/data-fair/api/v1/datasets/dpe03existant/lines?"
           + urllib.parse.urlencode({"size": 10000, "qs": "code_departement_ban:75", "select": ",".join(columns)}))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns[:-1] + ["latitude", "longitude"])
    total = rows = 0
    while url:
        page = json.loads(get(url))
        total = page.get("total", total)
        for line in page["results"]:
            lat, lon = (line.get("_geopoint") or ",").split(",")
            writer.writerow([line.get(c, "") for c in columns[:-1]] + [lat, lon])
        rows += len(page["results"])
        print(f"DPE {rows}/{total}", flush=True)
        url = page.get("next") if page["results"] else None
    path = RAW / "dpe" / "dpe_logements_paris.csv"
    save(path, buffer.getvalue().encode("utf-8"))
    record("ademe_dpe_paris", path=str(path.relative_to(ROOT)), record_count=rows,
           url="https://data.ademe.fr/datasets/dpe03existant", license="Licence Ouverte / Etalab",
           scope="Département 75, DPE logements existants depuis juillet 2021", columns=columns)


# DVF géolocalisées : ventes immobilières de Paris (département 75), une année par fichier
def dvf():
    files = []
    for year in range(2021, 2026):
        url = f"https://files.data.gouv.fr/geo-dvf/latest/csv/{year}/departements/75.csv.gz"
        path = RAW / "dvf" / f"dvf_75_{year}.csv.gz"
        save(path, get(url))
        files.append({"year": year, "url": url, "path": str(path.relative_to(ROOT))})
    record("dvf_paris", files=files, license="Licence Ouverte / Etalab",
           source_page="https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/")


# PLU bioclimatique : secteur d'encadrement des hébergements touristiques (Ville de Paris)
def plu():
    url = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/plub_hebtour/exports/geojson"
    path = RAW / "geography" / "plu_hebergements_touristiques.geojson"
    content = get(url)
    save(path, content)
    record("paris_plu_hebergements_touristiques", path=str(path.relative_to(ROOT)), url=url, license="ODbL",
           record_count=len(json.loads(content)["features"]),
           source_page="https://www.data.gouv.fr/datasets/plu-bioclimatique-secteur-dencadrement-des-hebergements-touristiques-emprise")


# INSEE : logements par IRIS (recensement 2022), fichier national extrait du zip
def insee():
    url = "https://www.insee.fr/fr/statistiques/fichier/8647012/base-ic-logement-2022_csv.zip"
    archive = zipfile.ZipFile(io.BytesIO(get(url)))
    for name in archive.namelist():
        if name.lower().endswith(".csv"):
            save(RAW / "insee" / Path(name).name, archive.read(name))
    record("insee_logement_iris_2022", path="data/raw/insee/", url=url, license="Licence Ouverte / Etalab",
           source_page="https://www.insee.fr/fr/statistiques/8647012")


# Contours des IRIS de Paris (pour cartographier les données INSEE)
def iris():
    url = ("https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/georef-france-iris/exports/geojson?"
           + urllib.parse.urlencode({"where": "dep_code='75'"}))
    path = RAW / "geography" / "iris_paris.geojson"
    content = get(url)
    save(path, content)
    record("iris_paris", path=str(path.relative_to(ROOT)), url=url, license="Licence Ouverte / Etalab (IGN, INSEE)",
           record_count=len(json.loads(content)["features"]))


# Dates des avis Airbnb (une ligne par avis : listing_id, date), pour suivre le marché dans le temps
def avis():
    url = "https://data.insideairbnb.com/france/ile-de-france/paris/2026-09-16/visualisations/reviews.csv"
    content = gzip.compress(get(url), compresslevel=9)
    path = RAW / "airbnb" / "reviews.csv.gz"
    save(path, content)
    record("airbnb_reviews_dates", path=str(path.relative_to(ROOT)), url=url, license="CC BY 4.0",
           source_page="https://insideairbnb.com/get-the-data/", snapshot="2026-09-16")


if __name__ == "__main__":
    import sys
    # Option : python scripts/download_extra_datasets.py dpe dvf  (seulement certaines sources)
    jobs = {job.__name__: job for job in [plu, iris, dvf, insee, dpe, avis]}
    for job in [jobs[name] for name in sys.argv[1:]] or jobs.values():
        print(f"START {job.__name__}", flush=True)
        try:
            job()
        except Exception as error:
            print(f"FAILED {job.__name__}: {error}", flush=True)
