import json
import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

import config
import database
from schemas.evidence import ReviewIn
from schemas.work_order import WorkOrderIn
from services import evidence_service, mapping_service, report_service
from services import work_order_service as orders

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
config.log_config()
database.init()
evidence_service.backfill_metadata()
app = FastAPI(title="PROOFLINE")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_origin_regex=config.CORS_ORIGIN_REGEX,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    # Says whether a key exists, not whether Gemma is reachable. preflight.py tests that.
    return {
        "ok": True,
        "model": config.MODEL,
        "fallback_model": config.FALLBACK_MODEL or None,
        "image_mode": config.IMAGE_MODE,
        "max_model_image_dim": config.MAX_MODEL_IMAGE_DIM,
        "allowed_models": list(config.SUPPORTED_GEMMA_MODELS),
        "key_configured": config.key_configured(),
    }


@app.get("/api/work-orders")
def list_orders():
    return report_service.dashboard()


@app.post("/api/work-orders", status_code=201)
def create_order(data: WorkOrderIn):
    return {"id": orders.create(data)}


@app.get("/api/work-orders/{wo_id}")
def get_order(wo_id: int):
    with database.connect() as db:
        return orders.get(db, wo_id)


@app.post("/api/work-orders/{wo_id}/evidence", status_code=201)
def upload(wo_id: int, files: list[UploadFile] = File(...), tags: str = Form(...), notes: str | None = Form(None)):
    try:
        groups = json.loads(tags)
        assert isinstance(groups, list) and all(isinstance(g, list) and all(isinstance(t, str) for t in g) for g in groups)
    except (ValueError, AssertionError):
        raise HTTPException(422, "tags must be a JSON list of lists")
    data = [(f.filename or "image", f.file.read(config.MAX_IMAGE_BYTES + 1)) for f in files[:config.MAX_IMAGES + 1]]
    evidence_service.add(wo_id, data, groups, notes)
    return get_evidence(wo_id)


@app.get("/api/work-orders/{wo_id}/evidence")
def get_evidence(wo_id: int):
    with database.connect() as db:
        orders.get(db, wo_id)
        return [{k: v for k, v in e.items() if k != "filename"} for e in evidence_service.listing(db, wo_id)]


@app.get("/api/work-orders/{wo_id}/evidence/{image_id}/file")
def evidence_file(wo_id: int, image_id: str):
    with database.connect() as db:  # the path comes from the database, never from the request
        row = db.execute("SELECT filename FROM evidence WHERE work_order_id=? AND image_id=?", (wo_id, image_id)).fetchone()
    if not row:
        raise HTTPException(404, "Image not found")
    return FileResponse(config.UPLOAD_DIR / row["filename"], headers={"X-Content-Type-Options": "nosniff"})


@app.delete("/api/work-orders/{wo_id}/evidence/{image_id}")
def delete_evidence(wo_id: int, image_id: str):
    evidence_service.remove(wo_id, image_id)
    return {"ok": True}


@app.post("/api/work-orders/{wo_id}/analyze", status_code=202)
def analyze(wo_id: int):
    return mapping_service.start(wo_id)


@app.get("/api/work-orders/{wo_id}/analysis")
def analysis_status(wo_id: int):
    return mapping_service.jobs.get(wo_id, {"state": "idle"})


@app.get("/api/work-orders/{wo_id}/report")
def get_report(wo_id: int):
    return report_service.report(wo_id)


@app.post("/api/work-orders/{wo_id}/review")
def review(wo_id: int, data: ReviewIn):
    with database.connect() as db:
        orders.get(db, wo_id)
        a = orders.latest_assessment(db, wo_id)
        if mapping_service.jobs.get(wo_id, {}).get("state") == "running":
            raise HTTPException(409, "Analysis is still running")
        if data.decision == "APPROVED":
            if not a or a["stale"]:
                raise HTTPException(409, "Run analysis on the current evidence before approving")
            if a["overall_status"] != "EVIDENCE_COMPLETE" and len(data.comment.strip()) < 10:
                raise HTTPException(422, "Approving with unresolved items needs a comment of at least 10 characters")
        db.execute("INSERT INTO reviews(work_order_id,assessment_id,decision,reviewer,comment,created_at) VALUES(?,?,?,?,?,?)",
                   (wo_id, a["assessment_id"] if a else None, data.decision, data.reviewer, data.comment, database.now()))
        db.execute("UPDATE work_orders SET review_status=? WHERE id=?", (data.decision, wo_id))
        database.audit(db, wo_id, "Supervisor decision", f"{data.decision} by {data.reviewer}")
    return {"review_status": data.decision}
