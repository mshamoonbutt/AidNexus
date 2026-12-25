import hashlib
import json
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from fastapi import (BackgroundTasks, Depends, FastAPI, Form, Header, HTTPException, Request,
                     Response, UploadFile)
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated, Literal
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from . import forecast, i18n, scenario, store, whatsapp
from .db import db, init
from .engine import geo, pipeline, understand as understand_mod


@asynccontextmanager
async def lifespan(_):
    init()
    seed()
    pipeline.notify = whatsapp.send
    yield


app = FastAPI(title="AidNexus", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.environ.get("WEB_ORIGIN", "").split(","),
                   allow_methods=["*"], allow_headers=["*"])


def seed():
    with db() as c:
        if c.execute("SELECT 1 FROM orgs LIMIT 1").fetchone():
            return
        for o in geo.load("orgs.json"):
            oid = c.execute("INSERT INTO orgs (name, type, city, country, lat, lng) VALUES (?,?,?,?,?,?)",
                            (o["name"], o["type"], o["city"], o["country"], o["lat"], o["lng"])).lastrowid
            for r in o["resources"]:
                c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)",
                          (oid, r["kind"], r["capacity"], o["lat"], o["lng"]))


def staff(x_admin_key: str = Header(default="")):
    """Authority and org surfaces. ponytail: one shared demo key; real per-user auth before a pilot."""
    if not is_staff(x_admin_key):
        raise HTTPException(401, "admin key required")


def is_staff(key):
    want = os.environ.get("ADMIN_KEY")
    return bool(want) and secrets.compare_digest(key.encode(), want.encode())


def hashed(key):  # keys are long and random, so a plain hash is enough; the key itself is never stored
    return hashlib.sha256(key.encode()).hexdigest()


def own_org(c, key):
    """The organisation a private organisation key belongs to, or None."""
    r = c.execute("SELECT id FROM orgs WHERE key_hash=?", (hashed(key),)).fetchone() if key else None
    return r and r["id"]


def org_access(org_id: int, x_admin_key: str = Header(default=""), x_org_key: str = Header(default="")):
    """An organisation manages itself and nobody else; staff can open any (demo sign-in)."""
    with db() as c:
        if not is_staff(x_admin_key) and own_org(c, x_org_key) != org_id:
            raise HTTPException(401, "organisation key required")


def assignment_access(assignment_id: int, x_admin_key: str = Header(default=""), x_org_key: str = Header(default="")):
    with db() as c:
        a = c.execute("SELECT org_id FROM assignments WHERE id=?", (assignment_id,)).fetchone()
    org_access(a["org_id"] if a else -1, x_admin_key, x_org_key)


async def read_uploads(files):
    if len(files) > store.MAX_FILES:
        raise HTTPException(400, f"at most {store.MAX_FILES} files")
    saved = []
    for f in files:
        mime = f.content_type or ""
        data = await f.read(store.MAX_BYTES + 1)
        if not store.allowed(mime) or len(data) > store.MAX_BYTES:
            raise HTTPException(400, "only images and audio up to 10 MB")
        saved.append((store.save(data, mime), mime.split(";")[0].strip()))
    return saved


# ---- reads -------------------------------------------------------------------------------

NEED_SQL = """
SELECT n.*, a.id AS assignment_id, a.reason, a.status AS assignment_status, o.name AS org_name,
  (SELECT COUNT(*) FROM assignments WHERE need_id=n.id AND status='offered') AS alerted,
  (SELECT id FROM media WHERE need_id=n.id AND kind='proof' ORDER BY id DESC LIMIT 1) AS proof_id,
  (SELECT id FROM media WHERE need_id=n.id AND kind='need' AND mime LIKE 'image/%' ORDER BY id LIMIT 1) AS photo_id
FROM needs n
LEFT JOIN assignments a ON a.id = (SELECT MAX(id) FROM assignments WHERE need_id=n.id
                                   AND status IN ('accepted','done'))
LEFT JOIN orgs o ON o.id = a.org_id
WHERE n.status != 'draft' ORDER BY n.created_at DESC LIMIT 500"""

REPORTERS = {"self": "", "onsite": "Reported by someone with or near the people affected",
             "relative": "Reported by a relative who is somewhere else"}

PUBLIC = ("id", "created_at", "category", "summary_en", "district", "country", "urgency", "people_count",
          "alerted", "status", "org_name", "reason", "proof_id")


def needs_rows():
    with db() as c:
        rows = [dict(r) for r in c.execute(NEED_SQL)]
    for r in rows:
        r["verification"] = json.loads(r["verification"]) if r["verification"] else None
    return rows


@app.get("/api/public/needs")
def public_needs():
    """The feed. No phone, no coordinates, no transcript, no check details: district level only."""
    out = []
    for r in needs_rows():
        if r["status"] in ("new", "flagged", "rejected"):
            continue  # unverified requests are never published
        v = r["verification"] or {}
        out.append({**{k: r[k] for k in PUBLIC}, "score": v.get("score"), "demo": bool(r["scenario"]),
                    "hard_to_reach": bool(v.get("hard_to_reach")), "hazard": v.get("hazard"),
                    # about 11 km: enough for a public map, not enough to find a household
                    "area_lat": None if r["lat"] is None else round(r["lat"], 1),
                    "area_lng": None if r["lng"] is None else round(r["lng"], 1),
                    "checks": [{"name": ch["name"], "pass": ch["pass"]} for ch in v.get("checks", [])]})
    return out


@app.get("/api/needs", dependencies=[Depends(staff)])
def all_needs():
    return [{k: v for k, v in r.items() if k not in ("phone", "track")} for r in needs_rows()]


@app.get("/api/needs/{need_id}/events", dependencies=[Depends(staff)])
def need_events(need_id: int):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM events WHERE need_id=? ORDER BY id",
                                           (need_id,))]


@app.get("/api/orgs")
def orgs(x_admin_key: str = Header(default=""), x_org_key: str = Header(default="")):
    """Directory with live capacity and a track record computed from closed missions. A newly
    registered organisation is visible to itself and to staff only, until staff have checked it."""
    with db() as c:
        mine = own_org(c, x_org_key) or 0
        out = [dict(r) for r in c.execute(
            "SELECT o.id, o.name, o.type, o.city, o.country, o.about, o.lat, o.lng, o.verified, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='done') AS delivered, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='declined') AS declined, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='offered') AS alerts, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='accepted') "
            "AS open, (SELECT ROUND(AVG(done_at-created_at)/60) FROM assignments WHERE org_id=o.id "
            "AND status='done') AS avg_minutes FROM orgs o WHERE o.verified=1 OR o.type='citizen' OR ? OR o.id=? "
            "ORDER BY o.name", (is_staff(x_admin_key), mine))]
        res = [dict(r) for r in c.execute(
            "SELECT id, org_id, kind, capacity, capacity_used FROM resources WHERE active=1")]
    for o in out:
        o["resources"] = [r for r in res if r["org_id"] == o["id"]]
    return out


@app.get("/api/orgs/{org_id}/missions", dependencies=[Depends(org_access)])
def missions(org_id: int):
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT a.id, a.status, a.reason, a.units, a.created_at, n.id AS need_id, n.summary_en, "
            "json_extract(n.verification, '$.hazard') AS hazard, n.category, n.urgency, n.people_count, n.lat, n.lng, n.district, "
            "json_extract(n.verification, '$.helper_brief') AS brief FROM assignments a "
            "JOIN needs n ON n.id=a.need_id WHERE a.org_id=? ORDER BY a.status='accepted' DESC, "
            "a.status='offered' DESC, a.id DESC", (org_id,))]
    for r in rows:
        if r["status"] not in ("accepted", "done"):  # many teams are alerted; only the one that goes gets the pin
            r["lat"] = r["lng"] = None
    return rows


@app.get("/api/brief", dependencies=[Depends(staff)])
def brief(country: str = ""):
    """AI situation summary of open requests for the authority map. It informs; staff decide."""
    rows = [r for r in needs_rows() if r["status"] not in ("delivered", "rejected")
            and country in ("", r["country"])][:60]
    if not rows:
        return {"headline": "No open requests.", "priorities": []}
    try:
        return understand_mod.situation([
            f"#{r['id']} | {r['status']} | {r['category']} | urgency {r['urgency']} | "
            f"{r['people_count']} people | {r['district']} | {r['summary_en']}"
            + (" | HARD TO REACH: " + r["verification"]["hard_to_reach"]
               if (r["verification"] or {}).get("hard_to_reach") else "") for r in rows]).model_dump()
    except Exception as e:
        raise HTTPException(503, f"summary unavailable: {str(e)[:120]}")


class TranslateIn(BaseModel):
    lang: Annotated[str, StringConstraints(pattern=r"^[A-Za-z][A-Za-z ()-]{1,39}$")]  # a language name, not a prompt
    texts: list[Annotated[str, StringConstraints(max_length=400)]] = Field(max_length=400)


@app.get("/api/translations/{lang}")
def translations(lang: str):
    """The saved wording of the app itself: instant, no model involved."""
    return i18n.saved().get(lang, {})


@app.post("/api/translate")
def translate(body: TranslateIn):
    """Screen text in any language, by the model, remembered so each string is translated once.
    A string that cannot be translated comes back as null: the page keeps the English and asks again.
    ponytail: public and not rate limited; put it behind a limit before a real deployment."""
    with db() as c:
        known = dict(c.execute("SELECT src, dst FROM translations WHERE lang=?", (body.lang,)).fetchall())
    known.update(i18n.saved().get(body.lang, {}))  # fixed wording, saved and hand-checked, wins
    todo = [t for t in dict.fromkeys(body.texts) if t not in known]
    parts = [todo[i:i + 25] for i in range(0, len(todo), 25)]

    def one(part):
        try:
            return understand_mod.translate(body.lang, part)
        except Exception:
            return {}
    with ThreadPoolExecutor(4) as pool:
        for new in pool.map(one, parts):
            known.update(new)
            with db() as c:
                c.executemany("INSERT OR REPLACE INTO translations VALUES (?,?,?)",
                              [(body.lang, s, d) for s, d in new.items()])
    return [known.get(t) for t in body.texts]


@app.get("/api/media/{media_id}")
def media(media_id: int, x_admin_key: str = Header(default="")):
    """Proof photos are public; photos sent by people in need are staff-only."""
    with db() as c:
        m = c.execute("SELECT path, kind, mime FROM media WHERE id=?", (media_id,)).fetchone()
    if m is None or not Path(m["path"]).is_file():
        raise HTTPException(404)
    if m["kind"] != "proof":
        staff(x_admin_key)
    return FileResponse(m["path"], media_type=m["mime"])


@app.get("/api/zones")
def zones():
    """Where a crisis is known: areas reported by a named source, plus live worldwide disaster alerts."""
    return {"declared": geo.load("zones.geojson"), "live": geo.live_events(), "live_checked": geo.live_checked()}


@app.get("/api/risk")
def risk(country: str = "", on: date | None = None):
    try:
        points = forecast.risk(country, on)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"forecast service unavailable: {e}")
    return {"date": str(on or date.today()), "replay": on is not None, "points": points,
            "preposition": forecast.preposition(points)}


@app.get("/api/scenario")
def scenario_run():
    return scenario.run()


@app.get("/health")
def health():
    return {"ok": True}


# ---- writes ------------------------------------------------------------------------------

@app.post("/api/needs")
async def create_need(background: BackgroundTasks, lat: float | None = Form(None),
                      lng: float | None = Form(None), place: str = Form(""), text: str = Form(""),
                      reporter: str = Form("self"), files: list[UploadFile] = []):
    """Location is a pin (lat, lng) or a place name; with neither, it is taken from what was said.
    reporter: self, onsite (someone with or near the people) or relative (someone far away),
    so a person with no phone or signal can still be reported."""
    if reporter not in REPORTERS:
        raise HTTPException(400, "unknown reporter")
    if (lat is None) != (lng is None) or (lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180)):
        raise HTTPException(400, "bad coordinates")
    saved = await read_uploads(files)
    if not text.strip() and not saved:
        raise HTTPException(400, "send a message, a voice note or a photo")
    if lat is None and place.strip():
        text = f"{text.strip()} ({'I am' if reporter == 'self' else 'They are'} in {place.strip()[:120]})"
    if reporter != "self":
        text = f"[{REPORTERS[reporter]}] {text.strip()}"
    with db() as c:
        track = secrets.token_urlsafe(9)  # private link for the person to follow their request
        need_id = c.execute(
            "INSERT INTO needs (created_at, channel, original_text, lat, lng, status, track) "
            "VALUES (?, 'web', ?, ?, ?, 'draft', ?)",
            (time.time(), text.strip()[:4000], lat, lng, track)).lastrowid
        store.attach(c, need_id, saved)
        if reporter != "self":
            pipeline.event(c, need_id, "person", "reported_by", REPORTERS[reporter])
    background.add_task(pipeline.process, need_id)
    return {"id": need_id, "track": track}


@app.post("/api/transcribe")
async def transcribe(files: list[UploadFile], lang: str = Form("", max_length=40),
                     zone: str = Form("", pattern=r"^[A-Za-z0-9_+/\-]{0,40}$")):
    """A voice note written out for the person to check before sending. The recording is not kept."""
    if len(files) != 1 or not (files[0].content_type or "").startswith("audio/"):
        raise HTTPException(400, "send one voice note")
    voice, = await read_uploads(files)
    try:
        return {"text": await run_in_threadpool(understand_mod.transcribe, voice, lang, zone)}
    except Exception:  # the voice note itself is still sent with the request
        raise HTTPException(502, "could not write out the voice note")
    finally:
        Path(voice[0]).unlink(missing_ok=True)


# ---- areas with no signal ----------------------------------------------------------------

AREA_KINDS = ("cut_off", "flooded", "damaged", "other")
NEAR_KM = 15  # reports this close together count as the same place


@app.post("/api/areas")
def mark_area(kind: str = Form(), reporter: str = Form("onsite"), note: str = Form(""),
              lat: float | None = Form(None), lng: float | None = Form(None), place: str = Form("")):
    """Anyone can mark an area as affected: a team passing through, a neighbour, a relative far
    away. Unconfirmed until staff confirm it; several independent marks raise its weight.
    ponytail: open endpoint with no rate limit; add one (and a login for teams) before a pilot."""
    if kind not in AREA_KINDS or reporter not in ("onsite", "relative", "organisation"):
        raise HTTPException(400, "unknown kind or reporter")
    if lat is None or lng is None:
        spot = geo.locate(place) if place.strip() else None
        if spot is None:
            raise HTTPException(400, "share a location or type a place we can find")
        lat, lng = spot
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(400, "bad coordinates")
    area, country = geo.place(lat, lng)
    with db() as c:
        rid = c.execute(
            "INSERT INTO area_reports (created_at, lat, lng, place, country, kind, note, reporter) VALUES (?,?,?,?,?,?,?,?)",
            (time.time(), round(lat, 3), round(lng, 3), area, country, kind, note.strip()[:300],
             reporter)).lastrowid
    return {"id": rid}


def area_rows():
    with db() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM area_reports ORDER BY id DESC LIMIT 300")]
        pins = c.execute("SELECT lat, lng FROM needs WHERE lat IS NOT NULL AND status NOT IN "
                         "('draft','rejected')").fetchall()
    for r in rows:
        r["reports"] = sum(geo.km(r["lat"], r["lng"], o["lat"], o["lng"]) <= NEAR_KM for o in rows)
        r["requests_nearby"] = sum(geo.km(r["lat"], r["lng"], p["lat"], p["lng"]) <= NEAR_KM for p in pins)
        r["demo"] = bool(r.pop("scenario"))
    return rows


@app.get("/api/areas")
def areas():
    """Community-marked areas. Public: a mark is about a place, not a person."""
    return area_rows()


@app.post("/api/areas/{area_id}/confirm", dependencies=[Depends(staff)])
def confirm_area(area_id: int, confirmed: bool = Form(True)):
    with db() as c:
        c.execute("UPDATE area_reports SET confirmed=? WHERE id=?", (int(confirmed), area_id))
    return {"ok": True}


@app.get("/api/silent", dependencies=[Depends(staff)])
def silent():
    """Silence is a signal: places where a crisis is known or reported but nobody has asked
    for help. They may be cut off, so they are listed for a scout team instead of being ignored."""
    with db() as c:
        pins = c.execute("SELECT lat, lng FROM needs WHERE lat IS NOT NULL AND status NOT IN "
                         "('draft','rejected')").fetchall()
    out = []
    for f in geo.load("zones.geojson")["features"]:
        ring = f["geometry"]["coordinates"][0]
        if not any(geo.in_ring(p["lat"], p["lng"], ring) for p in pins):
            lat = sum(pt[1] for pt in ring[:-1]) / (len(ring) - 1)
            lng = sum(pt[0] for pt in ring[:-1]) / (len(ring) - 1)
            out.append({"name": f["properties"]["name"], "lat": lat, "lng": lng,
                        "country": f["properties"]["country"],
                        "why": f"reported {f['properties']['type']} area, {f['properties']['when']} "
                               f"({f['properties']['source']}), no requests received"})
    for e in geo.live_events():
        if not any(geo.km(e["lat"], e["lng"], p["lat"], p["lng"]) <= e["radius_km"] for p in pins):
            out.append({"name": e["name"], "lat": e["lat"], "lng": e["lng"],
                        "country": geo.place(e["lat"], e["lng"])[1],
                        "why": f"live {e['alert'].lower()} alert, no requests received"})
    seen = []
    for a in area_rows():
        if a["requests_nearby"] or any(geo.km(a["lat"], a["lng"], s["lat"], s["lng"]) <= NEAR_KM for s in seen):
            continue
        seen.append(a)
        out.append({"name": a["place"], "lat": a["lat"], "lng": a["lng"], "country": a["country"],
                    "why": f"marked {a['kind'].replace('_', ' ')} by {a['reports']} "
                           f"{'person' if a['reports'] == 1 else 'people'}, no requests received"})
    return out


def tracked(c, track):
    n = c.execute("SELECT * FROM needs WHERE track=?", (track,)).fetchone()
    if n is None:
        raise HTTPException(404, "unknown tracking code")
    return n


@app.get("/api/track/{track}")
def track_need(track: str):
    """What the person who asked can see about their own request, in plain words."""
    with db() as c:
        n = tracked(c, track)
        org = c.execute("SELECT o.name FROM assignments a JOIN orgs o ON o.id=a.org_id WHERE "
                        "a.need_id=? AND a.status IN ('accepted','done') ORDER BY a.id DESC LIMIT 1", (n["id"],)).fetchone()
        alerted = c.execute("SELECT COUNT(*) FROM assignments WHERE need_id=? AND status='offered'", (n["id"],)).fetchone()[0]
        unserved = c.execute("SELECT 1 FROM events WHERE need_id=? AND type='unserved'", (n["id"],)).fetchone()
    status, waiting = n["status"], None
    if status in ("draft", "new"):
        if n["lat"] is None and n["summary_en"]:
            waiting, message = "location", "We need to know where you are. Share your location or type your town."
            with db() as c:  # the same question in the person's own language, written by the model
                asked = c.execute("SELECT detail FROM events WHERE need_id=? AND type='needs_location' "
                                  "ORDER BY id DESC LIMIT 1", (n["id"],)).fetchone()
            if asked and asked["detail"] and not asked["detail"].startswith("Where are you"):
                message = f"{asked['detail']}\n{message}"
        else:
            message = "We received your request and are checking it."
    elif status == "flagged":
        waiting, message = "review", "A person is checking your request. This can take a little longer."
    elif status == "verified":
        if alerted:
            message = (f"Your request is verified. {alerted} teams nearby were alerted. The first to accept will come."
                       if alerted > 1 else "Your request is verified. A team nearby was alerted.")
        elif unserved:
            waiting, message = "help", "Your request is verified. No helper is free nearby yet; the authorities can see it."
        else:
            message = "Your request is verified. We are finding help."
    elif status == "assigned":
        message = f"Help is on the way: {org['name']}." if org else "Help is on the way."
    elif status == "delivered":
        message = f"Delivered by {org['name']}." if org else "Delivered."
    else:
        message = "We could not confirm this request. Contact local services if you are in danger."
        if "outside disaster relief" in (n["verification"] or ""):
            message = ("We cannot give money or pay bills. Teams bring help in person: rescue, food, shelter, medicines or a ride. "
                       "If you need one of these, send a new request.")
    return {"id": n["id"], "status": status, "waiting": waiting, "message": message,
            "summary": n["summary_en"], "area": n["district"]}


@app.post("/api/track/{track}/location")
def track_location(track: str, background: BackgroundTasks, lat: float | None = Form(None),
                   lng: float | None = Form(None), place: str = Form("")):
    """The person adds the location we asked for; the same request carries on."""
    with db() as c:
        n = tracked(c, track)
        if n["status"] != "new" or n["lat"] is not None:
            raise HTTPException(409, "this request does not need a location")
        if lat is not None and lng is not None and -90 <= lat <= 90 and -180 <= lng <= 180:
            c.execute("UPDATE needs SET lat=?, lng=? WHERE id=?", (lat, lng, n["id"]))
        elif place.strip():
            c.execute("UPDATE needs SET original_text = original_text || ? WHERE id=?",
                      (f" (I am in {place.strip()[:120]})", n["id"]))
        else:
            raise HTTPException(400, "share your location or type a town")
    background.add_task(pipeline.process, n["id"])
    return {"ok": True}


@app.post("/api/needs/{need_id}/review", dependencies=[Depends(staff)])
def review(need_id: int, approve: bool = Form()):
    if not pipeline.review(need_id, approve):
        raise HTTPException(409, "need is not awaiting review")
    return {"ok": True}


@app.post("/api/assignments/{assignment_id}/{action}", dependencies=[Depends(assignment_access)])
async def assignment_action(assignment_id: int, action: str, proof: UploadFile | None = None):
    if action not in ("accept", "decline", "done"):
        raise HTTPException(404)
    saved = None
    if proof is not None:
        if not (proof.content_type or "").startswith("image/"):
            raise HTTPException(400, "proof must be a photo")
        saved = (await read_uploads([proof]))[0]
    return {"message": pipeline.org_action(assignment_id, action, saved)}


Kind = Literal["boat", "vehicle", "shelter", "food_packs", "medical_team", "rescue_team"]


def spot(lat, lng, place):
    """A pin or a place name to (lat, lng, area name, country code)."""
    if lat is None or lng is None:
        found = geo.locate(place) if place.strip() else None
        if found is None:
            raise HTTPException(400, "share your location or type a town we can find")
        lat, lng = found
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(400, "bad coordinates")
    return lat, lng, *geo.place(lat, lng)


@app.post("/api/resources")
def add_resource(kind: Kind = Form(), capacity: int = Form(gt=0, le=10_000), name: str = Form(),
                 lat: float | None = Form(None), lng: float | None = Form(None), place: str = Form("")):
    """A citizen offers a room, vehicle or supplies (open, unverified)."""
    lat, lng, area, country = spot(lat, lng, place)
    with db() as c:
        org_id = c.execute(
            "INSERT INTO orgs (name, type, verified, city, country, lat, lng) VALUES (?, 'citizen', 0, ?, ?, ?, ?)",
            (name[:80], area, country, lat, lng)).lastrowid
        rid = c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)",
                        (org_id, kind, capacity, lat, lng)).lastrowid
    return {"id": rid, "org_id": org_id}


OrgName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]


def name_taken(c, name, org_id=0):
    return c.execute("SELECT 1 FROM orgs WHERE type!='citizen' AND lower(name)=lower(?) AND id!=?", (name, org_id)).fetchone()


@app.post("/api/orgs")
def register_org(name: OrgName = Form(), about: str = Form("", max_length=400), lat: float | None = Form(None),
                 lng: float | None = Form(None), place: str = Form("")):
    """An organisation joins. It can fill in its profile and stock at once, but it gets no alerts and
    is not listed until staff have checked it. The key is shown once and only its hash is kept.
    ponytail: open endpoint with no rate limit; add one, and real accounts, before a pilot."""
    lat, lng, area, country = spot(lat, lng, place)
    key = secrets.token_urlsafe(18)
    with db() as c:
        if name_taken(c, name):
            raise HTTPException(409, "an organisation with this name is already registered")
        org_id = c.execute("INSERT INTO orgs (name, type, verified, city, country, about, key_hash, lat, lng) "
                           "VALUES (?, 'ngo', 0, ?, ?, ?, ?, ?, ?)",
                           (name, area, country, about.strip(), hashed(key), lat, lng)).lastrowid
    return {"id": org_id, "key": key}


@app.get("/api/my-org")
def my_org(x_org_key: str = Header(default="")):
    """Sign in with an organisation key: which organisation is it?"""
    with db() as c:
        org_id = own_org(c, x_org_key)
    if org_id is None:
        raise HTTPException(401, "this key does not belong to any organisation")
    return {"id": org_id}


@app.put("/api/orgs/{org_id}/profile", dependencies=[Depends(org_access)])
def edit_profile(org_id: int, name: OrgName = Form(), about: str = Form("", max_length=400),
                 lat: float | None = Form(None), lng: float | None = Form(None), place: str = Form(""),
                 x_admin_key: str = Header(default="")):
    """A new name or base changes who gets sent where, so staff check the organisation again."""
    moved = spot(lat, lng, place) if place.strip() or lat is not None else None
    with db() as c:
        o = c.execute("SELECT name FROM orgs WHERE id=?", (org_id,)).fetchone()
        if o is None:
            raise HTTPException(404)
        if name_taken(c, name, org_id):
            raise HTTPException(409, "an organisation with this name is already registered")
        c.execute("UPDATE orgs SET name=?, about=? WHERE id=?", (name, about.strip(), org_id))
        if moved:
            c.execute("UPDATE orgs SET lat=?, lng=?, city=?, country=? WHERE id=?", (*moved, org_id))
            c.execute("UPDATE resources SET lat=?, lng=? WHERE org_id=?", (*moved[:2], org_id))
        recheck = (moved or name != o["name"]) and not is_staff(x_admin_key)
        if recheck:
            c.execute("UPDATE orgs SET verified=0 WHERE id=?", (org_id,))
    return {"ok": True, "recheck": bool(recheck)}


@app.put("/api/orgs/{org_id}/stock", dependencies=[Depends(org_access)])
def set_stock(org_id: int, kind: Kind = Form(), capacity: int = Form(ge=0, le=100_000)):
    problem = pipeline.set_stock(org_id, kind, capacity)
    if problem:
        raise HTTPException(409, problem)
    return {"ok": True}


@app.patch("/api/orgs/{org_id}", dependencies=[Depends(staff)])
def update_org(org_id: int, phone: str | None = Form(None), verified: bool | None = Form(None)):
    """Staff: attach a messaging number to an org, or mark a citizen offer as checked."""
    with db() as c:
        if phone is not None:
            c.execute("UPDATE orgs SET phone=? WHERE id=?", (phone, org_id))
        if verified is not None:
            c.execute("UPDATE orgs SET verified=? WHERE id=?", (int(verified), org_id))
    if verified:
        pipeline.retry_waiting()
    return {"ok": True}


@app.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request, background: BackgroundTasks):
    token, base = os.environ.get("TWILIO_AUTH_TOKEN"), os.environ.get("PUBLIC_URL")
    if not (token and base):
        raise HTTPException(503, "WhatsApp channel not configured")
    form = dict(await request.form())
    if not RequestValidator(token).validate(base.rstrip("/") + "/webhooks/whatsapp", form,
                                            request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "bad signature")
    reply = whatsapp.inbound(form, whatsapp.fetch_media(form), background)
    twiml = MessagingResponse()
    twiml.message(reply)
    return Response(str(twiml), media_type="application/xml")
