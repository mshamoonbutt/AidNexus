# Architecture

```
WhatsApp (Twilio) ─┐                       ┌─► WhatsApp to org (mission)
Web intake form  ──┼─► FastAPI ─ engine ───┤
                   │   understand → verify → allocate → dispatch → close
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
| `engine/allocate.py` | deterministic resource choice and its reason string |
| `engine/pipeline.py` | `process`, `try_allocate`, `org_action`, `pledge`, `review` |
| `engine/geo.py` | distance, geocoding (Nominatim), declared zones, live alerts (GDACS) |
| `whatsapp.py` | Twilio inbound for WhatsApp and SMS (collects messages into one need), outbound, media |
| `store.py` | upload limits, allowed types, generated filenames |
| `forecast.py` | river risk levels and pre-positioning suggestions |
| `scenario.py` | the labelled simulation |
| `main.py` | routes, seed, auth dependency |

## Data model

`needs`: id, created_at, channel, phone, category, summary_en, original_text, language,
people_count, urgency (1–5), amount, currency, lat, lng, district (area name), status,
verification (json).

Status: `draft` (WhatsApp messages still arriving) → `new` → `verified` | `flagged` →
`assigned` → `delivered`; also `rejected`. `flagged` waits for a human on the map.

`media`: need_id, path, kind (`need` | `proof`), mime, phash.
`orgs`: name, type (`ngo` `pharmacy` `citizen`), verified, phone, city, lat, lng.
`resources`: org_id, kind (`boat` `vehicle` `shelter` `food_packs` `medical_team` `pharmacy`),
capacity, capacity_used, lat, lng, active.
`assignments`: need_id, resource_id, org_id, units, cost, reason, status (`offered` `accepted`
`done` `declined`), created_at, done_at.
`pledges`: need_id, donor_name, amount, mock (always 1).
`events`: need_id, at, actor (`engine` `ai` `org` `donor` `human`), type, detail. Append-only.

## Engine

**understand.** One call with audio, images and text, in any language; returns language,
transcript, English summary (no names or numbers), category, urgency, people, amount and
currency, the place the person named, "Help is on the way" in their language, whether the photo
matches the claim, and for documents the prescription items, bill items, total and whether they
match. Models are tried in order (`GEMINI_MODEL`, comma-separated) with a 45 s limit each.
If every call fails or the output is invalid, the need stays `new` for a human.

**location.** A pin if one was sent; otherwise the named place is geocoded (Nominatim).
With neither, the person is asked where they are and the same need resumes when they answer.
The public area name comes from reverse geocoding coordinates rounded to about 1 km.

**verify.** Checks, each stored with pass/fail and a detail:
`location` (inside a declared crisis zone from `data/zones.geojson`, or inside a live orange/red
GDACS alert; for `rescue` the absence of any known crisis counts against it, for everyday
shelter and food needs it is neutral), `photo_unique` (difference hash against earlier photos),
`single_request`, `photo_matches`, `bill_matches_prescription`, `bill_adds_up`.
Flagged for review when a photo is a duplicate, the score is under 0.6, the amount is over the
automatic limit for its currency (or the currency is not in the table), or there was nothing to
check.

**allocate.** Category → resource kind. Among resources within 300 km with enough free capacity,
`cost = distance_km × (1 + capacity_used / capacity)`; lowest wins. A medical need with an
amount waits on the feed until pledges cover it, then goes to the nearest pharmacy.
Nothing in range → an `unserved` event, and the need shows in the unserved layer.

**dispatch / close.** WhatsApp to the org: `OK` accepts, `NO` declines (re-allocates to the
next org), `DONE` with a photo closes. A reused proof photo flags the need. Boats, vehicles,
teams and pharmacy slots are freed on close; food and shelter stay consumed.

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
GET  /api/zones                   declared crisis zones (GeoJSON) + live GDACS alerts
GET  /api/risk?country=PK&on=YYYY-MM-DD   risk points + pre-positioning (date = replay)
GET  /api/scenario                simulation numbers
GET  /api/media/{id}              proof photos (need photos require the key)
POST /api/needs                   multipart: text, files[], and lat+lng or place (or neither)
POST /api/needs/{id}/pledge       amount, donor_name (mock)
POST /api/resources               citizen offer: kind, capacity, name, and lat+lng or place
POST /webhooks/whatsapp           Twilio WhatsApp and SMS; signature verified
```
With header `X-Admin-Key`:
```
GET   /api/needs                  everything incl. coordinates, transcript, check details
GET   /api/needs/{id}/events      audit trail
GET   /api/orgs/{id}/missions
POST  /api/needs/{id}/review      approve=true|false
POST  /api/assignments/{id}/{accept|decline|done}   done needs a proof photo
PATCH /api/orgs/{id}              phone (attach a WhatsApp number for the demo)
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
any declared zones, and river points for the forecast. Languages, geocoding, live disaster
alerts and currencies need no setup. Tried with the real model on requests in Urdu, Punjabi,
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
replaced by canned output (16 tests), with geocoding and alerts switched off. The real model call is not covered by tests and needs a
key to try.
