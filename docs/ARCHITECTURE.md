# Architecture

```
WhatsApp (Twilio) ─┐                       ┌─► alert to every eligible org
Web intake form  ──┼─► FastAPI ─ engine ───┤
                   │   understand → verify → alert all → first to accept → close
                   │            │
                   │        SQLite + uploads on one volume
                   │            │
Next.js  /feed  /ngo  /map  ◄───┘  polls the API every few seconds
Open-Meteo Flood API ─► /api/risk ─► pre-positioning suggestions
```

One backend service, one web app, one database file. The web app polls the API; there is no
websocket code. (Changed from the first plan: Supabase was dropped so the whole system runs
with no account and one deploy.)

## Code map (`backend/app/`)

| file | does |
|---|---|
| `db.py` | schema, `set_status` (the only place status changes, always writes an event) |
| `engine/understand.py` | one multimodal model call → `Understanding` (validated schema) |
| `engine/verify.py` | independent checks, score, review rule, photo hash |
| `engine/allocate.py` | deterministic list of who is alerted, and why |
| `engine/pipeline.py` | `process`, `try_allocate` (alerts), `org_action` (accept, decline, done), `review` |
| `engine/geo.py` | distance, geocoding (Nominatim), reported areas with sources, live alerts (GDACS) |
| `whatsapp.py` | Twilio inbound for WhatsApp and SMS (collects messages into one need), outbound, media |
| `store.py` | upload limits, allowed types, generated filenames |
| `forecast.py` | river risk levels and pre-positioning suggestions |
| `scenario.py` | the labelled simulation |
| `main.py` | routes, seed, auth dependency |

## Data model

`needs`: id, created_at, channel, phone, category, summary_en, original_text, language,
people_count, urgency (1–5), lat, lng, district (area name), status,
verification (json).

Status: `draft` (WhatsApp messages still arriving) → `new` → `verified` | `flagged` →
`assigned` → `delivered`; also `rejected`. `flagged` waits for a human on the map.

`media`: need_id, path, kind (`need` | `proof`), mime, phash.
`orgs`: name, type (`ngo` `citizen`), verified, phone, city, lat, lng.
`resources`: org_id, kind (`boat` `vehicle` `shelter` `food_packs` `medical_team` `rescue_team`),
capacity, capacity_used, lat, lng, active.
`assignments`: need_id, resource_id, org_id, units, cost, reason, status (`offered` `accepted`
`done` `declined` `closed`), created_at, done_at. One `offered` row per alerted organisation; a unique
index allows only one `accepted` or `done` row per need.
`events`: need_id, at, actor (`engine` `ai` `org` `person` `human`), type, detail. Append-only.

## Engine

**understand.** One call with audio, images and text, in any language; returns language,
transcript, English summary (no names or numbers), category, urgency, people, the kind of
disaster, the place the person named, "Help is on the way" in their language, whether the photo
matches the claim, and whether it is outside scope (medicines, bills, money). Models are tried in order (`GEMINI_MODEL`, comma-separated) with a 45 s limit each.
If every call fails or the output is invalid, the need stays `new` for a human.

**location.** A pin if one was sent; otherwise the named place is geocoded (Nominatim).
With neither, the person is asked where they are and the same need resumes when they answer.
The public area name comes from reverse geocoding coordinates rounded to about 1 km.

**verify.** Checks, each stored with pass/fail and a detail:
`location` (inside a reported crisis area from `data/zones.geojson`, or inside a live orange/red
GDACS alert; for `rescue` the absence of any known crisis counts against it, for everyday
shelter and food needs it is neutral), `photo_unique` (difference hash against earlier photos),
`single_request`, `photo_matches`.
Flagged for review when a photo is a duplicate or contradicts the request, the score is under 0.6,
the model was unsure, the request is outside scope, or there was nothing to check.

**alert.** Category → resource kind; for rescue, floods and storms need a `boat`, anything else a
`rescue_team`. Every verified organisation of the same country, within 300 km and with enough free capacity, is alerted at
the same time. An alert reserves nothing and shows only the area. Nobody eligible, or everybody
declined → an `unserved` event, and the need shows to the authority as waiting.

**accept.** First come, first served. The write lock is taken before anything is read, so of two
organisations accepting in the same instant exactly one wins. Its stock is reduced, the exact
place is revealed to it alone, and every other alert becomes `closed`. Alerts that its remaining
stock no longer covers are closed too. When stock is freed or added, waiting needs are alerted again.

**close.** By message: `OK 12` accepts, `NO 12` declines, `DONE 12` with a photo closes (the number
can be left out when only one is open). An organisation that accepted and cannot go declines, and
the others are alerted again. A reused proof photo flags the need. Boats, vehicles and teams are
freed on close; food and shelter stay consumed.

**forecast.** Open-Meteo Flood API at hand-picked river points (`data/river_points.json`).
One request covers all points. `watch` = the coming week's peak is above 90% of days in the
past year; `high` = above every day in the past year.
`# ponytail: one year of history per point; upgrade to GloFAS return periods`
Any past date is a replay. Checked: 25 Aug 2025 gives `high` on Chenab, Ravi, Sutlej and Indus
at Sukkur; 10 Mar 2025 gives none; 20 Aug 2024 (a normal monsoon) gives `watch`. An earlier
ratio-to-recent-median rule was dropped because low winter flows made it over-fire.
This is model output, not gauge readings; say so when showing it.
**Points must sit on the river channel**; a few km off returns zero. Test every new point.

**scenario.** Seeded needs, two policies, same capacity. Always labelled simulation; the
assumptions are in the module docstring and must be stated with the numbers.

## API

Public:
```
GET  /api/public/needs            the feed: verified needs only, district level, no personal data
GET  /api/orgs                    directory, live capacity, track record
GET  /api/zones                   reported crisis areas with source and link (GeoJSON) + live GDACS alerts
GET  /api/risk?country=PK&on=YYYY-MM-DD   risk points + pre-positioning (date = replay)
GET  /api/scenario                simulation numbers
GET  /api/media/{id}              proof photos (need photos require the key)
POST /api/needs                   multipart: text, files[], and lat+lng or place (or neither)
POST /api/resources               citizen offer: kind, capacity, name, and lat+lng or place
POST /api/orgs                    an organisation registers; returns its private key once (hash stored)
GET  /api/my-org                  which organisation an X-Org-Key belongs to
POST /webhooks/whatsapp           Twilio WhatsApp and SMS; signature verified
```
With the organisation's own `X-Org-Key` (or the staff key):
```
GET   /api/orgs/{id}/missions
PUT   /api/orgs/{id}/profile      name, about, base; a new name or base is checked again by staff
PUT   /api/orgs/{id}/stock        kind, capacity (0 removes it)
POST  /api/assignments/{id}/{accept|decline|done}   done needs a proof photo
```
With header `X-Admin-Key`:
```
GET   /api/needs                  everything incl. coordinates, transcript, check details
GET   /api/needs/{id}/events      audit trail
POST  /api/needs/{id}/review      approve=true|false
PATCH /api/orgs/{id}              phone, verified (staff check of an organisation)
```

## Security and privacy

- Twilio signature is verified; the webhook refuses to run unconfigured.
- The public feed is built from an allow-list of fields. Unverified, flagged and rejected
  needs are never published.
- Uploads: images and audio only, 10 MB, 5 files, server-generated names.
- Staff routes use one shared key. `# ponytail: demo key; real per-user auth before a pilot`
- Citizen offers are stored as unverified and shown as such.

## What makes it work in any country

Nothing in the engine is tied to Pakistan. Per country you add: organisations and their stock,
any reported crisis areas with their source, and river points for the forecast. Languages, geocoding, and live disaster
alerts need no setup. Tried with the real model on requests in Urdu, Punjabi,
Sindhi, Pashto, Arabic (Gaza), Mandarin (Wuhan), Turkish and English.

External services: Gemini (understanding), Nominatim (geocoding; one request a second on the
public server), GDACS (disaster alerts), Open-Meteo (river forecast), Twilio (messaging).
Where WhatsApp is not used (for example China), the web form with in-browser voice recording
is the channel; other messengers would be added as another file like `whatsapp.py`.

## Not built yet

Model check of the proof photo, WhatsApp intake of citizen offers, accuracy numbers on voice
notes (`eval/`), deployment. Twilio (WhatsApp and SMS) is written but has not been run against
a Twilio account. Voice notes have not been tried with real speech.

## Checks

`cd backend && uv run pytest` runs the whole loop through the HTTP API with the model call
replaced by canned output (28 tests, including teams accepting at the same instant), with geocoding and alerts switched off. The real model call is not covered by tests and needs a
key to try.
