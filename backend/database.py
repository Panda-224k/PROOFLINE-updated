import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS work_orders(
  id INTEGER PRIMARY KEY, job_id TEXT UNIQUE NOT NULL, title TEXT NOT NULL, equipment TEXT NOT NULL,
  description TEXT NOT NULL, completion_notes TEXT NOT NULL DEFAULT '',
  review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW', next_image INTEGER NOT NULL DEFAULT 1,
  evidence_version INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS requirements(
  work_order_id INTEGER NOT NULL REFERENCES work_orders(id), req_id TEXT NOT NULL, description TEXT NOT NULL,
  expected_value TEXT NOT NULL, photo_instruction TEXT NOT NULL, PRIMARY KEY(work_order_id, req_id));
CREATE TABLE IF NOT EXISTS evidence(
  id INTEGER PRIMARY KEY, work_order_id INTEGER NOT NULL REFERENCES work_orders(id), image_id TEXT NOT NULL,
  filename TEXT NOT NULL, original_name TEXT NOT NULL, tags TEXT NOT NULL, removed INTEGER NOT NULL DEFAULT 0,
  uploaded_at TEXT NOT NULL, sha256 TEXT NOT NULL DEFAULT '', width INTEGER, height INTEGER,
  file_size INTEGER, quality_warnings TEXT NOT NULL DEFAULT '[]',
  UNIQUE(work_order_id, image_id));
CREATE TABLE IF NOT EXISTS assessments(
  id INTEGER PRIMARY KEY, work_order_id INTEGER NOT NULL REFERENCES work_orders(id), model TEXT NOT NULL,
  evidence_version INTEGER NOT NULL, result TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews(
  id INTEGER PRIMARY KEY, work_order_id INTEGER NOT NULL REFERENCES work_orders(id),
  assessment_id INTEGER REFERENCES assessments(id), decision TEXT NOT NULL, reviewer TEXT NOT NULL,
  comment TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_events(
  id INTEGER PRIMARY KEY, work_order_id INTEGER NOT NULL REFERENCES work_orders(id),
  event TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(config.DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


EVIDENCE_MIGRATIONS = [
    ("sha256", "TEXT NOT NULL DEFAULT ''"),
    ("width", "INTEGER"),
    ("height", "INTEGER"),
    ("file_size", "INTEGER"),
    ("quality_warnings", "TEXT NOT NULL DEFAULT '[]'"),
]


def _migrate(db):
    cols = {r[1] for r in db.execute("PRAGMA table_info(evidence)")}
    for name, ddl in EVIDENCE_MIGRATIONS:
        if name not in cols:
            db.execute(f"ALTER TABLE evidence ADD COLUMN {name} {ddl}")


def init():
    with connect() as db:
        db.executescript(SCHEMA)
        _migrate(db)


def audit(db, wo_id: int, event: str, detail: str = ""):
    db.execute("INSERT INTO audit_events(work_order_id,event,detail,created_at) VALUES(?,?,?,?)",
               (wo_id, event, detail, now()))
