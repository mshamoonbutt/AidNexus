# AidNexus

A trust layer for disaster relief, for any country: floods, storms, earthquakes, wildfires and war.
Anyone can ask for help by voice or text in their own language, on the web, WhatsApp or SMS. AI
reads the request, checks are run on it, and every organisation that can help is alerted at the
same moment. The first to accept gets the job, the alert closes for everyone else, and it is
tracked to proof of delivery on a public feed.
Before a flood, the same system uses river forecasts to suggest where to pre-position supplies.

Built for HackX 2026 (SPADES, LUMS). Theme: AI for social welfare. Non-profit: no fees, and no
money ever passes through the platform. No model is trained; it uses a hosted multimodal model.

## How it works

```
voice note / photo / location ─► understand ─► verify ─► alert all ─► first to accept ─► proof
        (WhatsApp or web)          (AI)       (checks)   (rules)       (one team)       (photo)
```

1. **Understand.** One multimodal model call turns a voice note and photos into a structured
   need: language, category, kind of disaster, people and urgency.
2. **Verify.** Independent checks: is the location inside a reported crisis area or a live
   worldwide disaster alert, has this photo been
   used before, does the person already have an open request, does the photo match the claim.
   Doubtful cases go to a person.
3. **Alert.** A plain rule, not AI, finds every organisation in the same country, within 300 km, that has the right
   thing free (a boat for a flood, a ground rescue team for a fire or a collapsed building) and
   alerts them all at once, with the area but not the exact place.
4. **First to accept.** That organisation gets the exact place and its stock is reduced. The alert
   closes for all others, so nobody makes a duplicate trip. If it drops out, the others are
   alerted again. It closes the mission with a proof photo. The public feed shows the result.

Help is only ever given in person: rescue, food, shelter, medicines or a ride. No money is sent and
no bills are paid; a request for money alone is stopped and alerts nobody. For medicines, a nearby
medical team is alerted, checks the need and any prescription on the spot, and hands them over.

Organisations join on the site: they register, list their inventory and get a private key. Staff
check them before they receive any alert.

Three screens: a public **feed** of verified needs, a **command map** for authorities (needs,
unserved areas, review queue, river forecast), and an **organisation portal**.

## What is real and what is not

| | |
|---|---|
| River forecast | Real model data from the Open-Meteo Flood API, live or replayed for a past date. Model output, not gauge readings. |
| Organisations | Real names, **illustrative stock and locations**. They are not partners and are never contacted. |
| Disaster alerts | Real, live: orange and red alerts worldwide from GDACS. |
| Reported crisis areas | Real events, each linked to its source on the map (UN OCHA citing NDMA and PDMA, ReliefWeb, USGS, AIDR, and two news reports). Some are past disasters used as examples. The **outlines are drawn by us**, not official boundaries, and the list is updated by hand. |
| Place names | Real geocoding through OpenStreetMap Nominatim. |
| Coordination scenario | **Simulation** on seeded needs; assumptions are in `backend/app/scenario.py`. |
| Sign-in | One shared staff key for staff pages, one private key per organisation; not real accounts. |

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

- Staged or AI-generated photos can still pass the photo checks; random human audits are needed.
- SMS intake is written but not yet run against a messaging account, and there is no offline path, so someone with no phone signal needs a volunteer to file for them.
- Language quality varies; see `eval/results.md` for measured numbers.
- If nobody accepts, the request stays visible to the authority as waiting; there is no automatic escalation yet.
- Works only where organisations have been added; a need with none within 300 km is shown as unserved.
- WhatsApp is unavailable in some countries; the web form is the channel there.
