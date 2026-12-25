# Strategy

## One line

AidNexus is a trust layer for disaster relief: post a need by voice in your own language, AI reads
it, every team that can help is alerted at once, the first to accept goes, and everyone can see it delivered.

**Scope (decided 25 Dec):** disasters and war only, anywhere in the world. Help is given in person
only. Medicines are brought by a nearby medical team that checks the need on the spot. No money, no bills.

## Idea form blurb (Day 1)

> AidNexus is a trust layer for disaster relief. Anyone can post a need by WhatsApp voice note in
> their own language, in a flood, fire, earthquake or war. AI reads it, every NGO that can help is
> alerted at once and the first to accept gets it, and the system tracks it to proof of delivery on a public
> feed. Before a flood, the same engine uses river forecasts to pre-position supplies, and a
> live map shows authorities which areas are being left behind.

## Problem

- Help exists but is badly matched. NGOs crowd the easy-to-reach places; remote ones are missed.
- Two teams drive to the same village while another waits, because nobody sees who already went.
- Donors cannot see what happened to their help, so trust and giving both drop.
- People who most need help often cannot type, and do not speak the language of the form.

Figures to cite (verify each against its source before it goes on a slide): 2022 floods,
about 33 million people affected; 2025 monsoon floods, figures from the UN/UNICEF updates
referenced in the FYP proposal.

## Insight

Verification is the bottleneck. Make it cheap and instant with AI and you can serve small
needs, trust strangers' requests, and route help by need rather than by convenience.

## Why it is different

Existing tools either show information (crisis maps, who-does-what-where reports) or collect
money (crowdfunding with manual case review). Neither decides and closes the loop.

**Line to use: "from crisis map to crisis dispatcher."**

| | Crisis maps | Crowdfunding | AidNexus |
|---|---|---|---|
| Voice intake in local languages | no | no | yes |
| Verifies automatically | no | manual, big cases only | yes, any size |
| Assigns the helper | no | no | yes, with a reason |
| Shows who is unserved | partly | no | yes |
| Acts before the disaster | no | no | yes, from forecasts |
| Proof of delivery | no | sometimes | always |

If a judge names an existing tool (Ushahidi, Sahana, Transparent Hands), agree it exists and
state the row where we differ. Do not claim nothing like this exists.

## Judging criteria (given at the introduction) and where we stand

| Criterion | What we show | Gap to close |
|---|---|---|
| Human centred | Ask by voice in your own language, no app or form to learn; reply in your language; location by pin or just naming your town; personal details never public. | Voice notes not yet tried with real speech. No way for a requester to check status on the web. |
| Actionable | A request ends in a named organisation with a mission and a proof photo, not a dashboard. Runs today. | Not deployed; WhatsApp not yet run against Twilio. |
| Responsible by design | AI reads, rules decide; every decision logged with its reason; humans review doubtful cases; no money handled, medicines only handed over in person by a medical team; exact place shown only to the team that accepts; simulated data labelled; location rounded before it leaves the server. | Accuracy per language not measured yet. Staged or AI-made photos can pass. No data-retention rule. |
| Innovative | Verification cheap enough for small needs; live disaster alerts used as evidence; forecast-driven pre-positioning; closed loop to proof. | Be exact about what exists elsewhere (see table above). |
| Scalable | No country, language, currency or disaster type in the code; a new country is data. Tried on requests from Pakistan, Gaza, China and Turkey. | One SQLite file and a public geocoder: fine for a pilot, state the upgrade path (Postgres, hosted geocoder). Organisations must be onboarded per country. |
| Impact oriented | Unserved needs are visible; time from request to assignment is measured; scenario shows the cost of uncoordinated work. | Scenario is a simulation. No pilot, no real organisation has used it. Say so. |
| Non profit | No fees, no donations handled. Running cost is hosting, messaging and model calls. | Measure cost per need. Decide a licence if open-sourcing. |
| No heavy model training | Uses a hosted multimodal model as is. Nothing trained or fine-tuned. | None. |

## Theme fit

- **Social welfare:** direct. This is the claim to make.
- **Greener environment:** do not claim it. The honest link is climate adaptation: floods are
  how the climate crisis arrives here, and this is how communities cope. Say that once.
- **"Around the world":** the engine has no country in it. Languages, geocoding, live disaster
  alerts and river forecasts are global; channels are web, WhatsApp and SMS. Only the directory
  of organisations is local. Pakistan is the pilot. Shown working on requests from Gaza, Wuhan
  and an earthquake area in Turkey.

## Demo script (3 minutes)

Projector shows `/map` on the left and `/feed` on the right.

1. **Flood (60s).** QR on screen. A judge scans, sends a voice note in Punjabi or Urdu with a
   location. A pin drops, the verification checks tick, and every NGO with a boat is alerted at
   once. Two laptops show two NGOs: one accepts, the other instantly says "Taken by another team".
   Take a photo, mark delivered; the feed post closes with proof.
2. **Fraud (20s).** Send the same photo again from another phone. Flagged as duplicate.
3. **Not only Pakistan, not only floods (50s).** On the feed, filter by War and conflict (Gaza,
   Sudan, Ukraine), then Wildfire (Australia): there a ground rescue team is alerted, not a boat.
4. **Before the flood (30s).** Switch to forecast replay (Aug 2025). Districts turn amber, the
   allocator pre-positions stock. Then switch country to show it runs anywhere.
5. **The number (20s).** Scenario toggle, about 200 seeded needs: NGOs choosing for themselves
   versus AidNexus allocating. Show unserved count and median wait. Say "simulation".

Always have ready: a recorded video of the full run, and the web intake form in case WhatsApp
or the venue network fails.

## Pitch structure

**Round 3 (mentors, picks the top 10 on the idea):** problem in two sentences, the insight,
live demo, the number, what is next. Demo is at least half the time.

**Round 4 (professional judges):** the guide asks for features, scalability, and foreseeable
problems with solutions. Give each its own slide and lead with the problems slide's honesty.

- Features: the four roles and the one engine.
- Scalability: stateless service, country as configuration, cost per verified need (measure it),
  adoption path below.
- Problems and solutions: the table below.

## Adoption path

Start with one district authority, not one hundred NGOs. The authority gets a gap map it does
not have today; NGOs need only WhatsApp to take part. NGOs join because the feed gives them
verified cases and a public track record that brings donors.

## Expected questions

| Question | Answer |
|---|---|
| Why would NGOs join? | Zero install, verified cases handed to them, a track record that attracts donations. Entry is through the district authority. |
| What if the AI is wrong? | AI only reads and explains. Who is alerted is a fixed, auditable rule, and the first to accept goes. Doubtful cases go to a human. Show the accuracy numbers. |
| Fake needs? | Location against flood extent, duplicate photos, repeat requesters, photo compared with the words, human review of doubtful cases. |
| Two NGOs accept at once? | Only one can win: the system handles them one after the other, and the alert closes for the rest. Tested with all of them accepting at the same moment. |
| Nobody accepts? | It stays on the authority's screen as waiting, with how many were alerted. Automatic escalation is not built. |
| How do you handle medicines and bills? | Medicines: a nearby medical team is alerted, checks the need and any prescription in person, and hands them over. We store no prescription. Bills and money: never, so there is no payment to verify or misuse. |
| Staged photos or AI-generated images? | Real risk. Layered checks reduce it; random human audits and no money in the system limit the gain from cheating. Do not claim it is solved. |
| No smartphone or no internet? | One volunteer can file for a village. Roadmap: SMS/USSD and offline sync. Not built; say so. |
| Privacy? | Public feed never shows phone or exact location. All alerted teams see only the area; the exact place goes to the one that accepts, and the authority. |
| How is this different from X? | See the table above. |
| Who pays for it? | Running cost is small (hosting, messaging, model calls). Fund through authority or donor-agency grants; never a cut of donations. |
| Does it work in Sindhi/Pashto? | Give the measured accuracy per language from `eval/`, including the weak ones. |
| Is that result real? | The live demo is real. The 200-need scenario is a simulation on seeded data, and labelled. |

## Evidence to have on a slide

- Extraction accuracy per language on our own recorded test set (40 to 50 voice notes).
- Verification results on a small set of genuine versus tampered or duplicate documents.
- Time from message to assignment, measured live.
- Cost per processed need.

Report the real numbers even where they are weak; a measured weakness with a plan beats an
unmeasured claim.
