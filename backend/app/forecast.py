"""Flood risk from river discharge (Open-Meteo Flood API, GloFAS-based, global, no key)."""
from datetime import date, timedelta
from functools import lru_cache

import httpx

from .db import db
from .engine import geo

API = "https://flood-api.open-meteo.com/v1/flood"
# ponytail: thresholds from one year of history at the point; upgrade to GloFAS return periods


def level(past: list[float], ahead: list[float]) -> str:
    """watch: the coming week's peak is above 90% of days in the past year.
    high: it is above every day in the past year."""
    if not past or not ahead:
        return "none"
    peak, ranked = max(ahead), sorted(past)
    if peak > ranked[-1]:
        return "high"
    return "watch" if peak >= ranked[int(0.9 * len(ranked))] else "none"


@lru_cache(maxsize=64)
def _fetch(coords: tuple, start: str, end: str):
    """One request for all points. The API returns a list, or a single object for one point."""
    r = httpx.get(API, timeout=30, params={
        "latitude": ",".join(str(la) for la, _ in coords),
        "longitude": ",".join(str(lo) for _, lo in coords),
        "daily": "river_discharge", "start_date": start, "end_date": end})
    r.raise_for_status()
    data = r.json()
    return [d["daily"]["river_discharge"] for d in (data if isinstance(data, list) else [data])]


def risk(country="", on: date | None = None):
    """Risk per river point for the week starting `on` (today if None; a past date is a replay).
    No country means every river point we have."""
    on = on or date.today()
    pts = [p for p in geo.load("river_points.json") if country.upper() in ("", p["country"])]
    if not pts:
        return []
    series = _fetch(tuple((p["lat"], p["lng"]) for p in pts),
                    str(on - timedelta(days=365)), str(on + timedelta(days=6)))
    out = []
    for p, s in zip(pts, series):
        past, ahead = [x for x in s[:-7] if x is not None], [x for x in s[-7:] if x is not None]
        out.append({**p, "level": level(past, ahead), "peak_m3s": round(max(ahead, default=0)),
                    "year_max_m3s": round(max(past, default=0))})
    return out


def preposition(points):
    """For each high-risk point, the nearest free boats and food stock to move there in advance.
    Suggestions only: nothing is reserved until a person confirms."""
    with db() as c:
        res = [dict(r) for r in c.execute(
            "SELECT r.*, o.name AS org_name, o.country FROM resources r JOIN orgs o ON o.id=r.org_id "
            "WHERE o.verified=1 AND r.active=1 AND r.kind IN ('boat','food_packs') AND r.capacity > r.capacity_used")]
    plan = []
    for p in (p for p in points if p["level"] == "high"):
        for kind in ("boat", "food_packs"):
            near = sorted((r for r in res if r["kind"] == kind and (r["country"] or "").upper() == p["country"]),
                          key=lambda r: geo.km(p["lat"], p["lng"], r["lat"], r["lng"]))[:2]
            for r in near:
                plan.append({"point": p["name"], "kind": kind, "org": r["org_name"],
                             "free": r["capacity"] - r["capacity_used"],
                             "km": round(geo.km(p["lat"], p["lng"], r["lat"], r["lng"]))})
    return plan
