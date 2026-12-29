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
            "evidence_version": row["evidence_version"], "analyzed_at": row["created_at"],
            "stale": row["evidence_version"] != wo_version}


def assessment_history(db, wo_id: int) -> list[dict]:
    """Chronological list of stored assessments for a work order."""
    rows = db.execute("SELECT * FROM assessments WHERE work_order_id=? ORDER BY id ASC", (wo_id,)).fetchall()
    out = []
    for row in rows:
        data = json.loads(row["result"])
        out.append({
            "assessment_id": row["id"],
            "model": row["model"],
            "evidence_version": row["evidence_version"],
            "analyzed_at": row["created_at"],
            "coverage": data["coverage"],
            "overall_status": data["overall_status"],
            "evidence_snapshot": data.get("evidence_snapshot"),
            "requirements": data["requirements"],
        })
    return out


def resolution_timeline(db, wo_id: int, history: list[dict] | None = None) -> dict | None:
    """Compare the previous stored assessment against the latest one."""
    hist = history if history is not None else assessment_history(db, wo_id)
    if len(hist) < 2:
        return None
    prev, curr = hist[-2], hist[-1]
    prev_map = {r["requirement_id"]: r for r in prev["requirements"]}
    curr_map = {r["requirement_id"]: r for r in curr["requirements"]}
    if prev["evidence_snapshot"] is not None and curr["evidence_snapshot"] is not None:
        new_images = [i for i in curr["evidence_snapshot"] if i not in set(prev["evidence_snapshot"])]
    else:
        rows = db.execute(
            "SELECT image_id FROM evidence WHERE work_order_id=? AND uploaded_at > ? AND uploaded_at <= ? ORDER BY id",
            (wo_id, prev["analyzed_at"], curr["analyzed_at"])).fetchall()
        new_images = [r["image_id"] for r in rows]

    changes = []
    resolved = []
    unresolved = []
    for req_id, c in curr_map.items():
        p_status = prev_map.get(req_id, {}).get("status")
        c_status = c["status"]
        if p_status != "SUPPORTED" and c_status == "SUPPORTED":
            outcome = "resolved"
            resolved.append(req_id)
        elif p_status == "SUPPORTED" and c_status != "SUPPORTED":
            outcome = "regressed"
            unresolved.append(req_id)
        elif p_status != c_status:
            outcome = "changed"
            if c_status != "SUPPORTED":
                unresolved.append(req_id)
        else:
            outcome = "unchanged"
            if c_status != "SUPPORTED":
                unresolved.append(req_id)
        changes.append({
            "requirement_id": req_id,
            "description": c.get("description", ""),
            "previous_status": p_status,
            "current_status": c_status,
            "outcome": outcome,
        })
    return {
        "previous_assessment_id": prev["assessment_id"],
        "current_assessment_id": curr["assessment_id"],
        "previous_analyzed_at": prev["analyzed_at"],
        "current_analyzed_at": curr["analyzed_at"],
        "previous_coverage": prev["coverage"],
        "current_coverage": curr["coverage"],
        "new_image_ids": new_images,
        "changes": changes,
        "resolved": resolved,
        "unresolved": unresolved,
    }
