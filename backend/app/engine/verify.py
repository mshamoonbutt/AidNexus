"""Independent checks on a need. Each returns {name, pass, detail}; none of them trusts the others."""
from PIL import Image

from . import geo

THRESHOLD = 0.6            # share of applicable checks that must pass
LOCATION_CATEGORIES = {"rescue", "shelter", "food"}
# Evidence that contradicts the request: one of these is enough for a person to look, however many
# other checks pass. A real location must not outvote a photo of something else.
MUST_PASS = {"photo_matches": "photo does not match the request"}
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
            add("location", True, f"inside a {where[1]}")
        elif u.category in LOCATION_REQUIRED:
            add("location", False, "no reported crisis area or live disaster alert here")
        # shelter or food needs outside a known crisis are neither helped nor hurt by location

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

    if u.outside_scope:  # money and bills are not handled here, only help in person; a person confirms, not the model
        return {"score": 0, "checks": checks, "needs_review": f"outside disaster relief: {u.outside_scope}"}
    if u.unclear:  # the model says it is not sure: a person decides, whatever the checks say
        return {"score": round(sum(ch["pass"] for ch in checks) / len(checks), 2) if checks else 0,
                "checks": checks, "needs_review": f"AI was not sure: {u.unclear}"}
    if not checks:
        return {"score": 0, "checks": [], "needs_review": "nothing to check automatically"}
    score = round(sum(ch["pass"] for ch in checks) / len(checks), 2)
    review = None
    wrong = [MUST_PASS[ch["name"]] for ch in checks if ch["name"] in MUST_PASS and not ch["pass"]]
    if dup is not None:
        review = "duplicate photo"
    elif wrong:
        review = "; ".join(wrong)
    elif score < THRESHOLD:
        review = "too many checks failed"
    return {"score": score, "checks": checks, "needs_review": review}
