import database
from services import evidence_service
from services import work_order_service as orders


def report(wo_id: int) -> dict:
    with database.connect() as db:
        return {
            "work_order": orders.get(db, wo_id),
            "assessment": orders.latest_assessment(db, wo_id),
            "evidence": [{k: v for k, v in e.items() if k != "filename"}
                         for e in evidence_service.listing(db, wo_id, include_removed=True)],
            "reviews": [dict(r) for r in db.execute("SELECT * FROM reviews WHERE work_order_id=? ORDER BY id DESC", (wo_id,))],
            "audit": [dict(r) for r in db.execute(
                "SELECT event,detail,created_at FROM audit_events WHERE work_order_id=? ORDER BY id DESC", (wo_id,))],
            "disclaimer": "Evidence coverage only. This does not certify physical safety or repair quality.",
        }


def dashboard() -> dict:
    with database.connect() as db:
        rows = []
        for w in db.execute("SELECT id,job_id,title,equipment,review_status FROM work_orders ORDER BY id DESC"):
            a = orders.latest_assessment(db, w["id"])
            gaps = sum(1 for i in a["requirements"] if i["gap_request"]) if a and not a["stale"] else 0
            rows.append({**dict(w), "coverage": a["coverage"] if a else None, "stale": bool(a and a["stale"]), "gaps": gaps})
        recent = [dict(r) for r in db.execute(
            "SELECT w.job_id,a.event,a.detail,a.created_at FROM audit_events a "
            "JOIN work_orders w ON w.id=a.work_order_id ORDER BY a.id DESC LIMIT 10")]
    return {"work_orders": rows, "recent": recent}
