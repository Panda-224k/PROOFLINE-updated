import database
from services import evidence_service
from services import work_order_service as orders


def _integrity_summary(evidence: list[dict]) -> dict:
    active = [e for e in evidence if not e["removed"]]
    groups: dict[str, list[str]] = {}
    for e in active:
        if e["sha256"]:
            groups.setdefault(e["sha256"], []).append(e["image_id"])
    dup_groups = [ids for ids in groups.values() if len(ids) > 1]
    quality_flagged = [e["image_id"] for e in active if e["quality_warnings"]]
    return {
        "active_count": len(active),
        "duplicate_groups": dup_groups,
        "duplicate_count": sum(len(g) - 1 for g in dup_groups),
        "quality_warning_count": len(quality_flagged),
        "quality_flagged_ids": quality_flagged,
        "note": "SHA-256 fingerprints identify identical processed file bytes only. They do not prove photograph authenticity, capture location, or capture time. This system is not tamper-proof.",
    }


def _group_activity(rows: list[dict]) -> list[dict]:
    """Collapse repeated 'Evidence requested' rows per work order into a single summary entry."""
    grouped: list[dict] = []
    for r in rows:
        if (grouped and r["event"] == "Evidence requested"
                and grouped[-1]["event"] == "Evidence requested"
                and grouped[-1]["job_id"] == r["job_id"]):
            g = grouped[-1]
            g["count"] += 1
            req_id = r["detail"].split(":", 1)[0].strip()
            if req_id and req_id not in g["items"]:
                g["items"].append(req_id)
            g["detail"] = f"{g['count']} items: {', '.join(g['items'])}"
        else:
            item = dict(r)
            if r["event"] == "Evidence requested":
                req_id = r["detail"].split(":", 1)[0].strip()
                item["count"] = 1
                item["items"] = [req_id] if req_id else []
                item["detail"] = f"1 item: {req_id}" if req_id else r["detail"]
            else:
                item["count"] = 1
                item["items"] = []
            grouped.append(item)
    return grouped[:12]


def report(wo_id: int) -> dict:
    with database.connect() as db:
        history = orders.assessment_history(db, wo_id)
        timeline = orders.resolution_timeline(db, wo_id, history)
        evidence = [{k: v for k, v in e.items() if k != "filename"}
                    for e in evidence_service.listing(db, wo_id, include_removed=True)]
        compact_history = [
            {
                "assessment_id": h["assessment_id"],
                "model": h["model"],
                "evidence_version": h["evidence_version"],
                "analyzed_at": h["analyzed_at"],
                "coverage": h["coverage"],
                "overall_status": h["overall_status"],
                "image_count": len(h["evidence_snapshot"]) if h["evidence_snapshot"] is not None else None,
                "statuses": {r["requirement_id"]: r["status"] for r in h["requirements"]},
            }
            for h in reversed(history)
        ]
        return {
            "work_order": orders.get(db, wo_id),
            "assessment": orders.latest_assessment(db, wo_id),
            "history": compact_history,
            "timeline": timeline,
            "evidence": evidence,
            "integrity": _integrity_summary(evidence),
            "reviews": [dict(r) for r in db.execute("SELECT * FROM reviews WHERE work_order_id=? ORDER BY id DESC", (wo_id,))],
            "audit": [dict(r) for r in db.execute(
                "SELECT event,detail,created_at FROM audit_events WHERE work_order_id=? ORDER BY id DESC", (wo_id,))],
            "disclaimer": "Evidence coverage only. This does not certify physical safety or repair quality. File hashes do not prove photo authenticity, capture time, or location.",
        }


def dashboard() -> dict:
    with database.connect() as db:
        rows = []
        status_totals = {"SUPPORTED": 0, "MISMATCH": 0, "MISSING": 0, "UNCLEAR": 0}
        duplicate_alerts = 0
        quality_warnings = 0
        total_images = 0
        for w in db.execute("SELECT id,job_id,title,equipment,review_status FROM work_orders ORDER BY id DESC"):
            a = orders.latest_assessment(db, w["id"])
            ev = evidence_service.listing(db, w["id"], include_removed=False)
            total_images += len(ev)
            wo_integrity = _integrity_summary(ev)
            duplicate_alerts += wo_integrity["duplicate_count"]
            quality_warnings += wo_integrity["quality_warning_count"]
            gaps = 0
            wo_statuses = None
            if a and not a["stale"]:
                wo_statuses = {"SUPPORTED": 0, "MISMATCH": 0, "MISSING": 0, "UNCLEAR": 0}
                for i in a["requirements"]:
                    if i["gap_request"]:
                        gaps += 1
                    st = i["status"]
                    if st in status_totals:
                        status_totals[st] += 1
                        wo_statuses[st] += 1
            rows.append({
                **dict(w),
                "coverage": a["coverage"] if a else None,
                "stale": bool(a and a["stale"]),
                "gaps": gaps,
                "image_count": len(ev),
                "duplicate_count": wo_integrity["duplicate_count"],
                "quality_warning_count": wo_integrity["quality_warning_count"],
                "status_counts": wo_statuses,
            })
        raw_recent = [dict(r) for r in db.execute(
            "SELECT w.job_id,a.event,a.detail,a.created_at FROM audit_events a "
            "JOIN work_orders w ON w.id=a.work_order_id ORDER BY a.id DESC LIMIT 40")]
        stats = {
            "total_orders": len(rows),
            "pending_reviews": sum(1 for w in rows if w["review_status"] == "PENDING_REVIEW"),
            "approved_orders": sum(1 for w in rows if w["review_status"] == "APPROVED"),
            "open_gaps": sum(w["gaps"] for w in rows),
            "total_images": total_images,
            "duplicate_alerts": duplicate_alerts,
            "quality_warnings": quality_warnings,
            "status_counts": status_totals,
        }
    return {"work_orders": rows, "recent": _group_activity(raw_recent), "stats": stats}
