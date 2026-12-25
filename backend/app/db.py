"""SQLite store. ponytail: single-writer SQLite on a volume; move to Postgres when one box is not enough."""
import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS needs (
  id INTEGER PRIMARY KEY, created_at REAL, channel TEXT, phone TEXT,
  category TEXT, summary_en TEXT, original_text TEXT DEFAULT '', language TEXT,
  people_count INTEGER DEFAULT 1, urgency INTEGER DEFAULT 3,
  lat REAL, lng REAL, district TEXT, country TEXT, status TEXT, verification TEXT, scenario TEXT, track TEXT);
CREATE TABLE IF NOT EXISTS media (
  id INTEGER PRIMARY KEY, need_id INTEGER REFERENCES needs(id), path TEXT, kind TEXT,
  mime TEXT, phash TEXT);
CREATE TABLE IF NOT EXISTS orgs (
  id INTEGER PRIMARY KEY, name TEXT, type TEXT, verified INTEGER DEFAULT 1, phone TEXT,
  city TEXT, country TEXT, about TEXT DEFAULT '', key_hash TEXT, lat REAL, lng REAL);
CREATE TABLE IF NOT EXISTS resources (
  id INTEGER PRIMARY KEY, org_id INTEGER REFERENCES orgs(id), kind TEXT, capacity INTEGER,
  capacity_used INTEGER DEFAULT 0, lat REAL, lng REAL, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS assignments (
  id INTEGER PRIMARY KEY, need_id INTEGER REFERENCES needs(id),
  resource_id INTEGER REFERENCES resources(id), org_id INTEGER REFERENCES orgs(id),
  units INTEGER, cost REAL, reason TEXT, status TEXT, created_at REAL, done_at REAL);
CREATE UNIQUE INDEX IF NOT EXISTS one_team_per_need ON assignments(need_id)
  WHERE status IN ('accepted','done');
CREATE TABLE IF NOT EXISTS area_reports (
  id INTEGER PRIMARY KEY, created_at REAL, lat REAL, lng REAL, place TEXT, country TEXT, kind TEXT, note TEXT,
  reporter TEXT, confirmed INTEGER DEFAULT 0, scenario TEXT);
CREATE TABLE IF NOT EXISTS translations (lang TEXT, src TEXT, dst TEXT, PRIMARY KEY (lang, src));
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, need_id INTEGER, at REAL, actor TEXT, type TEXT, detail TEXT);
"""


@contextmanager
def db():
    path = Path(os.environ.get("DB_PATH", "var/aidnexus.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()


def init():
    with db() as c:
        c.executescript(SCHEMA)
        if "country" not in [r["name"] for r in c.execute("PRAGMA table_info(area_reports)")]:
            c.execute("ALTER TABLE area_reports ADD COLUMN country TEXT")  # databases made before 25 Dec


def event(c, need_id, actor, type_, detail=""):
    c.execute("INSERT INTO events (need_id, at, actor, type, detail) VALUES (?,?,?,?,?)",
              (need_id, time.time(), actor, type_, detail))


def set_status(c, need_id, status, actor, detail=""):
    """The only place a need's status changes, so every change is in the audit trail."""
    c.execute("UPDATE needs SET status=? WHERE id=?", (status, need_id))
    event(c, need_id, actor, f"status:{status}", detail)


def need(c, need_id):
    r = c.execute("SELECT * FROM needs WHERE id=?", (need_id,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["verification"] = json.loads(d["verification"]) if d["verification"] else None
    return d
