"""SIMULATION, not real data. Compares two ways of serving the same seeded needs.

Assumptions (state these when showing the numbers):
- needs are scattered around the four Pakistani flood zones, some close to cities and some remote
- every org has the same number of deliveries it can make
- baseline: each org works alone and serves the needs nearest to itself, unaware of the others
- coordinated: needs are taken in urgency order and each goes to the cheapest org with room
"""
import random

from .engine import geo


def run(n_needs=200, per_org=8, seed=7):
    rng = random.Random(seed)
    boxes = [f["geometry"]["coordinates"][0] for f in geo.load("zones.geojson")["features"][:4]]
    needs = []
    for i in range(n_needs):
        ring = rng.choice(boxes)
        lngs, lats = [p[0] for p in ring], [p[1] for p in ring]
        spread = rng.choice([0, 0, 0.6])  # a third of needs fall well outside the easy areas
        needs.append({"id": i, "urgency": rng.randint(1, 5),
                      "lat": rng.uniform(min(lats), max(lats)) + rng.uniform(-spread, spread),
                      "lng": rng.uniform(min(lngs), max(lngs)) + rng.uniform(-spread, spread)})
    orgs = [o for o in geo.load("orgs.json")  # the Pakistani organisations around those zones
            if o["type"] == "ngo" and geo.km(o["lat"], o["lng"], 30.4, 70.5) < 1000]

    def dist(o, n):
        return geo.km(o["lat"], o["lng"], n["lat"], n["lng"])

    solo_served, solo_trips = set(), 0
    for o in orgs:
        for n in sorted(needs, key=lambda n: dist(o, n))[:per_org]:
            solo_served.add(n["id"])
            solo_trips += 1

    left = {o["name"]: per_org for o in orgs}
    coord_served = set()
    for n in sorted(needs, key=lambda n: -n["urgency"]):
        free = [o for o in orgs if left[o["name"]] > 0]
        if not free:
            break
        o = min(free, key=lambda o: dist(o, n) * (1 + (per_org - left[o["name"]]) / per_org))
        left[o["name"]] -= 1
        coord_served.add(n["id"])

    def summary(served, trips):
        urgent = [n for n in needs if n["urgency"] >= 4]
        return {"served": len(served), "unserved": n_needs - len(served),
                "duplicate_trips": trips - len(served),
                "urgent_unserved": sum(n["id"] not in served for n in urgent)}

    return {"simulation": True, "needs": n_needs, "orgs": len(orgs), "deliveries_per_org": per_org,
            "uncoordinated": summary(solo_served, solo_trips),
            "coordinated": summary(coord_served, len(coord_served))}
