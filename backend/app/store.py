"""Uploaded files. ponytail: local disk on the app volume; move to object storage for more than one box."""
import os
import uuid
from pathlib import Path

from .engine import verify

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES = 5
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "audio/ogg": ".ogg",
       "audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/aac": ".aac", "audio/wav": ".wav",
       "audio/webm": ".webm", "audio/amr": ".amr"}


def allowed(mime):
    return mime.split(";")[0].strip() in EXT


def save(data: bytes, mime: str) -> str:
    """Names are generated here; nothing from the sender ends up in a path."""
    root = Path(os.environ.get("UPLOAD_DIR", "var/uploads"))
    root.mkdir(parents=True, exist_ok=True)
    path = root / (uuid.uuid4().hex + EXT[mime.split(";")[0].strip()])
    path.write_bytes(data)
    return str(path)


def attach(c, need_id, media, kind="need"):
    for path, mime in media:
        phash = None
        if mime.startswith("image/"):
            try:
                phash = verify.dhash(path)
            except Exception:
                continue  # not a readable image; drop it
        c.execute("INSERT INTO media (need_id, path, kind, mime, phash) VALUES (?,?,?,?,?)",
                  (need_id, path, kind, mime.split(";")[0].strip(), phash))
