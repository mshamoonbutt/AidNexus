# Strategy

## One line

AidNexus is a trust layer for welfare: post a need by voice in your own language, AI verifies
it, the best-placed helper is dispatched, and everyone can see it delivered.

## Idea form blurb (Day 1)

> AidNexus is a trust layer for welfare. Anyone can post a need by WhatsApp voice note in
> their own language, whether medicines for a patient or rescue in a flood. AI verifies it,
> matches it to the best-placed NGO or donor, and tracks it to proof of delivery on a public
> feed. Before a flood, the same engine uses river forecasts to pre-position supplies, and a
> live map shows authorities which areas are being left behind.

## Problem

- Help exists but is badly matched. NGOs crowd the easy-to-reach places; remote ones are missed.
- Small needs go unserved. Checking a Rs 3,000 medicine bill by hand costs more than the bill,
  so platforms only verify big cases.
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
| Responsible by design | AI reads, rules decide; every decision logged with its reason; humans review doubtful and high-value cases; no money handled; simulated data labelled; location rounded before it leaves the server. | Accuracy per language not measured yet. Staged or AI-made photos can pass. No data-retention rule. |
| Innovative | Verification cheap enough for small needs; live disaster alerts used as evidence; forecast-driven pre-positioning; closed loop to proof. | Be exact about what exists elsewhere (see table above). |
| Scalable | No country, language, currency or disaster type in the code; a new country is data. Tried on requests from Pakistan, Gaza, China and Turkey. | One SQLite file and a public geocoder: fine for a pilot, state the upgrade path (Postgres, hosted geocoder). Organisations must be onboarded per country. |
| Impact oriented | Unserved needs are visible; time from request to assignment is measured; scenario shows the cost of uncoordinated work. | Scenario is a simulation. No pilot, no real organisation has used it. Say so. |
| Non profit | No fees, no cut of donations, money goes to the vendor. Running cost is hosting, messaging and model calls. | Measure cost per need. Decide a licence if open-sourcing. |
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
   location. A pin drops, the verification checks tick, an NGO is assigned with its reason,
   Sadia's phone (as the NGO) buzzes with the mission. Reply "done" with a photo; the feed post
   closes with proof.
2. **Fraud (20s).** Send the same photo again from another phone. Flagged as duplicate.
3. **Medicine (50s).** Voice note plus prescription photo and pharmacy bill. AI lists the
   medicines, matches bill to prescription, posts to the feed. Pledge from a laptop; payment is
   marked as going to the pharmacy. Receipt photo closes it.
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
| What if the AI is wrong? | AI only reads and explains. Allocation is a deterministic, auditable score. Low confidence or high value goes to a human. Show the accuracy numbers. |
| Fake needs? | Location against flood extent, duplicate photos, repeat requesters, prescription-to-bill match, payment to vendor only, human review above a threshold. |
| Staged photos or AI-generated images? | Real risk. Layered checks reduce it; random human audits and vendor-only payment limit the gain from cheating. Do not claim it is solved. |
| No smartphone or no internet? | One volunteer can file for a village. Roadmap: SMS/USSD and offline sync. Not built; say so. |
| Privacy? | Public feed never shows phone or exact location. Exact data only to the assigned organisation and the authority. |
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
