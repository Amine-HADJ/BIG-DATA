"""Inspect raw source coverage without cleaning or modifying source data."""

import csv
import gzip
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def check_airbnb():
    with gzip.open(RAW / "airbnb/listings.csv.gz", "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        fields = ["price", "latitude", "longitude", "room_type", "property_type",
                  "accommodates", "bedrooms", "beds", "amenities", "square_feet",
                  "surface_m2", "rooms"]
        present = [f for f in fields if f in columns]
        populated = Counter()
        types = Counter()
        dates = Counter()
        identifiers = set()
        count = duplicate_ids = invalid_coordinates = 0
        for row in reader:
            count += 1
            identifier = row["id"]
            duplicate_ids += identifier in identifiers
            identifiers.add(identifier)
            types[row.get("room_type", "")] += 1
            dates[row.get("last_scraped", "")] += 1
            for field in present:
                if row.get(field, "").strip().lower() not in {"", "null", "none", "n/a"}:
                    populated[field] += 1
            try:
                lat, lon = float(row["latitude"]), float(row["longitude"])
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    invalid_coordinates += 1
            except (ValueError, TypeError):
                invalid_coordinates += 1
        return {"record_count": count, "duplicate_ids": duplicate_ids,
                "invalid_or_missing_coordinates": invalid_coordinates,
                "columns": columns, "missing_project_fields": [f for f in fields if f not in columns],
                "populated_counts": dict(populated), "room_types": dict(types),
                "last_scraped_dates": dict(dates),
                "limits": ["Observed advertised prices, not realized income.",
                           "Coordinates may be approximate; small-radius boundaries are uncertain.",
                           "Bedrooms are not total rooms; missing surface must not be invented."]}


def check_transport():
    with (RAW / "transport/arrets_lignes_idfm.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        count = 0
        ids = set()
        modes = Counter()
        for row in reader:
            count += 1
            ids.add(row.get("stop_id"))
            modes[row.get("mode")] += 1
        return {"record_count": count, "unique_stop_ids": len(ids), "modes": dict(modes),
                "scope": "Ile-de-France, not just Paris",
                "limit": "Rows are stop-line associations; stop IDs may still represent platforms rather than unique stations."}


def check_osm():
    data = json.loads((RAW / "services/osm_services_paris.json").read_text())
    luggage = []
    for element in data["elements"]:
        tags = element.get("tags", {})
        if tags.get("amenity") in {"left_luggage", "luggage_locker"} or tags.get("luggage_storage") == "yes":
            luggage.append({"type": element["type"], "id": element["id"],
                            "name": tags.get("name"), "amenity": tags.get("amenity"),
                            "luggage_storage": tags.get("luggage_storage")})
    return {"element_count": len(data["elements"]),
            "explicitly_tagged_luggage_element_count": len(luggage),
            "luggage_elements": luggage,
            "limits": ["Not an exhaustive directory or a verified commercial partnership list.",
                       "Nodes/ways for a single place may require deduplication."]}


def check_commerce():
    data = json.loads((RAW / "commerce/bdcom_2023.geojson").read_text())
    ids = [f["properties"]["OBJECTID"] for f in data["features"]]
    types = Counter(f["properties"].get("type") for f in data["features"])
    return {"record_count": len(ids), "duplicate_object_ids": len(ids) - len(set(ids)),
            "local_types": dict(types), "vintage": "2023",
            "limit": "Historical survey, not a live business-opening directory. Activity-code labels are preserved in sources.json."}


if __name__ == "__main__":
    checks = {}
    for name, check in [("airbnb", check_airbnb), ("commerce", check_commerce),
                        ("transport", check_transport), ("osm", check_osm)]:
        try:
            checks[name] = check()
            print(name, {k: v for k, v in checks[name].items() if k not in {"columns", "luggage_elements"}})
        except FileNotFoundError:
            checks[name] = {"status": "not_downloaded"}
    target = ROOT / "data" / "checks.json"
    target.write_text(json.dumps({"checked_at_utc": datetime.now(timezone.utc).isoformat(),
                                 "checks": checks}, indent=2, ensure_ascii=False))
    print(target)
