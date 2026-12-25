# Build plan

**Changed 25 Dec:** the bill check, pledges and pharmacies below were removed (help is given in person, never as money; medicines are brought by a medical team),
and picking one NGO at a time was replaced by alerting all eligible NGOs, first to accept.

Window: kickoff on 23 Dec to **25 Dec 14:00 PKT** (final push by 12:00). Exact session times
come at the introduction; the blocks below are relative to kickoff.

Team of two. **S** = Shamoon (engine, backend, AI, WhatsApp). **Y** = Sadia Yousaf (web).

## Status (23 Dec, evening)

Works with the real model: intake by web (typed, photos, in-browser voice recording), any
language, location by pin or place name, verification incl. live disaster alerts, allocation,
decline, proof close, pledges (mock), review, citizen offers, private request tracking,
forecast with replay, scenario simulation; `/feed`, `/map`, `/ngo`; backend container.

Decided 23 Dec: **WhatsApp/SMS is last.** The code is written and stays, but connecting Twilio
waits until everything else is done. The web form is the channel for the demo.

Next, in order:
1. Real voice notes through the web form (speech has not been tried yet), then `eval/` numbers.
2. Deploy over https (phones need it for the microphone): `fly auth login`, or ngrok.
3. Model check of proof photos.
4. One conversation with a real NGO or rescue volunteer, for the impact slide.
5. Last, if time: Twilio WhatsApp.

## Before kickoff (prep only, no product code)

- [ ] Accounts and keys: Gemini API key, Twilio (WhatsApp sandbox), Vercel,
      a host for the backend (Fly or Render), empty GitHub repo.
- [ ] Join the Twilio sandbox from both phones; note the join code for the demo QR.
- [x] Open-Meteo Flood API: works, serves Aug 2025, flood peak is visible. Needs points on the
      river channel, not district centroids (details in `ARCHITECTURE.md`).
- [x] River points: 7 in Pakistan, 1 Bangladesh, 1 Nigeria tested and in `data/river_points.json`.
      More would help (Jhelum, lower Indus); each new one must be tested.
- [ ] Confirm at the source: current Gemini model name and free-tier limits; a downloadable
      flood-extent polygon for Pakistan 2025 (UNOSAT/HDX). Fallback if none: a hand-drawn
      polygon, labelled.
- [ ] List 20 to 30 real Pakistani NGOs with city and what they provide, for the seed data.
- [ ] Ask at the introduction: may judges use their own phones; is there a projector with two
      windows; pitch length; is venue Wi-Fi reliable (bring a hotspot regardless).

## Scope

**Core loop (never cut):** WhatsApp voice note → understand → verify → allocate → dispatch to
org on WhatsApp → "done" with proof → live on map and feed.

**Full build, in priority order:**

1. Core loop, flood case, deployed.
2. `/map` authority view: needs, assignments, unserved layer.
3. `/feed` public view with status and proof; NGO profile with computed track record.
4. Medicine case: prescription and bill check, pledge (mock), receipt closes it.
5. `/ngo` portal: missions, stock and capacity editing.
6. Citizen offers: "I have a spare room in Multan" becomes a resource.
7. Forecast layer and pre-positioning, with replay and country switch.
8. Scenario toggle (simulation) with the unserved and wait-time numbers.
9. Eval set and accuracy numbers.

**Cut order when behind (cut from the top):** country switch → scenario toggle → citizen
offers → `/ngo` portal (orgs use WhatsApp replies only) → forecast layer → pledge flow.
Item 9 is cheap and high value for Round 4; keep it.

**Roadmap slide only:** real payments, chat, follows and comments, native app, USSD/SMS,
offline mesh sync, early-warning broadcasts.

## Timeline

### Day 1 (23 Dec)

| Block | S | Y |
|---|---|---|
| First hour, together | `git init`, repo, fill `.env` from `.env.example`. **Deploy an empty backend and web app now.** Submit the idea form. | |
| Next 5 h | Twilio webhook, media download, `understand` (one model call → JSON), write need + event | `/map` polling the API; pin, status colours, detail panel |
| Evening | `verify` (flood polygon, photo hash, repeat requester, vision check), `allocate`, `dispatch` | `/feed` cards from `public_needs`; unserved layer on map |
| Before sleep | **Core loop works end to end on the deployed URL.** Run `demo-check`. | |

### Day 2 (24 Dec, checkpoint with mentors)

| Block | S | Y |
|---|---|---|
| Morning | Proof-of-delivery close, duplicate flag, reason strings; fix what `demo-check` found | Feed proof display, NGO profile and track record |
| Checkpoint | Show the live loop, not slides. Write down every mentor objection; add to the Q&A table in `STRATEGY.md`. | |
| Afternoon | Medicine case: prescription and bill extraction and match; pledge endpoint | Pledge UI, `/ngo` portal |
| Evening | Forecast fetch, risk per district, pre-positioning, scenario simulation | Forecast layer, replay control, scenario toggle and numbers |
| Night | Record eval voice notes together, run `eval/run_eval.py`. **Feature freeze at midnight.** | |

### Day 3 (25 Dec)

- Until 10:00: bug fixes only. `demo-check` on a clean browser and both phones.
- 10:00 to 11:30: README (what it is, how to run, architecture, what is simulated), record the
  backup demo video, re-seed production data.
- **12:00: final push.** Verify on GitHub from a logged-out browser. Nothing after this except
  an emergency fix.
- Afternoon: rehearse the 3-minute demo at least five times, once with Wi-Fi off (hotspot).
  Run the `judge-grill` skill.
- Evening: presentation.

### Day 4 (26 Dec, if top 10)

No commits needed. Build the Round 4 deck from `STRATEGY.md`: features, scalability,
problems and solutions, measured numbers. Rehearse the Q&A table.

## Risks to the build

| Risk | Mitigation |
|---|---|
| Twilio sandbox needs each phone to send a join code first | QR opens WhatsApp with the join text prefilled; second QR or same chat for the actual message. Web intake form as fallback. |
| Venue network fails | Phone hotspot; recorded video; everything deployed, nothing on localhost. |
| Model weak on Sindhi/Pashto audio | Measure early on Day 1 with three notes per language. If poor, demo in Urdu and Punjabi and report the gap honestly. |
| Model rate limits during the demo | Paid key or a second key ready; cache nothing, but keep seeded needs so the map is never empty. |
| No floods in December, live forecast shows nothing | Replay mode on Aug 2025 dates, labelled as replay. |
| Integration eats the last day | Core loop deployed by end of Day 1; feature freeze at midnight Day 2. |
| Two people, too many surfaces | The cut order above. One Next.js app, shared components, no auth beyond a role picker. |
