# AidNexus

A trust layer for welfare and disaster relief, for any country. Anyone can ask for help by voice
or text in their own language, on the web, WhatsApp or SMS, whether medicines for a patient,
shelter after an earthquake or rescue in a flood. AI checks the request, the
best-placed organisation is assigned, and it is tracked to proof of delivery on a public feed.
Before a flood, the same system uses river forecasts to suggest where to pre-position supplies.

Built for HackX 2026 (SPADES, LUMS). Theme: AI for social welfare. Non-profit: no fees, and no
money ever passes through the platform. No model is trained; it uses a hosted multimodal model.

## How it works

```
voice note / photo / location ─► understand ─► verify ─► allocate ─► dispatch ─► proof
        (WhatsApp or web)          (AI)       (checks)   (rules)    (WhatsApp)   (photo)
```

1. **Understand.** One multimodal model call turns a voice note and photos into a structured
   need: language, category, people, urgency, and for medical cases the prescription and bill.
2. **Verify.** Independent checks: is the location inside a declared crisis zone or a live
   worldwide disaster alert, has this photo been
   used before, does the person already have an open request, does the photo match the claim,
   does the bill match the prescription and add up. Doubtful or high-value cases go to a person.
3. **Allocate.** A plain scoring rule, not AI: nearest organisation with free capacity, weighted
   by how busy it is. Every choice comes with its reason and is logged.
4. **Dispatch and close.** The organisation gets the mission on WhatsApp and closes it with a
   proof photo. The public feed shows the result.

Three screens: a public **feed** of verified needs, a **command map** for authorities (needs,
unserved areas, review queue, river forecast), and an **organisation portal**.

## What is real and what is not

| | |
|---|---|
| River forecast | Real model data from the Open-Meteo Flood API, live or replayed for a past date. Model output, not gauge readings. |
| Organisations | Real names, **illustrative stock and locations**. They are not partners and are never contacted. |
| Disaster alerts | Real, live: orange and red alerts worldwide from GDACS. |
| Declared crisis zones | **Hand-drawn boxes** for the demo (floods, Gaza), not official boundaries. |
| Place names | Real geocoding through OpenStreetMap Nominatim. |
| Coordination scenario | **Simulation** on seeded needs; assumptions are in `backend/app/scenario.py`. |
| Pledges | **Mock.** No money moves. |
| Sign-in | One shared staff key for the map and portal; not real accounts. |

## Run it

Needs Python 3.12 with [uv](https://docs.astral.sh/uv/) and Node 20+.

```bash
cd backend
cp .env.example .env          # set ADMIN_KEY and GEMINI_API_KEY
uv run uvicorn app.main:app --env-file .env --reload    # http://localhost:8000

cd web
cp .env.example .env.local
npm install && npm run dev                               # http://localhost:3000
```

Type the `ADMIN_KEY` into the "Staff key" box to use the map and portal.

For WhatsApp, set the Twilio variables and `PUBLIC_URL` in `.env`, and point the Twilio sandbox
webhook at `PUBLIC_URL/webhooks/whatsapp`.

## Test

```bash
cd backend && uv run pytest
```

Runs the whole loop through the HTTP API with the model call replaced by fixed output. Model
accuracy on real voice notes is measured separately: see `eval/README.md`.

## Deploy

Backend: `Dockerfile` and `fly.toml` at the repo root (one machine with a volume, because the
database is a SQLite file). Web: any Next.js host, with `NEXT_PUBLIC_API_URL` set to the
backend URL and that web origin added to the backend's `WEB_ORIGIN`.

## Layout

```
backend/app/        API and engine (understand, verify, allocate, pipeline), WhatsApp, forecast
backend/tests/      end-to-end tests
web/app/            feed, map, organisation portal
data/               seed organisations, flood extent, river points
eval/               accuracy check on recorded voice notes
docs/ARCHITECTURE.md
```

## Known limits

- Staged or AI-generated photos can still pass the photo checks; random human audits and
  paying the vendor, never the person, limit the gain from cheating.
- SMS intake is written but not yet run against a messaging account, and there is no offline path, so someone with no phone signal needs a volunteer to file for them.
- Language quality varies; see `eval/results.md` for measured numbers.
- Amounts above a per-currency limit go to a person; the limits are a fixed table, not live exchange rates.
- Works only where organisations have been added; a need with none within 300 km is shown as unserved.
- WhatsApp is unavailable in some countries; the web form is the channel there.
