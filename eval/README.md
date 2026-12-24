# Accuracy check

Numbers on the slides come from here, not from impressions.

1. Record 10 or more short voice notes per language (Urdu, Punjabi, Sindhi, Pashto) asking for
   help: vary the category, number of people and urgency. Save them in `notes/`
   (WhatsApp voice notes are `.ogg`; `.m4a`, `.mp3`, `.wav` also work).
2. Add one entry per note to `cases.json` (format at the top of `run_eval.py`). Write the
   expected answer **before** running, so the model's output does not influence it.
3. `cd backend && uv run --env-file .env python ../eval/run_eval.py`
4. `results.md` has accuracy per language and every miss. Report the weak languages too.

Recordings of real people are personal data: use your own voices, and keep `notes/` out of
the public repo if anyone else's voice is in it.
