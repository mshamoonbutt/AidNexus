"""Deterministic choice of who is alerted about a need. No model involved, so it is auditable."""
from .geo import km

KIND = {"shelter": "shelter", "food": "food_packs", "medical": "medical_team", "transport": "vehicle"}
WATER = {"flood", "storm"}  # people are reached by boat; anywhere else by a ground rescue team
MAX_KM = 300  # teams further away than this are not alerted; the need shows as unserved
REUSABLE = {"boat", "vehicle", "medical_team", "rescue_team"}  # freed again when the job is done
TEAM = {"medical_team", "rescue_team"}  # one team goes, however many people need it
UNIT = {"boat": "boat places", "vehicle": "vehicle places", "shelter": "shelter places", "food_packs": "food packs",
        "medical_team": "medical teams", "rescue_team": "rescue teams"}
NEAR_KM = 15  # a cut-off or flooded mark this close applies to the need


def hard_to_reach(need, access, marks) -> str | None:
    """Why a road vehicle may not get to this need, or None. access is what the model read in the
    request; marks are area reports (lat, lng, kind). The rule decides, not the model."""
    n = sum(m["kind"] in ("cut_off", "flooded") and km(need["lat"], need["lng"], m["lat"], m["lng"]) <= NEAR_KM
            for m in marks)
    if n:
        return f"area marked cut off or flooded by {n} {'person' if n == 1 else 'people'}"
    # ponytail: no air resource kind yet, so "air" is treated like the other two; add one with the authority
    return "the request says roads are blocked" if access in ("boat", "air") else None


def reach(hazard, access) -> str:
    """What gets through to people where a road vehicle does not."""
    return "boat" if hazard in WATER or access == "boat" else "rescue_team"


def requirement(need) -> tuple[str | None, int]:
    """(resource kind, units) a need consumes."""
    kind = need["verification"]["reach"] if need["category"] == "rescue" else KIND.get(need["category"])
    return kind, 1 if kind in TEAM else max(1, need["people_count"] or 1)


def eligible(need, resources, units):
    """Everyone to alert: in range and with room, nearest first. resources: dicts with id, org_id,
    capacity, capacity_used, lat, lng. Returns (resource, km, reason), one per organisation."""
    out = {}
    for r in resources:
        d = km(need["lat"], need["lng"], r["lat"], r["lng"])
        free = r["capacity"] - r["capacity_used"]
        if free >= units and d <= MAX_KM and (r["org_id"] not in out or d < out[r["org_id"]][1]):
            out[r["org_id"]] = (r, d, f"{free} {UNIT[r['kind']]} free, {d:.0f} km away")
    return sorted(out.values(), key=lambda x: (x[1], x[0]["id"]))
