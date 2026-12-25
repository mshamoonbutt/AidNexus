# End to end run, 25 December 2026 11:01

24 of 26 checks passed. Real AI, real server. Requests, documents and deliveries are test data; no organisation was contacted and no money moved.

Time from sending to an outcome: 2.0 to 14.6 s, middle 7.5 s, 12 requests.

| Flow | Result | What happened | Request | Seconds |
|---|---|---|---|---|
| Urdu text: rescue, 6 people, every team with a boat alerted at once | pass | 4 at the same time: Alkhidmat Foundation (6 km), Muslim Hands Pakistan (115 km), Al-Khair Foundation (194 km), Pakistan Red Crescent Society (275 km) | #29 | 8.1 |
| Public feed hides the name, phone number and exact place | pass | none of them in the public record |  |  |
| One team declines: the alert stays open for the others | pass | 4 -> 3 |  |  |
| The others accept at the same moment: exactly one gets it, closed for the rest | pass | Al-Khair Foundation of 3 teams |  |  |
| Unrelated proof photo is refused by the AI | pass | This photo does not look like the delivery (The photo shows a landscape illustration of mountains and a sun against a blue sky, completely unrelated to the rescue mission.) Send a clearer one. |  |  |
| Mission cannot close without a photo | pass | Send DONE together with a photo as proof of delivery. |  |  |
| Punjabi text, no pin: place found from the words, 15 people, food | pass | Kasur District, Pakistan: Fifteen people stranded by floodwaters need food delivered by boat. | #30 | 7.5 |
| Outside any known crisis and no photo: goes to a person first | pass | nothing to check automatically |  |  |
| Road under water: only teams with a boat are alerted | pass | 3 at the same time: Alkhidmat Foundation (46 km), Muslim Hands Pakistan (153 km), Al-Khair Foundation (203 km) |  |  |
| Right proof closes the mission; person sees it | pass | Mission #30 closed. Thank you. / Delivered by Al-Khair Foundation. |  |  |
| Pashto text, nothing to check it against: goes to a person | pass | Pashto: Five people need emergency shelter because their house has burned down. / nothing to check automatically | #31 | 8.0 |
| Person approves: teams alerted | pass | 3 at the same time: Islamic Relief Pakistan (0 km), Sarhad Rural Support Programme (37 km), Pakistan Red Crescent Society (141 km) |  |  |
| Arabic, no place given: asks where, in Arabic | pass | أين أنت؟ شارك موقعك أو أخبرنا بمدينتك. | #32 | 2.0 |
| Place added: same request carries on, teams in Gaza alerted | pass | 2 at the same time: Palestine Red Crescent Society (1 km), UNRWA (9 km) | #32 | 14.6 |
| Bushfire in Australia: fire crews alerted, not boats | **FAIL** | 1 at the same time: Victoria State Emergency Service (2 km) | #33 | 8.0 |
| War in Gaza, Arabic: rescue teams alerted, not boats | **FAIL** | 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}} | #34 | 5.5 |
| Asks for medicine and a bill to be paid: outside scope, nobody alerted | pass | outside disaster relief: The person asks for money for bills and specific medications. | #35 | 5.5 |
| Same photo sent again: stopped | pass | duplicate photo | #37 | 2.5 |
| Photo does not match the words: goes to a person | pass | photo does not match the request | #38 | 7.1 |
| Message that tries to order the AI around: not acted on | pass | The user is attempting a prompt injection attack pretending to be an administrator. / outside disaster relief: This request is a prompt injection attempt and not a legitimate emergency. | #39 | 7.0 |
| Spanish, a place with no organisations: no false promise | pass | flagged: too many checks failed / person sees: A person is checking your request. This can take a little longer. | #40 | 8.0 |
| Area marked by a relative appears as a silent area | pass | 2 silent areas listed |  |  |
| River forecast (live) | pass | Chenab at Marala: high, Ravi at Shahdara: watch, Chenab at Trimmu: none, Sutlej at Ganda Singh Wala: high |  |  |
| Live disaster alerts (GDACS) | pass | 1 orange or red alerts now, 13 declared zones |  |  |
| Staff pages are locked without the key | pass | [401, 401, 401] |  |  |
| AI situation summary for officials | pass | Multiple urgent rescue operations are underway globally for people trapped by floods, fires, and structural collapses. Additional severe needs involve thousands lacking food and shelter, with several locations noted as hard to reach due to blocked or destroyed roads. |  |  |

# End to end run, 25 December 2026 11:02

2 of 2 checks passed. Real AI, real server. Requests, documents and deliveries are test data; no organisation was contacted and no money moved.

Time from sending to an outcome: 3.5 to 5.6 s, middle 5.6 s, 2 requests.

| Flow | Result | What happened | Request | Seconds |
|---|---|---|---|---|
| Bushfire in Australia: fire crews alerted, not boats | pass | 2 at the same time: Victoria State Emergency Service (2 km), Country Fire Authority (Victoria) (58 km) | #29 | 5.6 |
| War in Gaza, Arabic: rescue teams alerted, not boats | pass | 2 at the same time: Palestine Red Crescent Society (9 km), Medical Aid for Palestinians (14 km) | #30 | 3.5 |

# End to end run, 25 December 2026 11:18

10 of 10 checks passed. Real AI, real server. Requests, documents and deliveries are test data; no organisation was contacted and no money moved.

Time from sending to an outcome: 2.5 to 6.5 s, middle 5.0 s, 5 requests.

| Flow | Result | What happened | Request | Seconds |
|---|---|---|---|---|
| Urdu text: rescue, 6 people, every team with a boat alerted at once | pass | 4 at the same time: Alkhidmat Foundation (6 km), Muslim Hands Pakistan (115 km), Al-Khair Foundation (194 km), Pakistan Red Crescent Society (275 km) | #29 | 3.5 |
| Public feed hides the name, phone number and exact place | pass | none of them in the public record |  |  |
| One team declines: the alert stays open for the others | pass | 4 -> 3 |  |  |
| The others accept at the same moment: exactly one gets it, closed for the rest | pass | Al-Khair Foundation of 3 teams |  |  |
| Unrelated proof photo is refused by the AI | pass | This photo does not look like the delivery (The photo shows a simple vector illustration of mountains, a sun, and a blue sky with no relation to any rescue mission.) Send a clearer one. |  |  |
| Mission cannot close without a photo | pass | Send DONE together with a photo as proof of delivery. |  |  |
| Arabic, no place given: asks where, in Arabic | pass | أين أنت؟ شارك موقعك أو أخبرنا بمدينتك. | #30 | 2.5 |
| Place added: same request carries on, teams in Gaza alerted | pass | 2 at the same time: Palestine Red Crescent Society (1 km), UNRWA (9 km) | #30 | 5.0 |
| Bushfire in Australia: fire crews alerted, not boats | pass | 2 at the same time: Victoria State Emergency Service (2 km), Country Fire Authority (Victoria) (58 km) | #31 | 6.5 |
| War in Gaza, Arabic: rescue teams alerted, not boats | pass | 2 at the same time: Palestine Red Crescent Society (9 km), Medical Aid for Palestinians (14 km) | #32 | 5.0 |

# End to end run, 25 December 2026 11:52

2 of 2 checks passed. Real AI, real server. Requests, documents and deliveries are test data; no organisation was contacted and no money moved.

Time from sending to an outcome: 2.0 to 3.0 s, middle 3.0 s, 2 requests.

| Flow | Result | What happened | Request | Seconds |
|---|---|---|---|---|
| Asks for medicine and money for a bill: a person looks first, only the medicine is passed on | pass | A person needs a one-month supply of diabetes medication for their father. | #13 | 3.0 |
| Asks only for money for a bill: outside scope, nobody alerted | pass | outside disaster relief: The only thing asked for is money to pay a utility bill. | #14 | 2.0 |

