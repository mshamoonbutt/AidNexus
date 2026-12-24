"""Deterministic matching of a need to a resource. No model involved, so every choice is auditable."""
from .geo import km

KIND = {"rescue": "boat", "shelter": "shelter", "food": "food_packs",
        "medical": "medical_team", "transport": "vehicle"}
MAX_KM = 300  # help further away than this is not "assigned"; the need shows as unserved
REUSABLE = {"boat", "vehicle", "medical_team", "pharmacy"}  # freed again when the job is done
NEAR_KM = 15  # a cut-off or flooded mark this close applies to the need


def hard_to_reach(need, access, marks) -> str | None:
    """Why a road vehicle may not get to this need, or None. access is what the model read in the
    request; marks are area reports (lat, lng, kind). The rule decides, not the model."""
    n = sum(m["kind"] in ("cut_off", "flooded") and km(need["lat"], need["lng"], m["lat"], m["lng"]) <= NEAR_KM
            for m in marks)
    if n:
        return f"area marked cut off or flooded by {n} {'person' if n == 1 else 'people'}"
    # ponytail: no air resource kind yet, so "air" is treated like "boat"; add one with the authority
    return "the request says roads are blocked" if access in ("boat", "air") else None


def requirement(need) -> tuple[str | None, int]:
    """(resource kind, units) a need consumes. A funded medical bill goes to a pharmacy."""
    if need["category"] == "medical" and need["amount"]:
        return "pharmacy", 1
    kind = KIND.get(need["category"])
    return kind, 1 if kind == "medical_team" else max(1, need["people_count"] or 1)


def cost(need, r) -> float:
    """Distance, inflated by how busy the resource already is, so load spreads across orgs."""
    return km(need["lat"], need["lng"], r["lat"], r["lng"]) * (1 + r["capacity_used"] / r["capacity"])


def pick(need, resources, units):
    """resources: dicts with id, org_name, kind, capacity, capacity_used, lat, lng.
    Returns (resource, cost, reason) or None when nothing in range has room."""
    free = [r for r in resources if r["capacity"] - r["capacity_used"] >= units
            and km(need["lat"], need["lng"], r["lat"], r["lng"]) <= MAX_KM]
    if not free:
        return None
    best = min(free, key=lambda r: (cost(need, r), r["id"]))
    d = km(need["lat"], need["lng"], best["lat"], best["lng"])
    reason = (f"{best['org_name']}: lowest cost of {len(free)} with a free {best['kind']} "
              f"({d:.0f} km away, {best['capacity_used']} of {best['capacity']} in use)")
    return best, cost(need, best), reason
