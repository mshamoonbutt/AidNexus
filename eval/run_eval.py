"""Measure the understand step on our own recorded notes, per language.

  cd backend && uv run --env-file .env python ../eval/run_eval.py

Reads eval/cases.json, writes eval/results.md. Each case:
  {"id": "ur_01", "language": "Urdu", "files": ["notes/ur_01.ogg"], "text": "",
   "expect": {"category": "rescue", "people_count": 4, "urgency": 5}}
Only the fields present in "expect" are scored. Urgency counts as right within 1 point.
"""
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
MIME = {".ogg": "audio/ogg", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


NOTE = ("Expected answers were written and committed before the run. The requests are written text made up for this test, "
        "not voice notes and not checked by native speakers, so this is a small check, not proof for every language.")


def score(expect: dict, got: dict) -> dict:
    out = {}
    for field, want in expect.items():
        have = got.get(field)
        out[field] = have is not None and (abs(have - want) <= 1 if field == "urgency" else have == want)
    return out


def table(rows: list[tuple[str, dict]]) -> str:
    """rows: (language, score dict). Returns a markdown table of accuracy per language and field."""
    by = defaultdict(lambda: defaultdict(list))
    for lang, s in rows:
        for field, ok in s.items():
            by[lang][field].append(ok)
            by["All"][field].append(ok)
    fields = sorted({f for lang in by.values() for f in lang})
    lines = ["| Language | Requests | " + " | ".join(fields) + " |", "|---|---|" + "---|" * len(fields)]
    for lang in sorted(by, key=lambda x: (x == "All", x)):
        n = max(len(v) for v in by[lang].values())
        cells = [f"{sum(by[lang][f])}/{len(by[lang][f])}" if by[lang][f] else "-" for f in fields]
        lines.append(f"| {lang} | {n} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main():
    sys.path.insert(0, str(HERE.parent / "backend"))
    from app.engine.understand import MODEL, understand
    rows, failures = [], []
    for case in json.loads((HERE / "cases.json").read_text(encoding="utf-8")):
        time.sleep(3)  # free tier: about 15 calls a minute
        media = [(str(HERE / f), MIME[Path(f).suffix.lower()]) for f in case.get("files", [])]
        try:
            got = understand(case.get("text", ""), media).model_dump()
        except Exception as e:
            failures.append(f"- {case['id']}: {e}")
            got = {}
        s = score(case["expect"], got)
        rows.append((case["language"], s))
        if not all(s.values()):
            failures.append(f"- {case['id']}: expected {case['expect']}, got "
                            f"{ {k: got.get(k) for k in case['expect']} } | {got.get('summary_en', '')}")
    report = (f"# Understanding accuracy\n\nModel: `{MODEL}` (the next in the list if it is busy). {len(rows)} requests, "
              f"{sum(all(s.values()) for _, s in rows)} right on every field. {NOTE}\n\n{table(rows)}\n")
    if failures:
        report += "\n## Misses\n\n" + "\n".join(failures) + "\n"
    (HERE / "results.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
