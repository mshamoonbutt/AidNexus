"""One multimodal model call turns a voice note, photos and text into a structured need.

The model reads and describes. It never decides who helps: see allocate.py.
"""
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

# Tried in order; the next one is used if a call fails or times out. Checked on 23 Dec 2026:
# the 3.5 to 3.8 non-lite Flash models returned 504 timeouts on our key, these two answered.
MODELS = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite,gemini-2.5-flash").split(",")
MODEL = MODELS[0]
TIMEOUT_MS = 45_000  # a stuck call must not leave a person waiting with no reply

PROMPT = """You are the intake step of a welfare and disaster-relief coordination system used in
any country. You receive a person's request for help: text and/or a voice note in any language
or mix of languages, and possibly photos (damage, a prescription, a pharmacy bill).
Fill the schema.
- language: the main language of the request, in English (e.g. Urdu, Arabic, Mandarin).
- original_text: a faithful transcript of the voice note plus any text, in the original language.
- summary_en: one or two plain English sentences saying what is needed. Do NOT include names,
  phone numbers, ID numbers or street addresses.
- category: rescue (people in danger, need evacuation), shelter, food (food or water),
  medical (medicines, treatment, medical bills), transport, other.
- urgency: 1 (can wait days) to 5 (life at risk now).
- people_count: people who need the help; 1 if unclear.
- amount and currency: only when a specific money amount is needed (e.g. a bill total); the
  currency as a 3-letter ISO code (PKR, USD, ILS, CNY...). Otherwise both null.
- place_name: the town, village or area the person says they are in, with the country if you
  can tell, e.g. "Khan Yunis, Gaza". Null if they do not say.
- help_coming: the sentence "Help is on the way." translated into the person's own language
  and script.
- photo_matches_claim: true if the photos plausibly show what the request describes, false if
  they clearly do not, null if there are no photos. Explain briefly in photo_note.
- If a prescription and/or bill is shown: list prescription_items (medicine names), bill_items
  with prices, bill_total, and bill_matches_prescription (every billed item is on the
  prescription). Leave these empty/null otherwise.
Do not guess facts that are not in the input."""


class BillItem(BaseModel):
    name: str
    price: float


class Understanding(BaseModel):
    language: str
    original_text: str
    summary_en: str
    category: Literal["rescue", "shelter", "food", "medical", "transport", "other"]
    urgency: int = Field(ge=1, le=5)
    people_count: int = Field(default=1, ge=1)
    amount: float | None = None
    currency: str | None = None
    place_name: str | None = None
    help_coming: str = "Help is on the way."
    photo_matches_claim: bool | None = None
    photo_note: str | None = None
    prescription_items: list[str] = []
    bill_items: list[BillItem] = []
    bill_total: float | None = None
    bill_matches_prescription: bool | None = None


def understand(text: str, media: list[tuple[str, str]]) -> Understanding:
    """media: (path, mime) pairs. Raises on a missing key, a model error or invalid output."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                          http_options=types.HttpOptions(timeout=TIMEOUT_MS))
    parts = [types.Part.from_bytes(data=Path(p).read_bytes(), mime_type=m) for p, m in media]
    error = None
    for model in MODELS:
        try:
            resp = client.models.generate_content(
                model=model.strip(),
                contents=[*parts, PROMPT + "\n\nText from the person: " + (text or "(none)")],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", response_schema=Understanding))
            return Understanding.model_validate_json(resp.text)
        except Exception as e:  # try the next model
            error = e
    raise error
