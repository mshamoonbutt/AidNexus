"""Twilio messaging channel: WhatsApp and plain SMS through the same webhook. A request arrives
as several messages (voice note, photo, location pin, or a town name), so they are collected into
one need per phone."""
import os
import time
from urllib.parse import urlparse

import httpx

from . import store
from .db import db
from .engine import pipeline

DRAFT_WINDOW = 30 * 60


def send(phone, text, channel="whatsapp"):
    sid, token = os.environ.get("TWILIO_ACCOUNT_SID"), os.environ.get("TWILIO_AUTH_TOKEN")
    sender = os.environ.get("TWILIO_SMS_FROM" if channel == "sms" else "TWILIO_WHATSAPP_FROM")
    if not (phone and sid and token and sender) or channel not in ("sms", "whatsapp"):
        return
    to = phone if channel == "sms" else f"whatsapp:{phone}"
    try:
        httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                   auth=(sid, token), timeout=15, data={"From": sender, "To": to, "Body": text})
    except httpx.HTTPError:
        pass  # a failed notification must not break the pipeline; the map still shows the state


def fetch_media(form):
    """Download attachments from Twilio. Returns saved (path, mime) pairs."""
    saved = []
    for i in range(min(int(form.get("NumMedia", 0) or 0), store.MAX_FILES)):
        url, mime = form[f"MediaUrl{i}"], form.get(f"MediaContentType{i}", "")
        if not (urlparse(url).hostname or "").endswith("twilio.com") or not store.allowed(mime):
            continue
        r = httpx.get(url, follow_redirects=True, timeout=30, auth=(
            os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]))
        if r.status_code == 200 and len(r.content) <= store.MAX_BYTES:
            saved.append((store.save(r.content, mime), mime))
    return saved


def inbound(form, media, background) -> str:
    """Handle one inbound message. Returns the reply text."""
    phone = form.get("From", "").removeprefix("whatsapp:")
    body = (form.get("Body") or "").strip()
    with db() as c:
        org = c.execute("SELECT id FROM orgs WHERE phone=?", (phone,)).fetchone()
    if org:
        words = body.lower().split()
        word = words[0] if words else ""
        ref = next((int(w.lstrip("#")) for w in words[1:] if w.lstrip("#").isdecimal()), None)
        action = {"ok": "accept", "no": "decline", "done": "done"}.get(word)
        if action is None and media:  # a photo on its own counts as proof
            action = "done"
        proof = next(((p, m) for p, m in media if m.startswith("image/")), None)
        if action is None:
            return "Reply OK, NO or DONE and the number, for example OK 12."
        with db() as c:
            found = pipeline.org_assignment(c, org["id"], action, ref)
        if len(found) > 1:  # several alerts are open at once: never guess which one is meant
            return "Which one? Add its number: " + ", ".join(f"{word or 'done'} {a['need_id']}" for a in found[:8])
        if not found:
            return "That mission is not open for you."
        return pipeline.org_action(found[0]["id"], action, proof)

    channel = "whatsapp" if form.get("From", "").startswith("whatsapp:") else "sms"
    with db() as c:
        # the open request from this phone: still being collected, or waiting for a location
        d = c.execute("SELECT id, original_text, (SELECT COUNT(*) FROM media WHERE need_id=needs.id) "
                      "AS files FROM needs WHERE phone=? AND created_at>? AND (status='draft' OR "
                      "(status='new' AND lat IS NULL)) ORDER BY id DESC LIMIT 1",
                      (phone, time.time() - DRAFT_WINDOW)).fetchone()
        had_content = bool(d and (d["original_text"] or d["files"]))
        need_id = d["id"] if d else c.execute(
            "INSERT INTO needs (created_at, channel, phone, status) VALUES (?, ?, ?, 'draft')",
            (time.time(), channel, phone)).lastrowid
        if body:
            c.execute("UPDATE needs SET original_text = trim(original_text || ' ' || ?) WHERE id=?",
                      (body, need_id))
        if form.get("Latitude"):
            c.execute("UPDATE needs SET lat=?, lng=? WHERE id=?",
                      (float(form["Latitude"]), float(form["Longitude"]), need_id))
        store.attach(c, need_id, media)
        n = c.execute("SELECT original_text, lat, (SELECT COUNT(*) FROM media WHERE need_id=needs.id) "
                      "AS files FROM needs WHERE id=?", (need_id,)).fetchone()
    if not (n["original_text"] or n["files"]):
        return "Send a voice note or message saying what you need."
    # WhatsApp can send a pin, so ask for one once; a second message, or SMS, is processed as it
    # is and the place is taken from what the person said.
    if n["lat"] is None and channel == "whatsapp" and not had_content:
        return ("Received. Now share your location (attach > Location), or send the name of your "
                "town or village.")
    background.add_task(pipeline.process, need_id)
    return f"Received. Checking and finding help now. Reference #{need_id}."
