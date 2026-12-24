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
from .engine.understand import BillItem, Understanding as U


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


def mission(nid):
    with db() as c:
        r = c.execute("SELECT id FROM assignments WHERE need_id=? AND status IN ('offered','accepted') "
                      "ORDER BY id DESC", (nid,)).fetchone()
    return r and r["id"]


def act(nid, *actions):
    for a in actions:
        pipeline.org_action(mission(nid), a, picture(1000 + nid, "proof of delivery") if a == "done" else None)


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
    act(n, "decline")  # the first organisation declines; the engine picks the next one
    add(need("rescue", "My uncle and his family are stuck on the first floor, water is rising. I am with them.", "A family is trapped on the first floor with water rising.", "English", 5, 5,
             helper_brief="Family of five on the first floor; water rising."), (31.45, 74.30), 0.7,
        reporter="Reported by someone with or near the people affected")
    n = add(need("rescue", "我们一家四口被困在屋顶，洪水淹了房子", "A family of four is stranded on a rooftop after flooding.", "Mandarin", 5, 4,
                 helper_brief="Four people on a rooftop; bring a boat."), (30.58, 114.29), 30)
    act(n, "accept", "done")

    # --- conflict and other countries ----------------------------------------------------
    n = add(need("shelter", "بيت أهلي تهدم في خان يونس، ستة أشخاص بلا مأوى", "A family home was destroyed; six people have no shelter.", "Arabic", 4, 6,
                 helper_brief="Six people; shelter and food. Reported by a relative abroad, confirm on arrival."),
            (31.35, 34.30), 5, reporter="Reported by a relative who is somewhere else")
    act(n, "accept")
    add(need("food", "আমাদের এলাকায় তিরিশটি পরিবারের খাবার দরকার", "Thirty families in the area need food.", "Bengali", 3, 30, **PHOTO), (23.80, 90.40), 10, photo=2)
    n = add(need("food", "Tunahitaji chakula kwa watu kumi na wawili", "Twelve people need food.", "Swahili", 3, 12, **PHOTO), (-1.29, 36.82), 70, photo=3)
    act(n, "accept", "done")
    add(need("shelter", "Манай гэр шатсан, гурван хүн байх газаргүй", "A home burned down; three people have nowhere to stay.", "Mongolian", 3, 3, **PHOTO), (47.90, 106.90), 8, photo=4)  # nobody within range

    # --- everyday welfare: medicines and bills -------------------------------------------
    rx = dict(prescription_items=["Metformin", "Insulin"], bill_matches_prescription=True, **PHOTO)
    n = add(need("medical", "میری والدہ کی شوگر کی دوائیں ختم ہو گئی ہیں، بل ساتھ ہے", "A diabetic patient needs a month of medicines; prescription and bill attached.", "Urdu", 3,
                 amount=8500, currency="PKR", bill_items=[BillItem(name="Metformin", price=2500), BillItem(name="Insulin", price=6000)], bill_total=8500, **rx),
            (31.52, 74.35), 6, photo=5)
    pipeline.pledge(n, "Sana (demo donor)", 3000)
    n = add(need("medical", "بچے کے دمے کا انہیلر چاہیے", "A child needs an asthma inhaler and medicine.", "Urdu", 4,
                 amount=4200, currency="PKR", prescription_items=["Salbutamol inhaler", "Montelukast"],
                 bill_items=[BillItem(name="Salbutamol inhaler", price=1800), BillItem(name="Montelukast", price=2400)],
                 bill_total=4200, bill_matches_prescription=True, **PHOTO), (24.87, 67.03), 50, photo=6)
    pipeline.pledge(n, "Omar (demo donor)", 2000)
    pipeline.pledge(n, "Anonymous", 2200)
    act(n, "accept", "done")
    add(need("medical", "دوائی کا بل ہے مدد کریں", "Asks for help with a pharmacy bill.", "Urdu", 2, amount=9950, currency="PKR",
             prescription_items=["Amlodipine"], bill_items=[BillItem(name="Amlodipine", price=950), BillItem(name="Perfume", price=7000)],
             bill_total=9950, bill_matches_prescription=False, photo_matches_claim=True,
             reviewer_note="The bill lists an item that is not on the prescription and the items do not add up to the total."),
        (30.20, 71.47), 1, photo=7)
    add(need("medical", "آپریشن کے لیے پینتالیس ہزار روپے چاہییں", "Needs 45,000 rupees for a surgery.", "Urdu", 4, amount=45000, currency="PKR",
             prescription_items=["Surgery estimate"], bill_items=[BillItem(name="Surgery estimate", price=45000)], bill_total=45000,
             bill_matches_prescription=True, photo_matches_claim=True,
             reviewer_note="Documents are consistent, but the amount is above the automatic limit."), (34.01, 71.55), 2, photo=8)
    add(need("medical", "I need 900 dirhams for my father's heart medicine", "Needs 900 dirhams for heart medicine.", "English", 3, amount=900, currency="AED",
             prescription_items=["Atorvastatin"], bill_items=[BillItem(name="Atorvastatin", price=900)], bill_total=900,
             bill_matches_prescription=True, photo_matches_claim=True), (25.20, 55.27), 3, photo=9)
    add(need("transport", "میرے والد کو ڈائیلاسز کے لیے ہسپتال جانا ہے، گاڑی نہیں", "An elderly patient needs transport to hospital for dialysis.", "Urdu", 4, 2, **PHOTO), (31.47, 74.40), 7, photo=10)
    # hard to reach: the model read "roads are under water", the rule then only considers organisations with a boat
    add(need("food", "سڑکیں پانی میں ڈوب گئی ہیں، گاؤں میں تین دن سے کھانا نہیں", "A village cut off by flood water has had no food for three days.", "Urdu", 4, 40,
             access="boat", helper_brief="Roads are under water; reach by boat. About 40 people, three days without food.", **PHOTO), (24.76, 67.93), 5, photo=13)
    add(need("shelter", "رستہ بند ہے، ہمارے گھر بہہ گئے", "Families whose homes were washed away need shelter; the road is gone.", "Saraiki", 4, 25,
             access="air", **PHOTO), (29.11, 70.34), 3, photo=14)
    add(need("other", "আমার সব কাগজপত্র বন্যায় নষ্ট হয়ে গেছে", "Identity documents were lost in a flood; asks how to replace them.", "Bengali", 1, **PHOTO), (23.75, 90.38), 9, photo=11)  # no resource kind fits

    # --- cases the engine will not decide alone ------------------------------------------
    add(need("rescue", "Estamos presos, a água está subindo, precisamos de um barco", "People say they are trapped by rising water and need a boat.", "Portuguese", 5, 3,
             reviewer_note="Urgent wording, but no flood is known at this location and no photo was sent."), (-15.79, -47.88), 1)
    add(need("shelter", "ہمارا گھر گر گیا ہے", "A house collapsed; the family needs shelter.", "Urdu", 3, 4, photo_matches_claim=True,
             reviewer_note="The attached photo was already used in an earlier request."), (31.60, 74.33), 0.5, photo=1)  # same photo as the first request
    n = add(need("rescue", "ہم پانی میں پھنسے ہیں، کشتی بھیجیں", "People are stranded by water and need a boat.", "Sindhi", 5, 6,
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
        for name, city, lat, lng, kind, cap, ok in [
                ("Ayesha K. (demo)", "Lahore", 31.50, 74.34, "shelter", 6, 1),
                ("Bilal R. (demo)", "Sialkot", 32.49, 74.53, "vehicle", 4, 0),
                ("Chen W. (demo)", "Wuhan", 30.60, 114.30, "boat", 1, 0)]:
            oid = c.execute("INSERT INTO orgs (name, type, verified, city, lat, lng) VALUES (?, 'citizen', ?, ?, ?, ?)",
                            (name, ok, city, lat, lng)).lastrowid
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
            c.execute("UPDATE pledges SET created_at = created_at - ? WHERE need_id=?", (back * 0.8, nid))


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
