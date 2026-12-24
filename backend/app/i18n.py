"""Saved translations of the app's fixed wording, so the screens people see every time are not
re-translated by the model on the fly and can be corrected by hand.

    uv run --env-file .env python -m app.i18n      # translate wording that is new; keeps every existing entry

Give it a JSON list of further phrases as an argument to save those too (for example request
summaries shown in a demo). The result is data/translations.json: {language: {english: translation}}. Edit it freely: a line
that is already there is never overwritten. Text that changes (request summaries, place names) is
still translated when it appears, see /api/translate.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "translations.json"
LANGS = ["Urdu", "Punjabi (Shahmukhi)", "Sindhi", "Pashto",
         "Arabic", "Chinese (Simplified)", "Spanish", "French", "Bengali"]
ENTITY = {"&apos;": "'", "&ldquo;": "\u201c", "&rdquo;": "\u201d", "&amp;": "&"}


def saved() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def wording() -> list[str]:
    """Every piece of fixed text in the web app: text between tags and quoted strings that read
    as words. ponytail: a regex over the source, not a parser; a few non-text strings get in
    (harmless, never looked up) and wording built at run time is left to the live translator."""
    found = {}
    for f in sorted((ROOT / "web" / "app").rglob("*.ts*")):
        src = f.read_text(encoding="utf-8")
        src = re.sub(r'className=(\{`[^`]*`\}|"[^"]*")', "", src)
        pieces = re.findall(r">([^<>{}]+)[<{]", src) + re.findall(r"\}([^<>{}\n]+)[<{]", src)
        pieces += re.findall(r'"([^"\\\n]+)"', src) + re.findall(r"`([^`$\n]+)`", src)
        for p in pieces:
            for k, v in ENTITY.items():
                p = p.replace(k, v)
            p = " ".join(p.split())
            code = re.search(r"[=;{}\[\]<>_/\\@|$`#]|\w-\w+-|^\W*$|^[a-z]+([A-Z.]\w*)+$|^[a-z-]+$|^[A-Z]{2,5}$|"
                             r"^catch |^use client$|Content-Type|localStorage|LayoutProps|\?\? |px-|\\b(border|text|bg)-\\w|^card |shots\\.length|JSON\\.|\\.png|^Aid$|^Nexus$|^AidNexus$", p)
            if re.search(r"[^\W\d_]{2}", p) and not code and p.isascii() | any(ch in p for ch in "\u201c…·"):
                if not re.search(r"bg-brand|\.length|JSON\.|\.png|^card ", p):
                    found[p] = None
    return list(found)


def run():
    import time
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    from .engine import understand
    extra = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")) if len(sys.argv) > 1 else []
    out, words, lock = saved(), list(dict.fromkeys(extra + wording())), Lock()

    def one(job):
        lang, part = job
        for wait in (15, 30, 60, 60, 60, 0):  # models are often overloaded for a while
            try:
                new = understand.translate(lang, part)
                with lock:
                    now = saved()  # read again: a person may have corrected lines meanwhile, and theirs win
                    now[lang] = out[lang] = {**new, **now.get(lang, {})}
                    FILE.write_text(json.dumps(now, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
                return
            except Exception as e:
                print(lang, re.findall(r"quotaId': '([^']+)", str(e)) or str(e)[:80], flush=True)
                time.sleep(wait)

    jobs = []
    for lang in os.environ.get("ONLY", ",".join(LANGS)).split(","):
        todo = [w for w in words if w not in out.setdefault(lang, {})]
        jobs += [(lang, todo[i:i + 30]) for i in range(0, len(todo), 30)]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, jobs))
    for lang in LANGS:
        print(lang, sum(w in out[lang] for w in words), "of", len(words), flush=True)


if __name__ == "__main__":
    run()
