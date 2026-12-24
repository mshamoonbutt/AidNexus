"""The loop: understand -> verify -> allocate -> dispatch -> close."""
import json
import threading
import time

from ..db import db, event, need as get_need, set_status
from . import allocate, geo, understand as understand_mod, verify

notify = lambda phone, text, channel="whatsapp": None  # replaced by the messaging channel at startup
_lock = threading.Lock()  # ponytail: one need processed at a time; per-need locks if throughput matters


def process(need_id, understand_fn=None):
    """Understand and verify a need, then try to allocate it. Safe to call again for the same need
    (for example once a missing location arrives)."""
    with _lock:
        _process(need_id, understand_fn)
    try_allocate(need_id)


def _process(need_id, understand_fn):
    with db() as c:
        need = get_need(c, need_id)
        if need["status"] not in ("draft", "new"):
            return
        if need["status"] == "draft":
            set_status(c, need_id, "new", "engine", f"received via {need['channel']}")
        media = [(r["path"], r["mime"]) for r in c.execute(
            "SELECT path, mime FROM media WHERE need_id=? AND kind='need'", (need_id,))]
    try:  # model call happens outside the transaction
        u = (understand_fn or understand_mod.understand)(need["original_text"], media)
    except Exception as e:  # stays 'new' and visible for a human to handle
        with db() as c:
            event(c, need_id, "engine", "understand_failed", str(e)[:300])
        return
    if need["lat"] is None:  # no pin: use the place the person named
        spot = geo.locate(u.place_name) if u.place_name else None
        if spot is None:
            with db() as c:
                c.execute("UPDATE needs SET summary_en=?, language=?, category=?, urgency=? WHERE id=?",
                          (u.summary_en, u.language, u.category, u.urgency, need_id))
                event(c, need_id, "engine", "needs_location", u.ask_location)
            notify(need["phone"], u.ask_location, need["channel"])
            return
        need["lat"], need["lng"] = spot
    with db() as c:
        c.execute(
            "UPDATE needs SET category=?, summary_en=?, original_text=?, language=?, people_count=?, "
            "urgency=?, amount=?, currency=?, lat=?, lng=?, district=? WHERE id=?",
            (u.category, u.summary_en, u.original_text, u.language, u.people_count, u.urgency,
             u.amount, (u.currency or "").upper() or None, need["lat"], need["lng"],
             geo.district(need["lat"], need["lng"]), need_id))
        event(c, need_id, "ai", "understood", u.model_dump_json(exclude={"original_text"}))
        v = verify.run(c, need, u)
        v["reviewer_note"], v["helper_brief"] = u.reviewer_note, u.helper_brief  # AI advice, shown to staff
        v["hard_to_reach"] = allocate.hard_to_reach(need, u.access, c.execute(
            "SELECT lat, lng, kind FROM area_reports").fetchall())
        if v["hard_to_reach"]:
            event(c, need_id, "engine", "hard_to_reach", v["hard_to_reach"])
        c.execute("UPDATE needs SET verification=? WHERE id=?", (json.dumps(v), need_id))
        if v["needs_review"]:
            set_status(c, need_id, "flagged", "engine", v["needs_review"])
        else:
            set_status(c, need_id, "verified", "engine", f"score {v['score']}")


def try_allocate(need_id):
    with db() as c:
        need = get_need(c, need_id)
        if need["status"] != "verified":
            return
        kind, units = allocate.requirement(need)
        if kind is None:
            return event(c, need_id, "engine", "unserved", "no resource type for this category")
        if kind == "pharmacy":
            pledged = c.execute("SELECT COALESCE(SUM(amount),0) FROM pledges WHERE need_id=?",
                                (need_id,)).fetchone()[0]
            if pledged < need["amount"]:
                return  # waits on the feed until funded
        resources = [dict(r) for r in c.execute(
            "SELECT r.*, o.name AS org_name, o.phone AS org_phone FROM resources r "
            "JOIN orgs o ON o.id = r.org_id WHERE r.kind=? AND r.active=1 AND r.id NOT IN "
            "(SELECT resource_id FROM assignments WHERE need_id=? AND status='declined')",
            (kind, need_id))]
        blocked = (need["verification"] or {}).get("hard_to_reach") if kind not in ("boat", "pharmacy") else None
        if blocked:  # only organisations that can cross water are considered
            boats = {b["org_id"] for b in c.execute(
                "SELECT org_id FROM resources WHERE kind='boat' AND active=1 AND capacity > capacity_used")}
            resources = [r for r in resources if r["org_id"] in boats]
        picked = allocate.pick(need, resources, units)
        if picked is None:
            return event(c, need_id, "engine", "unserved",
                         f"no {kind} with room for {units} within {allocate.MAX_KM} km" + (
                             f" at an organisation with a boat ({blocked}). Needs the authority: "
                             "air drop or stock placed nearby." if blocked else ""))
        r, cost, reason = picked
        if blocked:
            reason += f". Hard to reach ({blocked}): only organisations with a free boat were considered"
        c.execute(
            "INSERT INTO assignments (need_id, resource_id, org_id, units, cost, reason, status, "
            "created_at) VALUES (?,?,?,?,?,?, 'offered', ?)",
            (need_id, r["id"], r["org_id"], units, cost, reason, time.time()))
        c.execute("UPDATE resources SET capacity_used = capacity_used + ? WHERE id=?",
                  (units, r["id"]))
        set_status(c, need_id, "assigned", "engine", reason)
        phrase = c.execute("SELECT detail FROM events WHERE need_id=? AND type='understood' "
                           "ORDER BY id DESC LIMIT 1", (need_id,)).fetchone()
    local = json.loads(phrase["detail"]).get("help_coming", "") if phrase else ""
    notify(r["org_phone"],
           f"AidNexus mission #{need_id}: {need['summary_en']} ({need['people_count']} people, "
           f"urgency {need['urgency']}/5)\nhttps://maps.google.com/?q={need['lat']},{need['lng']}\n"
           + (f"Hard to reach: {blocked}. Go by boat.\n" if blocked else "") +
           "Reply OK to accept, NO to decline, DONE with a photo when delivered.")
    notify(need["phone"], f"{local}\nHelp is on the way: {r['org_name']}. Reference #{need_id}.".strip(),
           need["channel"])


def open_assignment(c, org_id):
    return c.execute("SELECT * FROM assignments WHERE org_id=? AND status IN ('offered','accepted') "
                     "ORDER BY id DESC LIMIT 1", (org_id,)).fetchone()


def org_action(assignment_id, action, proof=None) -> str:
    """action: accept | decline | done. proof: (path, mime) required for done. Returns a message."""
    seen = None
    if action == "done" and proof is not None:  # model call outside the transaction
        with db() as c:
            n = c.execute("SELECT n.summary_en, n.category FROM assignments a JOIN needs n "
                          "ON n.id=a.need_id WHERE a.id=?", (assignment_id,)).fetchone()
        seen = n and understand_mod.check_proof(n["summary_en"], n["category"], proof)
    with db() as c:
        a = c.execute("SELECT a.*, r.kind FROM assignments a JOIN resources r ON r.id=a.resource_id "
                      "WHERE a.id=?", (assignment_id,)).fetchone()
        if a is None or a["status"] not in ("offered", "accepted"):
            return "No open mission."
        nid = a["need_id"]
        if action == "accept":
            c.execute("UPDATE assignments SET status='accepted' WHERE id=?", (assignment_id,))
            event(c, nid, "org", "accepted", "")
            return f"Mission #{nid} accepted."
        if action == "decline":
            c.execute("UPDATE assignments SET status='declined' WHERE id=?", (assignment_id,))
            c.execute("UPDATE resources SET capacity_used = capacity_used - ? WHERE id=?",
                      (a["units"], a["resource_id"]))
            set_status(c, nid, "verified", "org", "declined, re-allocating")
        elif action == "done":
            if proof is None:
                return "Send DONE together with a photo as proof of delivery."
            if seen is not None and not seen.shows_delivery:
                # ponytail: no staff override for a wrongly refused photo; add one if it happens in use
                event(c, nid, "ai", "proof_refused", seen.note[:300])
                return f"This photo does not look like the delivery ({seen.note}) Send a clearer one."
            if seen is not None:
                event(c, nid, "ai", "proof_checked", seen.note[:300])
            c.execute("INSERT INTO media (need_id, path, kind, mime, phash) VALUES (?,?,'proof',?,?)",
                      (nid, proof[0], proof[1], verify.dhash(proof[0])))
            dup = verify.duplicate_of(c, nid, "proof")
            if dup is not None:
                set_status(c, nid, "flagged", "engine", f"proof photo reused from need #{dup}")
                return "This proof photo was already used. Sent for review."
            c.execute("UPDATE assignments SET status='done', done_at=? WHERE id=?",
                      (time.time(), assignment_id))
            if a["kind"] in allocate.REUSABLE:
                c.execute("UPDATE resources SET capacity_used = capacity_used - ? WHERE id=?",
                          (a["units"], a["resource_id"]))
            set_status(c, nid, "delivered", "org", "proof of delivery received")
            return f"Mission #{nid} closed. Thank you."
        else:
            return "Reply OK, NO or DONE."
    try_allocate(nid)  # only reached after a decline
    return f"Mission #{nid} declined."


def pledge(need_id, donor_name, amount) -> bool:
    with db() as c:
        need = get_need(c, need_id)
        if not need or need["status"] != "verified" or not need["amount"]:
            return False
        c.execute("INSERT INTO pledges (need_id, donor_name, amount, mock, created_at) "
                  "VALUES (?,?,?,1,?)", (need_id, donor_name, amount, time.time()))
        event(c, need_id, "donor", "pledged", f"{need['currency'] or ''} {amount:g} (mock, payable to the vendor)".strip())
    try_allocate(need_id)
    return True


def review(need_id, approve: bool) -> bool:
    with db() as c:
        need = get_need(c, need_id)
        if not need or need["status"] != "flagged":
            return False
        set_status(c, need_id, "verified" if approve else "rejected", "human", "manual review")
    try_allocate(need_id)
    return True
