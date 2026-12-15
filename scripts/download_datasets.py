"""Download source data for the Paris Datathon, without cleaning the records.

Run from any directory with Python 3. Downloads are resumable at dataset level;
existing files must match the recorded SHA-256 before they can be reused.
"""

import csv
import gzip
import hashlib
import io
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "sources.json"
USER_AGENT = "CPE-Lyon-Datathon/1.0 (educational dataset download)"
BBOX = "48.80,2.20,48.92,2.49"  # Paris and a margin; filter precisely in Spark.
# Some macOS Python installations lack their own CA bundle. Use the system
# trust store when available, preserving TLS certificate verification.
SSL_CONTEXT = ssl.create_default_context(
    cafile="/etc/ssl/cert.pem" if Path("/etc/ssl/cert.pem").exists() else None
)


def now():
    return datetime.now(timezone.utc).isoformat()


def request(url, data=None, timeout=180):
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    req = urllib.request.Request(url, data=data, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as response:
                content = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    content = gzip.decompress(content)
                return content
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def get_json(url):
    value = json.loads(request(url))
    if isinstance(value, dict) and value.get("error"):
        raise ValueError(f"API error: {value['error']}")
    return value


def dump_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")


def fingerprint(content):
    return hashlib.sha256(content).hexdigest()


def save_manifest():
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    temp = MANIFEST.with_suffix(".json.part")
    temp.write_bytes(dump_json(manifest))
    temp.replace(MANIFEST)


def existing(key):
    record = manifest["datasets"].get(key)
    if not record or record.get("status") != "downloaded":
        return False
    path = ROOT / record["path"]
    if path.exists() and fingerprint(path.read_bytes()) == record["sha256"]:
        print(f"REUSE {key}", flush=True)
        return True
    raise ValueError(f"Existing dataset changed or missing: {path}")


def store(key, filename, content, source, license_name, source_page, **details):
    path = RAW / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite an untracked file: {path}")
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_bytes(content)
    temp.replace(path)
    manifest["datasets"][key] = {
        "status": "downloaded",
        "path": str(path.relative_to(ROOT)),
        "url": source,
        "source_page": source_page,
        "license": license_name,
        "downloaded_at_utc": now(),
        "bytes": len(content),
        "sha256": fingerprint(content),
        **details,
    }
    save_manifest()
    print(f"OK {key}: {len(content) / 1e6:.2f} MB", flush=True)


def csv_info(content, compressed=False, delimiter=","):
    if compressed:
        content = gzip.decompress(content)
    reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")), delimiter=delimiter)
    fields = reader.fieldnames or []
    if not fields or any("<html" in f.lower() for f in fields):
        raise ValueError("Invalid CSV response")
    count = sum(1 for _ in reader)
    if not count:
        raise ValueError("Empty dataset")
    return {"record_count": count, "columns": fields}


def airbnb():
    key = "airbnb_listings"
    if existing(key):
        return
    page = "https://insideairbnb.com/get-the-data/"
    html = request(page).decode("utf-8")
    urls = re.findall(
        r'https://data\.insideairbnb\.com/france/ile-de-france/paris/\d{4}-\d{2}-\d{2}/data/listings\.csv\.gz',
        html,
    )
    if not urls:
        raise ValueError("No Paris detailed listings link found")
    url = sorted(set(urls), reverse=True)[0]
    content = request(url)
    info = csv_info(content, compressed=True)
    required = {"id", "latitude", "longitude", "room_type", "price", "amenities"}
    if not required.issubset(info["columns"]):
        raise ValueError("Required Airbnb columns missing")
    store(key, "airbnb/listings.csv.gz", content, url, "CC BY 4.0", page,
          snapshot_date=url.split("/paris/")[1].split("/")[0], **info)


def quartiers():
    key = "paris_quarters"
    if existing(key):
        return
    base = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/quartier_paris"
    metadata = get_json(base)
    url = base + "/exports/geojson?limit=-1"
    content = request(url)
    value = json.loads(content)
    count = len(value["features"])
    expected = metadata["metas"]["default"]["records_count"]
    if count != expected:
        raise ValueError(f"Incomplete quarter export: {count}/{expected}")
    store(key, "geography/quartiers_paris.geojson", content, url, "ODbL",
          "https://opendata.paris.fr/explore/dataset/quartier_paris/",
          record_count=count, metadata=metadata)


def transport():
    key = "idfm_stops_lines"
    if existing(key):
        return
    base = "https://data.iledefrance-mobilites.fr/api/explore/v2.1/catalog/datasets/arrets-lignes"
    metadata = get_json(base)
    # Full regional source: retain nearby stops across the Paris boundary.
    url = base + "/exports/csv?limit=-1&use_labels=false&delimiter=%3B"
    content = request(url)
    info = csv_info(content, delimiter=";")
    store(key, "transport/arrets_lignes_idfm.csv", content, url, "ODbL",
          "https://prim.iledefrance-mobilites.fr/fr/jeux-de-donnees/arrets-lignes",
          scope="Ile-de-France; filter Paris and its surroundings in Spark",
          grain="stop-line association, NOT one unique station per row",
          metadata=metadata, **info)


def commerces():
    key = "apur_commerces_2023"
    if existing(key):
        return
    item = "0984a17f57b148db95491085f2cc1533"
    metadata_url = f"https://www.arcgis.com/sharing/rest/content/items/{item}?f=json"
    metadata = get_json(metadata_url)
    service = metadata["url"].rstrip("/")
    layer = service if re.search(r"/\d+$", service) else service + "/0"
    schema = get_json(layer + "?f=json")
    query = layer + "/query"
    # Pagination by object IDs avoids silent ArcGIS export truncation.
    ids_url = query + "?" + urllib.parse.urlencode({
        "where": "1=1", "returnIdsOnly": "true", "f": "json"
    })
    ids = get_json(ids_url)["objectIds"]
    features = []
    pages = []
    for start in range(0, len(ids), 1000):
        params = {"objectIds": ",".join(map(str, ids[start:start + 1000])),
                  "outFields": "*", "outSR": "4326", "f": "geojson"}
        url = query + "?" + urllib.parse.urlencode(params)
        page = get_json(url)
        if page.get("exceededTransferLimit"):
            raise ValueError("ArcGIS page exceeded transfer limit")
        features.extend(page["features"])
        pages.append(url)
        print(f"APUR {len(features)}/{len(ids)}", flush=True)
    if len(features) != len(ids):
        raise ValueError(f"Incomplete APUR export: {len(features)}/{len(ids)}")
    store(key, "commerce/bdcom_2023.geojson",
          dump_json({"type": "FeatureCollection", "features": features}),
          query, "ODbL",
          "https://www.apur.org/fr/open-data-cartes/open-data/base-donnees-commerces-parisiens",
          record_count=len(features), vintage="2023", metadata=metadata,
          layer_schema=schema, requests=pages,
          note="Raw records of the provider's commerce layer assembled without cleaning; activity labels are in layer_schema field domains.")


def osm():
    key = "osm_services"
    if existing(key):
        return
    query = f'''[out:json][timeout:150];
    (
      nwr["shop"]({BBOX});
      nwr["amenity"~"^(restaurant|cafe|fast_food|bar|pub|pharmacy|left_luggage|luggage_locker)$"]({BBOX});
      nwr["luggage_storage"="yes"]({BBOX});
      nwr["shop"="laundry"]({BBOX});
    );
    out center tags;'''
    endpoints = ["https://overpass-api.de/api/interpreter",
                 "https://overpass.kumi.systems/api/interpreter"]
    last_error = None
    for url in endpoints:
        try:
            content = request(url, urllib.parse.urlencode({"data": query}).encode(), timeout=210)
            value = json.loads(content)
            if value.get("remark"):
                raise ValueError(f"Overpass incomplete response: {value['remark']}")
            if not value.get("elements"):
                raise ValueError("Empty Overpass response")
            store(key, "services/osm_services_paris.json", content, url, "ODbL",
                  "https://www.openstreetmap.org/copyright",
                  record_count=len(value["elements"]), query=query, bbox=BBOX,
                  osm_timestamp=value.get("osm3s", {}).get("timestamp_osm_base"),
                  note="OSM coverage is incomplete. Luggage service must be explicitly tagged; ordinary shops are not luggage partners.")
            return
        except Exception as error:
            last_error = error
    raise last_error


if __name__ == "__main__":
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {
        "created_at_utc": now(), "datasets": {},
        "purpose": "Paris concierge Datathon: raw sources, no cleaning or revenue claims",
    }
    for job in [airbnb, quartiers, transport, commerces, osm]:
        print(f"START {job.__name__}", flush=True)
        try:
            job()
        except Exception as error:
            print(f"FAILED {job.__name__}: {error}", flush=True)
            manifest.setdefault("errors", []).append({"job": job.__name__, "at_utc": now(), "error": str(error)})
            save_manifest()
    print("Manifest:", MANIFEST, flush=True)
