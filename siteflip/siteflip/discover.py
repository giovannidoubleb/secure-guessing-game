"""Finds local businesses around a location using OpenStreetMap (free, no account)."""

from __future__ import annotations

import math
import re
import time

import requests

UA = {"User-Agent": "siteflip/0.1 (local business finder)"}
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

# Default mix of business types that usually buy websites.
DEFAULT_FILTERS = [
    '["shop"]',
    '["craft"]',
    '["healthcare"]',
    '["amenity"~"^(restaurant|cafe|bar|pub|fast_food|ice_cream|dentist|doctors|clinic|veterinary|pharmacy|car_repair|car_wash|driving_school|childcare|kindergarten)$"]',
    '["office"~"^(lawyer|accountant|estate_agent|insurance|architect|tax_advisor|financial)$"]',
    '["leisure"~"^(fitness_centre|sports_centre|dance)$"]',
    '["tourism"~"^(hotel|guest_house|motel)$"]',
]

# Friendly names you can put under search.categories.
CATEGORY_FILTERS = {
    "restaurant": '["amenity"~"^(restaurant|fast_food)$"]',
    "cafe": '["amenity"="cafe"]',
    "bar": '["amenity"~"^(bar|pub)$"]',
    "dentist": '["amenity"="dentist"]',
    "doctor": '["amenity"~"^(doctors|clinic)$"]',
    "vet": '["amenity"="veterinary"]',
    "salon": '["shop"~"^(hairdresser|beauty|cosmetics|massage|tattoo)$"]',
    "barber": '["shop"="hairdresser"]',
    "gym": '["leisure"~"^(fitness_centre|sports_centre)$"]',
    "auto": '["shop"~"^(car|car_repair|car_parts|tyres)$"]',
    "contractor": '["craft"]',
    "plumber": '["craft"="plumber"]',
    "electrician": '["craft"="electrician"]',
    "lawyer": '["office"="lawyer"]',
    "accountant": '["office"~"^(accountant|tax_advisor)$"]',
    "realtor": '["office"="estate_agent"]',
    "hotel": '["tourism"~"^(hotel|guest_house|motel)$"]',
    "retail": '["shop"]',
}


def geocode(location: str) -> tuple[float, float]:
    m = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$", location)
    if m:
        return float(m.group(1)), float(m.group(2))
    r = requests.get(NOMINATIM, params={"q": location, "format": "json", "limit": 1}, headers=UA, timeout=30)
    r.raise_for_status()
    hits = r.json()
    if not hits:
        raise ValueError(f"Couldn't find location: {location!r}")
    return float(hits[0]["lat"]), float(hits[0]["lon"])


def build_query(lat: float, lon: float, radius_m: int, categories: list[str]) -> str:
    filters = [CATEGORY_FILTERS.get(c, f'["shop"="{c}"]') for c in categories] if categories else DEFAULT_FILTERS
    around = f"(around:{radius_m},{lat},{lon})"
    parts = "\n".join(f'  nwr{around}["name"]{f};' for f in filters)
    return f"[out:json][timeout:180];\n(\n{parts}\n);\nout center tags;"


def _category(tags: dict) -> str:
    for k in ("shop", "amenity", "craft", "office", "healthcare", "leisure", "tourism"):
        if k in tags:
            return f"{k}:{tags[k]}"
    return ""


def _address(tags: dict) -> str:
    street = " ".join(x for x in (tags.get("addr:housenumber"), tags.get("addr:street")) if x)
    parts = [street, tags.get("addr:city"), tags.get("addr:state"), tags.get("addr:postcode")]
    return ", ".join(p for p in parts if p)


def find_businesses(location: str, radius_km: float, categories: list[str], limit: int) -> list[dict]:
    lat, lon = geocode(location)
    q = build_query(lat, lon, int(radius_km * 1000), categories)
    data = None
    for url in OVERPASS:
        try:
            r = requests.post(url, data={"data": q}, headers=UA, timeout=200)
            r.raise_for_status()
            data = r.json()
            break
        except (requests.RequestException, ValueError):
            time.sleep(2)
    if data is None:
        raise RuntimeError("OpenStreetMap (Overpass) didn't answer; try again in a few minutes.")
    out = []
    for el in data.get("elements", []):
        t = el.get("tags", {})
        name = t.get("name")
        if not name:
            continue
        c = el.get("center") or el
        out.append({
            "source_id": f"osm:{el['type']}/{el['id']}",
            "name": name,
            "category": _category(t),
            "website": t.get("website") or t.get("contact:website") or t.get("url"),
            "email": t.get("email") or t.get("contact:email"),
            "phone": t.get("phone") or t.get("contact:phone"),
            "address": _address(t),
            "lat": c.get("lat"),
            "lon": c.get("lon"),
        })
    # Nearest first, so a big radius still starts close to home.
    out.sort(key=lambda b: (b["lat"] - lat) ** 2 + ((b["lon"] - lon) * math.cos(math.radians(lat))) ** 2
             if b["lat"] is not None else 1e9)
    return out[:limit]
