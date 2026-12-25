"""Fills the database with a small, labelled demo set: one example of each case, for a 10 minute demo.

  uv run --env-file .env python -m app.demo            # add to what is there
  uv run --env-file .env python -m app.demo --reset    # start from an empty database

Each request goes through the real verify and allocate code with a canned "understanding",
so statuses, checks, reasons and audit trails are produced by the engine, not typed in here.
Everything is marked scenario='demo' and shows a Demo label on screen. Most pictures in
data/demo are made with AI, two are real photos; each says so on the picture itself (credits in data/README.md).
"""
import os
import sys
import time
from pathlib import Path

from . import store
from .db import db, event, init
from .engine import geo, pipeline, understand as understand_mod
from .engine.understand import Understanding as U

# Enough organisations for every case below; the full list stays in data/orgs.json.
KEEP = {"Alkhidmat Foundation", "Edhi Foundation", "Edhi Foundation (Lahore centre)", "Pakistan Red Crescent Society",
        "Muslim Hands Pakistan", "HANDS Pakistan", "Palestine Red Crescent Society", "UNRWA",
        "Medical Aid for Palestinians", "Australian Red Cross", "Country Fire Authority (Victoria)",
        "Victoria State Emergency Service", "Sudanese Red Crescent Society", "Islamic Relief Sudan",
        "Turkish Red Crescent", "Turkish search and rescue association (AKUT)", "Philippine Coast Guard Auxiliary",
        "Philippine Red Cross (Leyte)", "Ukrainian Red Cross Society"}


def picture(name):
    return store.save((geo.DATA / "demo" / f"{name}.jpg").read_bytes(), "image/jpeg"), "image/jpeg"


def add(u, at, hours, photo=None, reporter=None):
    with db() as c:
        nid = c.execute(
            "INSERT INTO needs (created_at, channel, original_text, lat, lng, status, scenario) "
            "VALUES (?, 'web', ?, ?, ?, 'draft', 'demo')", (time.time(), u.original_text, *at)).lastrowid
        if photo:
            store.attach(c, nid, [picture(photo)])
        if reporter:
            event(c, nid, "person", "reported_by", reporter)
    pipeline.process(nid, lambda *_: u)
    with db() as c:  # it happened some hours ago, not just now
        c.execute("UPDATE needs SET created_at = created_at - ? WHERE id=?", (hours * 3600, nid))
        c.execute("UPDATE events SET at = at - ? WHERE need_id=?", (hours * 3600, nid))
        c.execute("UPDATE assignments SET created_at = created_at - ? WHERE need_id=?", (hours * 3600, nid))
    return nid


def later(nid, minutes, step):
    """Runs one step of a request's story and dates it that many minutes after the request came in."""
    with db() as c:
        last = c.execute("SELECT MAX(id) FROM events").fetchone()[0]
    step()
    with db() as c:
        at = c.execute("SELECT created_at FROM needs WHERE id=?", (nid,)).fetchone()[0] + minutes * 60
        c.execute("UPDATE events SET at=? WHERE id>? AND need_id=?", (at, last, nid))
        c.execute("UPDATE assignments SET created_at=? WHERE need_id=? AND created_at>?", (at, nid, at))
        c.execute("UPDATE assignments SET done_at=? WHERE need_id=? AND status='done'", (at, nid))


def answer(nid, minutes, action, proof=None):
    """The nearest alerted team (or the one that has the job) answers."""
    with db() as c:
        a = c.execute("SELECT id FROM assignments WHERE need_id=? AND status=? ORDER BY cost",
                      (nid, "accepted" if action == "done" else "offered")).fetchone()["id"]
    later(nid, minutes, lambda: pipeline.org_action(a, action, picture(proof) if proof else None))


def need(cat, hazard, text, summary, lang, urgency, people, **kw):
    return U(language=lang, original_text=text, summary_en=summary, category=cat, hazard=hazard, urgency=urgency,
             people_count=people, **kw)


def run():
    understand_mod.check_proof = lambda *_: None  # the demo pictures are not judged by the model
    SEEN = dict(photo_matches_claim=True)
    with db() as c:
        for o in c.execute("SELECT id, name FROM orgs WHERE type!='citizen'").fetchall():
            if o["name"] not in KEEP:
                c.execute("DELETE FROM resources WHERE org_id=?", (o["id"],))
                c.execute("DELETE FROM orgs WHERE id=?", (o["id"],))

    # --- finished, with proof of delivery ---------------------------------------------------
    n = add(need("rescue", "flood", "ساڈا گھر ڈُب گیا اے، اسی پنج بندے چھت تے آں، کشتی بھیجو", "Five people are on a rooftop after their house flooded and need a boat.", "Punjabi", 5, 5,
                 helper_brief="Bring a boat and life jackets for five people on a rooftop.", **SEEN), (31.62, 74.31), 26, "flood_before")
    answer(n, 6, "accept")
    answer(n, 74, "done", "flood_proof")
    n = add(need("food", "conflict", "نحن خمسون شخصا في مدرسة بلا طعام", "Fifty displaced people in a school have no food.", "Arabic", 4, 50,
                 helper_brief="Fifty people in a school; bring food packs and drinking water.", **SEEN), (31.44, 34.39), 22, "school_before")
    answer(n, 9, "accept")
    answer(n, 130, "done", "food_proof")
    n = add(need("shelter", "wildfire", "We lost the house in the fire last night, four of us sleeping in the car", "A family of four lost their house in a bushfire and is sleeping in a car.", "English", 3, 4,
                 helper_brief="Four people; they have a car and can drive to a shelter.", **SEEN), (-37.72, 147.83), 18, "fire_before")
    answer(n, 12, "accept")
    answer(n, 185, "done", "shelter_proof")
    n = add(need("transport", "storm", "Barado ang daan pagkatapos ng bagyo, pito kami at hindi makalakad si Lola", "Seven people need to leave after a typhoon; the grandmother cannot walk.", "Filipino", 4, 7,
                 helper_brief="Seven people, one in a wheelchair; bring a vehicle with space.", **SEEN), (11.20, 124.98), 15, "storm_before")
    answer(n, 8, "accept")
    answer(n, 95, "done", "transport_proof")

    # --- help on the way ----------------------------------------------------------------------
    n = add(need("medical", "conflict", "أصيب ثلاثة أشخاص في القصف في الخرطوم ولا يوجد مستشفى يعمل", "Three people were injured by shelling and no hospital nearby is working.", "Arabic", 5, 3,
                 helper_brief="Three injured people; the nearest hospital is closed.",
                 reviewer_note="No photo was sent, so nothing could be checked automatically."), (15.60, 32.55), 3,
            reporter="Reported by a relative who is somewhere else")
    later(n, 7, lambda: pipeline.review(n, True))  # nothing to check automatically: a person approved it
    answer(n, 15, "accept")
    n = add(need("rescue", "earthquake", "Bina çöktü, içeride iki kişi var, seslerini duyuyoruz", "A building collapsed in an earthquake; two people inside can be heard.", "Turkish", 5, 2,
                 helper_brief="Two people under a collapsed building; bring cutting and lifting tools.", **SEEN), (38.55, 43.30), 2, "quake_before")
    answer(n, 5, "accept")

    # --- open: teams alerted, or nobody there to alert ------------------------------------------
    add(need("food", "flood", "سڑکیں پانی میں ڈوب گئی ہیں، گاؤں میں تین دن سے کھانا نہیں", "A village cut off by flood water has had no food for three days.", "Urdu", 4, 40, access="boat",
             helper_brief="Roads are under water; reach by boat. About 40 people, three days without food.", **SEEN), (24.76, 67.93), 4, "cutoff_before")
    add(need("rescue", "earthquake", "အဆောက်အဦ ပြိုကျပြီး လူနှစ်ယောက် ပိတ်မိနေတယ်", "A building collapsed in an earthquake; two people are trapped.", "Burmese", 5, 2,
             helper_brief="Two people under a collapsed building; aftershocks possible.", **SEEN), (21.95, 96.09), 6, "collapse_before")  # no team in this country

    # --- the engine will not decide alone -------------------------------------------------------
    add(need("shelter", "flood", "ہمارا گھر گر گیا ہے", "A house collapsed; the family needs shelter.", "Urdu", 3, 4,
             reviewer_note="The attached photo was already used in an earlier request.", **SEEN), (31.60, 74.33), 1, "flood_before")
    add(need("medical", "unknown", "میری شوگر کی دوائی ختم ہو گئی ہے، بل کے پیسے بھی چاہییں", "A person with diabetes has run out of medicine.", "Urdu", 3, 1,
             helper_brief="Bring diabetes medicine. Check the need and any prescription in person before handing it over.",
             reviewer_note="Also asked for money for a bill. Money is never given here, only the medicine, in person."), (31.52, 74.35), 0.8)

    # --- fresh, for accepting live --------------------------------------------------------------
    add(need("rescue", "wildfire", "The fire has jumped the road, we can't drive out. Two adults, three kids.", "A family of five is cut off by a bushfire and cannot drive out.", "English", 5, 5,
             helper_brief="Two adults and three children; the road is cut by fire and smoke is heavy.", **SEEN), (-37.50, 147.20), 0.4, "bushfire_before")
    add(need("rescue", "flood", "پانی گھر میں داخل ہو گیا ہے، تین بچے اور دادی ہیں، کشتی بھیجیں", "Water has entered the house; three children and their grandmother need a boat.", "Urdu", 5, 4,
             helper_brief="Three children and an elderly woman upstairs. Bring a boat and blankets.", **SEEN), (31.45, 74.30), 0.2, "street_before")

    # --- one organisation waiting to be checked, one citizen offer, two places marked by people ---
    with db() as c:
        for name, kind, ok, about, stock in [
                ("Ravi Boat Volunteers (demo)", "ngo", 0, "Local boat owners along the Ravi. Made up for the demo.", {"boat": 8, "vehicle": 2}),
                ("Ayesha K. (demo)", "citizen", 0, "", {"shelter": 6})]:
            oid = c.execute("INSERT INTO orgs (name, type, verified, city, country, about, lat, lng) VALUES (?, ?, ?, 'Lahore', 'pk', ?, 31.50, 74.34)",
                            (name, kind, ok, about)).lastrowid
            for k, n in stock.items():
                c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,31.50,74.34)", (oid, k, n))
        for h, lat, lng, place, kind, note, who, ok in [
                (4, 29.10, 70.33, "Rajanpur District, Pakistan", "cut_off", "Road washed away, no phone signal since yesterday.", "onsite", 0),
                (9, 24.75, 67.92, "Thatta District, Pakistan", "flooded", "Villages along the canal are under water.", "organisation", 1)]:
            c.execute("INSERT INTO area_reports (created_at, lat, lng, place, country, kind, note, reporter, confirmed, scenario) "
                      "VALUES (?,?,?,?,'pk',?,?,?,?, 'demo')", (time.time() - h * 3600, lat, lng, place, kind, note, who, ok))


if __name__ == "__main__":
    if "--reset" in sys.argv:
        for f in Path(os.environ.get("DB_PATH", "var/aidnexus.db")).parent.glob(Path(os.environ.get("DB_PATH", "var/aidnexus.db")).name + "*"):
            f.unlink()
    init()
    from .main import seed
    seed()
    with db() as c:
        if c.execute("SELECT 1 FROM needs WHERE scenario='demo' LIMIT 1").fetchone():
            sys.exit("Demo data is already loaded. Use --reset to start again.")
    run()
    with db() as c:
        print("demo requests by status:", dict(c.execute(
            "SELECT status, COUNT(*) FROM needs WHERE scenario='demo' GROUP BY status").fetchall()))
