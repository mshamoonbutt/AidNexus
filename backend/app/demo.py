"""Fills the database with labelled demo data that covers every state the screens can show.

  uv run --env-file .env python -m app.demo            # add to what is there
  uv run --env-file .env python -m app.demo --reset    # start from an empty database

Each request goes through the real verify and allocate code with a canned "understanding",
so statuses, checks, reasons and audit trails are produced by the engine, not typed in here.
Everything is marked scenario='demo' and shows a Demo label on screen.
"""
import io
import os
import random
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

from . import store
from .db import db, event, init
from .engine import pipeline, understand as understand_mod
from .engine.understand import Understanding as U


def picture(seed, label):
    """A distinct placeholder image per seed, clearly labelled, so nothing looks like a real photo."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (480, 320), (245, 238, 230))
    d = ImageDraw.Draw(img)
    for _ in range(14):
        x, y = rnd.randrange(480), rnd.randrange(320)
        d.rectangle([x, y, x + rnd.randrange(40, 160), y + rnd.randrange(30, 120)],
                    fill=tuple(rnd.randrange(60, 230) for _ in range(3)))
    d.rectangle([0, 130, 480, 190], fill=(43, 42, 51))
    d.text((150, 152), f"DEMO PHOTO - {label}", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    return store.save(buf.getvalue(), "image/jpeg"), "image/jpeg"


AGE = {}  # need id -> hours ago


def add(u, at=None, hours=1.0, photo=None, reporter=None, fail=False):
    with db() as c:
        nid = c.execute(
            "INSERT INTO needs (created_at, channel, original_text, lat, lng, status, scenario) "
            "VALUES (?, 'web', ?, ?, ?, 'draft', 'demo')",
            (time.time(), u.original_text, *(at or (None, None)))).lastrowid
        if photo:
            store.attach(c, nid, [picture(photo, "request")])
        if reporter:
            event(c, nid, "person", "reported_by", reporter)
    def canned(*_):
        if fail:
            raise RuntimeError("503 model overloaded (demo of a failed read)")
        return u
    pipeline.process(nid, canned)
    AGE[nid] = hours
    return nid


def missions(nid, status):
    with db() as c:
        return [r["id"] for r in c.execute("SELECT id FROM assignments WHERE need_id=? AND status=? ORDER BY cost",
                                           (nid, status))]


def act(nid, *actions, who=0):
    """who: which of the alerted teams answers, nearest first."""
    for a in actions:
        found = missions(nid, "accepted" if a == "done" else "offered")
        pipeline.org_action(found[min(who, len(found) - 1) if a != "done" else 0], a,
                            picture(1000 + nid, "proof of delivery") if a == "done" else None)


def need(cat, text, summary, lang, urgency=3, people=1, **kw):
    return U(language=lang, original_text=text, summary_en=summary, category=cat, urgency=urgency,
             people_count=people, **kw)


def run():
    understand_mod.check_proof = lambda *_: None  # placeholder images are not judged by the model
    PHOTO = dict(photo_matches_claim=True)

    # --- floods, rescue and relief -------------------------------------------------------
    n = add(need("rescue", "ساڈا گھر ڈُب گیا اے، اسی پنج بندے چھت تے آں، کشتی بھیجو", "Five people are on a rooftop after their house flooded and need a boat.", "Punjabi", 5, 5,
                 helper_brief="Bring a boat and life jackets for five people on a rooftop.", **PHOTO), (31.62, 74.31), 26, photo=1)
    act(n, "accept", "done")
    n = add(need("rescue", "پانی گھر میں داخل ہو گیا ہے، تین بچے اور دادی ہیں", "Water has entered the house; three children and a grandmother need evacuation.", "Urdu", 5, 4,
                 helper_brief="Three children and an elderly woman. Bring a boat and blankets."), (32.50, 74.55), 3)
    act(n, "accept")
    add(need("food", "ہمارے گاؤں میں چالیس لوگ ہیں، دو دن سے کھانا نہیں", "Forty people in a village have had no food for two days.", "Urdu", 4, 40,
             helper_brief="Forty people; bring food packs and drinking water."), (31.27, 72.31), 2)
    n = add(need("shelter", "میرے والدین کا گھر گر گیا ہے، چھ لوگ کھلے آسمان تلے ہیں", "A house collapsed; six people are without shelter.", "Urdu", 4, 6,
                 helper_brief="Six people including elderly parents need a tent or a room."), (31.00, 74.45), 4)
    act(n, "decline")  # one team says no; the alert stays open for the others
    add(need("rescue", "My uncle and his family are stuck on the first floor, water is rising. I am with them.", "A family is trapped on the first floor with water rising.", "English", 5, 5,
             helper_brief="Family of five on the first floor; water rising."), (31.45, 74.30), 0.7,
        reporter="Reported by someone with or near the people affected")
    n = add(need("rescue", "我们一家四口被困在屋顶，洪水淹了房子", "A family of four is stranded on a rooftop after flooding.", "Mandarin", 5, 4,
                 helper_brief="Four people on a rooftop; bring a boat."), (30.58, 114.29), 30)
    act(n, "accept", "done")

    # --- war, fire, earthquake and storm in other countries -------------------------------
    n = add(need("shelter", "بيت أهلي تهدم في خان يونس، ستة أشخاص بلا مأوى", "A family home was destroyed; six people have no shelter.", "Arabic", 4, 6, hazard="conflict",
                 helper_brief="Six people; shelter and food. Reported by a relative abroad, confirm on arrival."),
            (31.35, 34.30), 5, reporter="Reported by a relative who is somewhere else")
    act(n, "accept")
    add(need("rescue", "في ناس تحت الأنقاض في غزة، نسمع أصواتهم", "People are trapped under rubble and can still be heard.", "Arabic", 5, 4, hazard="conflict",
             helper_brief="People alive under rubble; bring cutting and lifting tools. Shelling reported nearby.", **PHOTO), (31.51, 34.45), 0.4, photo=20)
    n = add(need("food", "نحن خمسون شخصا في مدرسة بلا طعام", "Fifty displaced people in a school have no food.", "Arabic", 4, 50, hazard="conflict"), (31.44, 34.39), 28)
    act(n, "accept", "done", who=1)
    add(need("rescue", "The fire has jumped the road, we can't drive out. Two adults, three kids.", "A family of five is cut off by a bushfire and cannot drive out.", "English", 5, 5, hazard="wildfire",
             helper_brief="Two adults and three children; the road is cut by fire and smoke is heavy.", **PHOTO), (-37.50, 147.20), 0.3, photo=21)
    n = add(need("shelter", "We lost the house in the fire last night, four of us sleeping in the car", "A family of four lost their house in a bushfire and is sleeping in a car.", "English", 3, 4, hazard="wildfire", **PHOTO), (-37.72, 147.83), 14, photo=22)
    act(n, "accept", "done")
    n = add(need("medical", "أصيب ثلاثة أشخاص في القصف في الخرطوم ولا يوجد مستشفى يعمل", "Three people were injured by shelling and no hospital nearby is working.", "Arabic", 5, 3, hazard="conflict",
                 helper_brief="Three injured people; the nearest hospital is closed.", **PHOTO), (15.60, 32.55), 2, photo=23)
    act(n, "accept")
    add(need("transport", "Нам треба виїхати, нас семеро, бабуся не ходить", "Seven people need a way out of the area; the grandmother cannot walk.", "Ukrainian", 4, 7, hazard="conflict",
             helper_brief="Seven people, one cannot walk; bring a vehicle with space to lie down.", **PHOTO), (49.95, 36.60), 1.5, photo=24)
    n = add(need("rescue", "အဆောက်အဦ ပြိုကျပြီး လူနှစ်ယောက် ပိတ်မိနေတယ်", "A building collapsed in the earthquake; two people are trapped.", "Burmese", 5, 2, hazard="earthquake",
                 helper_brief="Two people under a collapsed building; aftershocks possible.", **PHOTO), (21.95, 96.09), 40, photo=25)
    act(n, "accept", "done")
    add(need("shelter", "Evimiz depremde yıkıldı, sekiz kişi dışarıdayız", "Eight people are outside after an earthquake destroyed their home.", "Turkish", 4, 8, hazard="earthquake", **PHOTO), (38.55, 43.30), 6, photo=26)
    n = add(need("rescue", "Nasa bubong kami, tumataas ang tubig pagkatapos ng bagyo", "People are on a roof with water rising after a typhoon.", "Filipino", 5, 6, hazard="storm",
                 helper_brief="Six people on a roof; bring a boat, wind is still strong."), (11.20, 124.98), 9)
    act(n, "accept", "done", who=1)
    add(need("food", "আমাদের এলাকায় তিরিশটি পরিবারের খাবার দরকার", "Thirty families in a flooded area need food.", "Bengali", 3, 30, hazard="flood", **PHOTO), (23.80, 90.40), 10, photo=2)
    add(need("shelter", "Манай гэр шатсан, гурван хүн байх газаргүй", "A home burned down; three people have nowhere to stay.", "Mongolian", 3, 3, hazard="other", **PHOTO), (47.90, 106.90), 8, photo=4)  # nobody within range

    # hard to reach: the model read "roads are under water", the rule then only considers organisations with a boat
    add(need("food", "سڑکیں پانی میں ڈوب گئی ہیں، گاؤں میں تین دن سے کھانا نہیں", "A village cut off by flood water has had no food for three days.", "Urdu", 4, 40,
             access="boat", hazard="flood", helper_brief="Roads are under water; reach by boat. About 40 people, three days without food.", **PHOTO), (24.76, 67.93), 5, photo=13)
    add(need("shelter", "رستہ بند ہے، ہمارے گھر بہہ گئے", "Families whose homes were washed away need shelter; the road is gone.", "Saraiki", 4, 25,
             access="air", hazard="flood", **PHOTO), (29.11, 70.34), 3, photo=14)
    add(need("medical", "مجھے شوگر کی دوائی اور بل کے پیسے چاہییں", "Asks for diabetes medicine and money for a bill.", "Urdu", 2,
             outside_scope="Asks for medicine and money for a bill, not help after a disaster."), (31.52, 74.35), 1)  # outside scope
    add(need("other", "আমার সব কাগজপত্র বন্যায় নষ্ট হয়ে গেছে", "Identity documents were lost in a flood; asks how to replace them.", "Bengali", 1, **PHOTO), (23.75, 90.38), 9, photo=11)  # no resource kind fits

    # --- cases the engine will not decide alone ------------------------------------------
    add(need("rescue", "Estamos presos, a água está subindo, precisamos de um barco", "People say they are trapped by rising water and need a boat.", "Portuguese", 5, 3, hazard="flood",
             reviewer_note="Urgent wording, but no flood is known at this location and no photo was sent."), (-15.79, -47.88), 1)
    add(need("shelter", "ہمارا گھر گر گیا ہے", "A house collapsed; the family needs shelter.", "Urdu", 3, 4, photo_matches_claim=True,
             reviewer_note="The attached photo was already used in an earlier request."), (31.60, 74.33), 0.5, photo=1)  # same photo as the first request
    n = add(need("rescue", "ہم پانی میں پھنسے ہیں، کشتی بھیجیں", "People are stranded by water and need a boat.", "Sindhi", 5, 6, hazard="flood",
                 reviewer_note="No declared zone here; the caller describes a breached canal."), (25.40, 68.37), 12)
    pipeline.review(n, True)   # a person approved it
    n = add(need("food", "send food urgent", "Asks for food.", "English", 2, 1, photo_matches_claim=False, photo_note="The photo is a screenshot of a game.",
                 reviewer_note="The photo does not relate to the request."), (33.68, 73.05), 20, photo=12)
    pipeline.review(n, False)  # a person rejected it
    add(need("food", "نحن بحاجة إلى ماء وطعام", "Asks for water and food.", "Arabic", 3, 4,
             ask_location="أين أنت؟ شارك موقعك أو أخبرنا باسم مدينتك."), None, 0.3)  # no location: waiting for the person
    add(need("other", "(voice note)", "", "?", 1), (31.48, 74.32), 0.2, fail=True)  # the model could not read it

    # --- citizen offers and community-marked areas ---------------------------------------
    with db() as c:
        for name, city, country, lat, lng, kind, cap, ok in [
                ("Ayesha K. (demo)", "Lahore", "pk", 31.50, 74.34, "shelter", 6, 1),
                ("Bilal R. (demo)", "Sialkot", "pk", 32.49, 74.53, "vehicle", 4, 0),
                ("Chen W. (demo)", "Wuhan", "cn", 30.60, 114.30, "boat", 1, 0)]:
            oid = c.execute("INSERT INTO orgs (name, type, verified, city, country, lat, lng) VALUES (?, 'citizen', ?, ?, ?, ?, ?)",
                            (name, ok, city, country, lat, lng)).lastrowid
            c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)", (oid, kind, cap, lat, lng))
        for h, lat, lng, place, kind, note, who, ok in [
                (4, 29.10, 70.33, "Rajanpur District, Pakistan", "cut_off", "Road washed away, no phone signal since yesterday.", "onsite", 0),
                (3, 29.12, 70.36, "Rajanpur District, Pakistan", "cut_off", "My family lives here, I cannot reach them.", "relative", 0),
                (9, 24.75, 67.92, "Thatta District, Pakistan", "flooded", "Villages along the canal are under water.", "organisation", 1),
                (2, 38.62, 43.10, "Van, Turkey", "damaged", "Several buildings down on the east side.", "onsite", 0)]:
            c.execute("INSERT INTO area_reports (created_at, lat, lng, place, kind, note, reporter, confirmed, scenario) "
                      "VALUES (?,?,?,?,?,?,?,?, 'demo')", (time.time() - h * 3600, lat, lng, place, kind, note, who, ok))
        # spread the requests over the last few days instead of "all just now"
        rnd = random.Random(7)
        for nid, hours in AGE.items():
            back = hours * 3600
            c.execute("UPDATE needs SET created_at = created_at - ? WHERE id=?", (back, nid))
            c.execute("UPDATE events SET at = at - ? WHERE need_id=?", (back, nid))
            c.execute("UPDATE assignments SET created_at = created_at - ? WHERE need_id=?", (back, nid))
            c.execute("UPDATE assignments SET done_at = created_at + ? WHERE need_id=? AND status='done'",
                      (rnd.randrange(35, 240) * 60, nid))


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
