"""The loop: understand -> verify -> alert everyone eligible -> first to accept -> close."""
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
    area, country = geo.place(need["lat"], need["lng"])
    with db() as c:
        c.execute(
            "UPDATE needs SET category=?, summary_en=?, original_text=?, language=?, people_count=?, "
            "urgency=?, lat=?, lng=?, district=?, country=? WHERE id=?",
            (u.category, u.summary_en, u.original_text, u.language, u.people_count, u.urgency,
             need["lat"], need["lng"],
             area, country, need_id))
        event(c, need_id, "ai", "understood", u.model_dump_json(exclude={"original_text"}))
        v = verify.run(c, need, u)
        v["reviewer_note"], v["helper_brief"] = u.reviewer_note, u.helper_brief  # AI advice, shown to staff
        v["hard_to_reach"] = allocate.hard_to_reach(need, u.access, c.execute(
            "SELECT lat, lng, kind FROM area_reports").fetchall())
        zone = geo.crisis_at(need["lat"], need["lng"])
        v["hazard"] = zone[0] if u.hazard == "unknown" and zone else u.hazard
        v["reach"] = allocate.reach(v["hazard"], u.access)
        if v["hard_to_reach"]:
            event(c, need_id, "engine", "hard_to_reach", v["hard_to_reach"])
        c.execute("UPDATE needs SET verification=? WHERE id=?", (json.dumps(v), need_id))
        if v["needs_review"]:
            set_status(c, need_id, "flagged", "engine", v["needs_review"])
        else:
            set_status(c, need_id, "verified", "engine", f"score {v['score']}")


def try_allocate(need_id):
    """Alert every eligible organisation at once. The first to accept gets the need (see _accept).
    Safe to call again: only organisations that have no open alert and did not decline are added."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        need = get_need(c, need_id)
        if need["status"] != "verified":
            return
        kind, units = allocate.requirement(need)
        if kind is None:
            return _unserved(c, need_id, "no resource type for this category")
        resources = [dict(r) for r in c.execute(
            "SELECT r.*, o.name AS org_name, o.phone AS org_phone FROM resources r "
            "JOIN orgs o ON o.id = r.org_id WHERE r.kind=? AND r.active=1 AND o.verified=1 AND r.org_id "
            "NOT IN (SELECT org_id FROM assignments WHERE need_id=? AND status IN ('declined','offered')) "
            # only organisations of the same country; with either unknown, distance alone decides
            "AND (? IS NULL OR o.country IS NULL OR o.country=?)",
            (kind, need_id, need["country"], need["country"]))]
        blocked, reach = need["verification"].get("hard_to_reach"), need["verification"]["reach"]
        blocked = blocked if kind != reach else None
        if blocked:  # only organisations that can get through are considered
            able = {b["org_id"] for b in c.execute(
                "SELECT org_id FROM resources WHERE kind=? AND active=1 AND capacity > capacity_used", (reach,))}
            resources = [r for r in resources if r["org_id"] in able]
        told = allocate.eligible(need, resources, units)
        way = reach.replace("_", " ")
        for r, d, reason in told:
            if blocked:
                reason += f". Hard to reach ({blocked}): only teams with a free {way} were alerted"
            c.execute(
                "INSERT INTO assignments (need_id, resource_id, org_id, units, cost, reason, status, "
                "created_at) VALUES (?,?,?,?,?,?, 'offered', ?)",
                (need_id, r["id"], r["org_id"], units, d, reason, time.time()))
        if told:
            event(c, need_id, "engine", "alerted", f"{len(told)} at the same time: " + ", ".join(
                f"{r['org_name']} ({d:.0f} km)" for r, d, _ in told))
        elif _offers(c, need_id):
            pass
        elif c.execute("SELECT 1 FROM assignments WHERE need_id=? AND status='declined'", (need_id,)).fetchone():
            _unserved(c, need_id, "every team that could go has declined. Needs the authority")
        else:
            _unserved(c, need_id, f"no {kind.replace('_', ' ')} with room for {units} in this country within {allocate.MAX_KM} km" + (
                f" at an organisation with a {way} ({blocked}). Needs the authority: "
                "air drop or stock placed nearby." if blocked else ""))
    for r, d, _ in told:  # area only: the exact place goes to the one team that accepts
        notify(r["org_phone"],
               f"AidNexus alert #{need_id}: {need['summary_en']} ({need['people_count']} people, "
               f"urgency {need['urgency']}/5, {need['district']}, {d:.0f} km from you)\n"
               + (f"Hard to reach: {blocked}. Bring a {way}.\n" if blocked else "") +
               f"The first team to accept gets it. Reply OK {need_id} to accept, NO {need_id} to decline.")


def _offers(c, need_id):
    return c.execute("SELECT a.*, o.name, o.phone FROM assignments a JOIN orgs o ON o.id=a.org_id "
                     "WHERE a.need_id=? AND a.status='offered'", (need_id,)).fetchall()


def _unserved(c, need_id, why):
    last = c.execute("SELECT type, detail FROM events WHERE need_id=? ORDER BY id DESC LIMIT 1", (need_id,)).fetchone()
    if not last or (last["type"], last["detail"]) != ("unserved", why):  # do not repeat it at every retry
        event(c, need_id, "engine", "unserved", why)


def retry_waiting():
    """Stock was freed or added: alert it about needs nobody has taken yet."""
    with db() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM needs WHERE status='verified' ORDER BY urgency DESC, id")]
    for i in ids:
        try_allocate(i)


def _free(c, a):
    c.execute("UPDATE resources SET capacity_used = MAX(0, capacity_used - ?) WHERE id=?", (a["units"], a["resource_id"]))


def _close_short(c, resource_id, name):
    """Close this stock's open alerts that it no longer covers. Returns the needs affected."""
    short = c.execute("SELECT a.id, a.need_id FROM assignments a JOIN resources r ON r.id=a.resource_id WHERE "
                      "a.resource_id=? AND a.status='offered' AND r.capacity - r.capacity_used < a.units",
                      (resource_id,)).fetchall()
    for s in short:
        c.execute("UPDATE assignments SET status='closed' WHERE id=?", (s["id"],))
        event(c, s["need_id"], "engine", "alert_closed", f"{name} no longer has enough free stock")
    return [s["need_id"] for s in short]


def set_stock(org_id, kind, capacity) -> str | None:
    """An organisation sets how much of something it has in total; 0 takes it off its list.
    Returns a message when that is not possible."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        o = c.execute("SELECT * FROM orgs WHERE id=?", (org_id,)).fetchone()
        r = c.execute("SELECT * FROM resources WHERE org_id=? AND kind=?", (org_id, kind)).fetchone()
        if r and capacity < r["capacity_used"]:
            return f"{r['capacity_used']} are out on missions, so the total cannot be lower than that."
        if r:
            c.execute("UPDATE resources SET capacity=?, active=? WHERE id=?", (capacity, int(capacity > 0), r["id"]))
            _close_short(c, r["id"], o["name"])
        elif capacity:
            c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)",
                      (org_id, kind, capacity, o["lat"], o["lng"]))
    retry_waiting()


def _accept(assignment_id) -> str:
    """First come, first served. The write lock is taken before anything is read, so two teams
    accepting in the same instant are handled one after the other and only one can win."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        a = c.execute("SELECT a.*, o.name FROM assignments a JOIN orgs o ON o.id=a.org_id WHERE a.id=?",
                      (assignment_id,)).fetchone()
        nid = a["need_id"]
        need = get_need(c, nid)
        if a["status"] == "accepted":
            return f"Mission #{nid} is already yours."
        if a["status"] != "offered" or need["status"] != "verified":
            return f"Mission #{nid} was already taken by another team. No action needed."
        took = c.execute("UPDATE resources SET capacity_used = capacity_used + ? WHERE id=? AND "
                         "capacity - capacity_used >= ?", (a["units"], a["resource_id"], a["units"])).rowcount
        if not took:
            return f"You no longer have enough free stock for mission #{nid}."
        c.execute("UPDATE assignments SET status='accepted' WHERE id=?", (assignment_id,))
        others = _offers(c, nid)
        c.execute("UPDATE assignments SET status='closed' WHERE need_id=? AND status='offered'", (nid,))
        set_status(c, nid, "assigned", "org", f"{a['name']} accepted first ({a['reason']})")
        if others:
            event(c, nid, "engine", "alerts_closed", f"closed for {len(others)} other "
                  f"{'team' if len(others) == 1 else 'teams'}, nobody else goes")
        short = _close_short(c, a["resource_id"], a["name"])
        phrase = c.execute("SELECT detail FROM events WHERE need_id=? AND type='understood' "
                           "ORDER BY id DESC LIMIT 1", (nid,)).fetchone()
    local = json.loads(phrase["detail"]).get("help_coming", "") if phrase else ""
    for o in others:
        notify(o["phone"], f"Mission #{nid} was taken by another team. No action needed.")
    notify(need["phone"], f"{local}\nHelp is on the way: {a['name']}. Reference #{nid}.".strip(), need["channel"])
    for i in short:
        try_allocate(i)  # records it as unserved if that was the last team
    return (f"Mission #{nid} is yours. The alert is closed for everyone else.\n"
            f"https://maps.google.com/?q={need['lat']},{need['lng']}\nReply DONE {nid} with a photo when delivered.")


def org_assignment(c, org_id, action, need_id=None):
    """The alert or mission an organisation means when it answers by message."""
    status = {"accept": "('offered')", "done": "('accepted')"}.get(action, "('offered','accepted')")
    return c.execute(f"SELECT * FROM assignments WHERE org_id=? AND status IN {status} AND (? IS NULL OR "
                     "need_id=?) ORDER BY id DESC", (org_id, need_id, need_id)).fetchall()


def org_action(assignment_id, action, proof=None) -> str:
    """action: accept | decline | done. proof: (path, mime) required for done. Returns a message."""
    seen = None
    with db() as c:
        a = c.execute("SELECT a.status, n.id AS need_id, n.summary_en, n.category FROM assignments a JOIN needs n "
                      "ON n.id=a.need_id WHERE a.id=?", (assignment_id,)).fetchone()
    if a is None:
        return "No open mission."
    if action == "accept":
        return _accept(assignment_id)
    if action == "done":
        if a["status"] != "accepted":
            return "Accept the mission first."
        if proof is None:
            return "Send DONE together with a photo as proof of delivery."
        seen = understand_mod.check_proof(a["summary_en"], a["category"], proof)  # model call outside the transaction
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        a = c.execute("SELECT a.*, r.kind, o.name FROM assignments a JOIN resources r ON r.id=a.resource_id "
                      "JOIN orgs o ON o.id=a.org_id WHERE a.id=?", (assignment_id,)).fetchone()
        if a["status"] not in ("offered", "accepted"):
            return "No open mission."
        nid = a["need_id"]
        if action == "decline":
            c.execute("UPDATE assignments SET status='declined' WHERE id=?", (assignment_id,))
            if a["status"] == "accepted":  # they had taken it: everyone else is alerted again
                _free(c, a)
                set_status(c, nid, "verified", "org", f"{a['name']} can no longer go, alerting the others again")
            else:
                event(c, nid, "org", "declined", a["name"])
        elif action == "done":
            if a["status"] != "accepted":
                return "No open mission."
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
                _free(c, a)
            set_status(c, nid, "delivered", "org", "proof of delivery received")
        else:
            return "Reply OK, NO or DONE."
    retry_waiting()
    return f"Mission #{nid} closed. Thank you." if action == "done" else f"Mission #{nid} declined."


def review(need_id, approve: bool) -> bool:
    with db() as c:
        need = get_need(c, need_id)
        if not need or need["status"] != "flagged":
            return False
        # flagged over a reused proof photo: a team already has it, so it goes back to that team
        a = c.execute("SELECT * FROM assignments WHERE need_id=? AND status='accepted'", (need_id,)).fetchone()
        set_status(c, need_id, ("assigned" if a else "verified") if approve else "rejected", "human", "manual review")
        if a and not approve:
            c.execute("UPDATE assignments SET status='closed' WHERE id=?", (a["id"],))
            _free(c, a)
    try_allocate(need_id)
    return True
