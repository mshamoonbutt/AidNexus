"""Places: distance, geocoding, and whether a location is inside a known crisis.

Works for any country. External lookups are skipped when AIDNEXUS_OFFLINE=1 (used by tests).
"""
import json
import os
import threading
import time
from datetime import date, timedelta
from functools import cache, lru_cache
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parents[3] / "data"
UA = {"User-Agent": "AidNexus-hackathon-demo"}
NOMINATIM = "https://nominatim.openstreetmap.org"
GDACS = "https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH"
# Rough reach of a live alert around its reported centre, by GDACS event type.
# ponytail: point + radius, not the real footprint; use the alert's polygon when it matters
RADIUS_KM = {"EQ": 150, "TC": 300, "FL": 150, "VO": 100, "WF": 100}
EVENT = {"EQ": "earthquake", "TC": "cyclone", "FL": "flood", "VO": "volcano", "WF": "wildfire"}


def offline():
    return os.environ.get("AIDNEXUS_OFFLINE") == "1"


def km(lat1, lng1, lat2, lng2):
    a = sin(radians(lat2 - lat1) / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(
        radians(lng2 - lng1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


@cache
def load(name):
    return json.loads((DATA / name).read_text())


# ---- geocoding ---------------------------------------------------------------------------
# ponytail: public Nominatim, one request a second; a hosted or self-run geocoder for real load

_gate, _last = threading.Lock(), [0.0]


def _nominatim(path, **params):
    with _gate:
        time.sleep(max(0, 1.1 - (time.time() - _last[0])))
        try:
            r = httpx.get(f"{NOMINATIM}/{path}", headers=UA, timeout=10,
                          params={"format": "jsonv2", "accept-language": "en", **params})
            r.raise_for_status()
            return r.json()
        finally:
            _last[0] = time.time()


@lru_cache(maxsize=4096)
def _reverse(lat, lng):
    a = _nominatim("reverse", lat=lat, lon=lng, zoom=8).get("address", {})
    region = next((a[k] for k in ("city", "county", "district", "state_district", "state") if k in a), None)
    return ", ".join(x for x in (region, a.get("country")) if x) or None, a.get("country_code")


def place(lat, lng):
    """(region name for the public feed, two-letter country code). Only coordinates rounded to about
    1 km leave the server. The code is None when the geocoder cannot be reached and we do not know."""
    if not offline():
        try:
            name, code = _reverse(round(lat, 2), round(lng, 2))
            if name:
                return name, code
        except (httpx.HTTPError, ValueError):
            pass
    near = min(load("districts.json"), key=lambda d: km(lat, lng, d["lat"], d["lng"]))
    # ponytail: the fallback list has no country, so near a border it could be the neighbour's
    return (near["name"] if km(lat, lng, near["lat"], near["lng"]) < 150 else f"{lat:.1f}, {lng:.1f}"), None


@lru_cache(maxsize=1024)
def locate(place: str):
    """Coordinates for a place name someone said or typed, or None."""
    if offline() or not place.strip():
        return None
    try:
        hit = _nominatim("search", q=place.strip()[:120], limit=1)
        return (float(hit[0]["lat"]), float(hit[0]["lon"])) if hit else None
    except (httpx.HTTPError, ValueError, KeyError):
        return None


# ---- crisis zones ------------------------------------------------------------------------

def in_ring(lat, lng, ring):
    """Ray casting; ring is a list of [lng, lat] as in GeoJSON."""
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lng < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


_events = {"at": 0.0, "ok": None, "list": []}  # at: last try, ok: last time GDACS answered


def live_events():
    """Current orange and red natural-disaster alerts worldwide (GDACS), refreshed every 15 minutes."""
    if offline():
        return []
    if time.time() - _events["at"] > 900:
        try:
            r = httpx.get(GDACS, headers=UA, timeout=15, params={
                "eventlist": ";".join(RADIUS_KM), "alertlevel": "Orange;Red",
                "fromDate": str(date.today() - timedelta(days=30)), "toDate": str(date.today())})
            r.raise_for_status()
            _events["list"] = [
                {"name": f["properties"]["name"], "type": EVENT[f["properties"]["eventtype"]],
                 "alert": f["properties"]["alertlevel"], "from": (f["properties"].get("fromdate") or "")[:10],
                 "url": (f["properties"].get("url") or {}).get("report"), "lng": f["geometry"]["coordinates"][0],
                 "lat": f["geometry"]["coordinates"][1],
                 "radius_km": RADIUS_KM[f["properties"]["eventtype"]]}
                for f in r.json().get("features", [])
                if f["properties"].get("eventtype") in RADIUS_KM and f["geometry"]["type"] == "Point"]
            _events["ok"] = time.time()
        except (httpx.HTTPError, ValueError, KeyError):
            pass  # keep the last good list; the listed areas still work
        _events["at"] = time.time()
    return _events["list"]


def live_checked():
    """When GDACS last answered, or None: 'no alerts' and 'could not ask' must not look the same."""
    return _events["ok"]


def crisis_at(lat, lng):
    """(type, short description) of the reported area or live alert covering this point, or None."""
    for f in load("zones.geojson")["features"]:
        if in_ring(lat, lng, f["geometry"]["coordinates"][0]):
            return f['properties']['type'], f"reported {f['properties']['type']} area: {f['properties']['name']} (source: {f['properties']['source']})"
    for e in live_events():
        if km(lat, lng, e["lat"], e["lng"]) <= e["radius_km"]:
            return e['type'], f"live {e['alert'].lower()} alert: {e['name']}"
    return None
