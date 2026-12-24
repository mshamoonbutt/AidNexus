import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

import httpx
from fastapi import (BackgroundTasks, Depends, FastAPI, Form, Header, HTTPException, Request,
                     Response, UploadFile)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from . import forecast, scenario, store, whatsapp
from .db import db, init
from .engine import geo, pipeline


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
            oid = c.execute("INSERT INTO orgs (name, type, city, lat, lng) VALUES (?,?,?,?,?)",
                            (o["name"], o["type"], o["city"], o["lat"], o["lng"])).lastrowid
            for r in o["resources"]:
                c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)",
                          (oid, r["kind"], r["capacity"], o["lat"], o["lng"]))


def staff(x_admin_key: str = Header(default="")):
    """Authority and org surfaces. ponytail: one shared demo key; real per-user auth before a pilot."""
    key = os.environ.get("ADMIN_KEY")
    if not key or x_admin_key != key:
        raise HTTPException(401, "admin key required")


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
  (SELECT COALESCE(SUM(amount),0) FROM pledges WHERE need_id=n.id) AS pledged,
  (SELECT id FROM media WHERE need_id=n.id AND kind='proof' ORDER BY id DESC LIMIT 1) AS proof_id
FROM needs n
LEFT JOIN assignments a ON a.id = (SELECT MAX(id) FROM assignments WHERE need_id=n.id
                                   AND status!='declined')
LEFT JOIN orgs o ON o.id = a.org_id
WHERE n.status != 'draft' ORDER BY n.id DESC LIMIT 500"""

PUBLIC = ("id", "created_at", "category", "summary_en", "district", "urgency", "people_count",
          "amount", "currency", "pledged", "status", "org_name", "reason", "proof_id")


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
        out.append({**{k: r[k] for k in PUBLIC}, "score": v.get("score"),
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
def orgs():
    """Directory with live capacity and a track record computed from closed missions."""
    with db() as c:
        out = [dict(r) for r in c.execute(
            "SELECT o.id, o.name, o.type, o.city, o.lat, o.lng, o.verified, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='done') AS delivered, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status='declined') AS declined, "
            "(SELECT COUNT(*) FROM assignments WHERE org_id=o.id AND status IN ('offered','accepted')) "
            "AS open, (SELECT ROUND(AVG(done_at-created_at)/60) FROM assignments WHERE org_id=o.id "
            "AND status='done') AS avg_minutes FROM orgs o ORDER BY o.name")]
        res = [dict(r) for r in c.execute(
            "SELECT id, org_id, kind, capacity, capacity_used FROM resources WHERE active=1")]
    for o in out:
        o["resources"] = [r for r in res if r["org_id"] == o["id"]]
    return out


@app.get("/api/orgs/{org_id}/missions", dependencies=[Depends(staff)])
def missions(org_id: int):
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT a.id, a.status, a.reason, a.units, a.created_at, n.id AS need_id, n.summary_en, "
            "n.category, n.urgency, n.people_count, n.lat, n.lng, n.district FROM assignments a "
            "JOIN needs n ON n.id=a.need_id WHERE a.org_id=? ORDER BY a.id DESC", (org_id,))]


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
    """Where a crisis is known: zones an authority declared, plus live worldwide disaster alerts."""
    return {"declared": geo.load("zones.geojson"), "live": geo.live_events()}


@app.get("/api/risk")
def risk(country: str = "PK", on: date | None = None):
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
                      files: list[UploadFile] = []):
    """Location is a pin (lat, lng) or a place name; with neither, it is taken from what was said."""
    if (lat is None) != (lng is None) or (lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180)):
        raise HTTPException(400, "bad coordinates")
    saved = await read_uploads(files)
    if not text.strip() and not saved:
        raise HTTPException(400, "send a message, a voice note or a photo")
    if lat is None and place.strip():
        text = f"{text.strip()} (I am in {place.strip()[:120]})"
    with db() as c:
        track = secrets.token_urlsafe(9)  # private link for the person to follow their request
        need_id = c.execute(
            "INSERT INTO needs (created_at, channel, original_text, lat, lng, status, track) "
            "VALUES (?, 'web', ?, ?, ?, 'draft', ?)",
            (time.time(), text.strip()[:4000], lat, lng, track)).lastrowid
        store.attach(c, need_id, saved)
    background.add_task(pipeline.process, need_id)
    return {"id": need_id, "track": track}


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
                        "a.need_id=? AND a.status!='declined' ORDER BY a.id DESC LIMIT 1", (n["id"],)).fetchone()
        unserved = c.execute("SELECT 1 FROM events WHERE need_id=? AND type='unserved'", (n["id"],)).fetchone()
        pledged = c.execute("SELECT COALESCE(SUM(amount),0) FROM pledges WHERE need_id=?", (n["id"],)).fetchone()[0]
    status, waiting = n["status"], None
    if status in ("draft", "new"):
        if n["lat"] is None and n["summary_en"]:
            waiting, message = "location", "We need to know where you are. Share your location or type your town."
        else:
            message = "We received your request and are checking it."
    elif status == "flagged":
        waiting, message = "review", "A person is checking your request. This can take a little longer."
    elif status == "verified":
        if n["amount"] and pledged < n["amount"]:
            waiting, message = "funding", "Your request is verified and visible to donors."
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


@app.post("/api/needs/{need_id}/pledge")
def pledge(need_id: int, amount: float = Form(gt=0, le=10_000_000), donor_name: str = Form("Anonymous")):
    if not pipeline.pledge(need_id, donor_name[:80], amount):
        raise HTTPException(409, "this need is not open for pledges")
    return {"ok": True, "mock": True}


@app.post("/api/needs/{need_id}/review", dependencies=[Depends(staff)])
def review(need_id: int, approve: bool = Form()):
    if not pipeline.review(need_id, approve):
        raise HTTPException(409, "need is not awaiting review")
    return {"ok": True}


@app.post("/api/assignments/{assignment_id}/{action}", dependencies=[Depends(staff)])
async def assignment_action(assignment_id: int, action: str, proof: UploadFile | None = None):
    if action not in ("accept", "decline", "done"):
        raise HTTPException(404)
    saved = None
    if proof is not None:
        if not (proof.content_type or "").startswith("image/"):
            raise HTTPException(400, "proof must be a photo")
        saved = (await read_uploads([proof]))[0]
    return {"message": pipeline.org_action(assignment_id, action, saved)}


@app.post("/api/resources")
def add_resource(kind: str = Form(), capacity: int = Form(gt=0, le=10_000), name: str = Form(),
                 lat: float | None = Form(None), lng: float | None = Form(None), place: str = Form(""),
                 org_id: int | None = Form(None), x_admin_key: str = Header(default="")):
    """An org adds stock (staff), or a citizen offers a room, vehicle or supplies (open, unverified).
    Location is a pin or a place name."""
    if kind not in ("boat", "vehicle", "shelter", "food_packs", "medical_team", "pharmacy"):
        raise HTTPException(400, "unknown kind")
    if lat is None or lng is None:
        spot = geo.locate(place) if place.strip() else None
        if spot is None:
            raise HTTPException(400, "share your location or type a town we can find")
        lat, lng = spot
    with db() as c:
        if org_id is not None:
            staff(x_admin_key)
        else:
            org_id = c.execute(
                "INSERT INTO orgs (name, type, verified, city, lat, lng) VALUES (?, 'citizen', 0, ?, ?, ?)",
                (name[:80], geo.district(lat, lng), lat, lng)).lastrowid
        rid = c.execute("INSERT INTO resources (org_id, kind, capacity, lat, lng) VALUES (?,?,?,?,?)",
                        (org_id, kind, capacity, lat, lng)).lastrowid
    return {"id": rid, "org_id": org_id}


@app.patch("/api/orgs/{org_id}", dependencies=[Depends(staff)])
def set_org_phone(org_id: int, phone: str = Form()):
    """Attach a WhatsApp number to an org so it receives missions (used to set up the demo)."""
    with db() as c:
        c.execute("UPDATE orgs SET phone=? WHERE id=?", (phone, org_id))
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
