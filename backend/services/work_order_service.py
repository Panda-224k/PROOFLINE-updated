import json
import sqlite3

from fastapi import HTTPException

import database
from schemas.work_order import WorkOrderIn


def create(data: WorkOrderIn) -> int:
    with database.connect() as db:
        try:
            wo_id = db.execute(
                "INSERT INTO work_orders(job_id,title,equipment,description,created_at) VALUES(?,?,?,?,?)",
                (data.job_id, data.title, data.equipment, data.description, database.now())).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, f"Job ID {data.job_id} already exists")
        for n, r in enumerate(data.requirements, 1):
            db.execute("INSERT INTO requirements VALUES(?,?,?,?,?)",
                       (wo_id, f"REQ-{n:02d}", r.description, r.expected_value.strip(), r.photo_instruction))
        database.audit(db, wo_id, "Work order created", data.job_id)
    return wo_id


def get(db, wo_id: int) -> dict:
    row = db.execute("SELECT * FROM work_orders WHERE id=?", (wo_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Work order not found")
    wo = dict(row)
    wo["requirements"] = [dict(r) for r in db.execute(
        "SELECT req_id,description,expected_value,photo_instruction FROM requirements "
        "WHERE work_order_id=? ORDER BY req_id", (wo_id,))]
    return wo


def latest_assessment(db, wo_id: int) -> dict | None:
    row = db.execute("SELECT * FROM assessments WHERE work_order_id=? ORDER BY id DESC LIMIT 1", (wo_id,)).fetchone()
    if not row:
        return None
    wo_version = db.execute("SELECT evidence_version FROM work_orders WHERE id=?", (wo_id,)).fetchone()[0]
    return {**json.loads(row["result"]), "assessment_id": row["id"], "model": row["model"],
            "analyzed_at": row["created_at"], "stale": row["evidence_version"] != wo_version}
