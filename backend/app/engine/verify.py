"""Independent checks on a need. Each returns {name, pass, detail}; none of them trusts the others."""
from PIL import Image

from . import geo

THRESHOLD = 0.6            # share of applicable checks that must pass
# Above this a person always approves. An amount in a currency not listed always goes to a person.
# ponytail: fixed table of rough equivalents; use live exchange rates for a real deployment
REVIEW_LIMIT = {"PKR": 20_000, "USD": 75, "EUR": 70, "GBP": 60, "ILS": 270, "CNY": 500,
                "BDT": 9_000, "INR": 6_000, "NGN": 110_000, "KES": 9_500, "TRY": 3_000, "PHP": 4_300}
LOCATION_CATEGORIES = {"rescue", "shelter", "food"}
LOCATION_REQUIRED = {"rescue"}  # a rescue call with no known crisis there counts against it


def dhash(path) -> str:
    """64-bit difference hash: survives resizing and recompression, so a re-sent photo matches."""
    px = list(Image.open(path).convert("L").resize((9, 8)).get_flattened_data())
    bits = [px[r * 9 + c] > px[r * 9 + c + 1] for r in range(8) for c in range(8)]
    return f"{sum(b << i for i, b in enumerate(bits)):016x}"


def similar(h1, h2, max_bits=5):
    return bin(int(h1, 16) ^ int(h2, 16)).count("1") <= max_bits


def duplicate_of(c, need_id, kind):
    """Return the id of an earlier need whose photo of this kind matches one of ours, else None.
    Only earlier needs count, so the original is never flagged because of a later copy."""
    mine = [r["phash"] for r in c.execute(
        "SELECT phash FROM media WHERE need_id=? AND kind=? AND phash IS NOT NULL", (need_id, kind))]
    for r in c.execute(
            "SELECT need_id, phash FROM media WHERE need_id<? AND kind=? AND phash IS NOT NULL",
            (need_id, kind)):
        if any(similar(h, r["phash"]) for h in mine):
            return r["need_id"]
    return None


def run(c, need, u) -> dict:
    """need: row dict with lat/lng/phone; u: Understanding. Returns the verification record."""
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    if u.category in LOCATION_CATEGORIES:
        where = geo.crisis_at(need["lat"], need["lng"]) if need["lat"] is not None else None
        if where:
            add("location", True, f"inside a {where}")
        elif u.category in LOCATION_REQUIRED:
            add("location", False, "no declared crisis zone or live disaster alert here")
        # everyday shelter or food needs outside a crisis are neither helped nor hurt by location

    dup = None
    if c.execute("SELECT 1 FROM media WHERE need_id=? AND kind='need' AND phash IS NOT NULL",
                 (need["id"],)).fetchone():
        dup = duplicate_of(c, need["id"], "need")
        add("photo_unique", dup is None,
            "photo not seen before" if dup is None else f"same photo as need #{dup}")

    if need["phone"]:
        other = c.execute(
            "SELECT id FROM needs WHERE phone=? AND category=? AND id!=? "
            "AND status IN ('verified','assigned')",
            (need["phone"], u.category, need["id"])).fetchone()
        add("single_request", other is None,
            "no other open request from this person" if other is None
            else f"already has open need #{other['id']}")

    if u.photo_matches_claim is not None:
        add("photo_matches", u.photo_matches_claim, u.photo_note or "")

    if u.bill_items:
        if u.bill_matches_prescription is not None:
            add("bill_matches_prescription", u.bill_matches_prescription,
                "every billed item is on the prescription" if u.bill_matches_prescription
                else "bill has items that are not on the prescription")
        if u.bill_total is not None:
            total = sum(i.price for i in u.bill_items)
            ok = abs(total - u.bill_total) <= max(10, 0.02 * u.bill_total)
            add("bill_adds_up", ok, f"items sum to {total:g}, bill says {u.bill_total:g}")

    if u.unclear:  # the model says it is not sure: a person decides, whatever the checks say
        return {"score": round(sum(ch["pass"] for ch in checks) / len(checks), 2) if checks else 0,
                "checks": checks, "needs_review": f"AI was not sure: {u.unclear}"}
    if not checks:
        return {"score": 0, "checks": [], "needs_review": "nothing to check automatically"}
    score = round(sum(ch["pass"] for ch in checks) / len(checks), 2)
    review = None
    if dup is not None:
        review = "duplicate photo"
    elif score < THRESHOLD:
        review = "too many checks failed"
    elif u.amount and u.amount > REVIEW_LIMIT.get((u.currency or "").upper(), 0):
        review = f"amount {u.amount:g} {u.currency or '(no currency)'} is above the automatic limit"
    return {"score": score, "checks": checks, "needs_review": review}
