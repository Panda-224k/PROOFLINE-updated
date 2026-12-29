"""Rules, integrity, timeline, and API tests. Gemma is STUBBED here: these prove nothing about model accuracy."""
import io
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

os.environ["PROOFLINE_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import database  # noqa: E402
import main  # noqa: E402
from services import evidence_service, gemma_service  # noqa: E402

client = TestClient(main.app)


def png(color=(128, 128, 128), size=(20, 20), draw_lines=False):
    im = Image.new("RGB", size, color)
    if draw_lines:
        d = ImageDraw.Draw(im)
        for x in range(0, size[0], 20):
            d.line([(x, 0), (x, size[1])], fill=(255, 255, 255), width=3)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def reply(*items):
    return "```json\n" + json.dumps({"requirements": [
        {"requirement_id": r, "status": s, "evidence_image_ids": i, "observed_value": v, "confidence": c,
         "observation": "o", "explanation": "e"} for r, s, i, v, c in items]}) + "\n```"


def make(job, with_photos=True):
    wo = client.post("/api/work-orders", json={"job_id": job, "title": "Replace filter", "equipment": "Purifier",
        "requirements": [{"description": "Verify model", "expected_value": "WF-204", "photo_instruction": "the label"},
                         {"description": "Installed component"}, {"description": "Status indicator"}]}).json()["id"]
    if with_photos:
        r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-01"],["REQ-02"]]'},
                        files=[("files", ("a.png", png((200, 200, 200), (400, 400), True))),
                               ("files", ("b.png", png((180, 180, 180), (400, 400), True)))])
        assert r.status_code == 201, r.text
    return wo


def analyze(wo, monkeypatch, text, capture=None, model_used="gemma-4-26b-a4b-it"):
    def fake(prompt, images, system, on_retry=None, on_mapping=None, **kwargs):
        if capture is not None:
            capture["prompt"] = prompt
            capture["images"] = [i for i, _ in images]
        return gemma_service.GemmaResult(text=text, model=model_used)
    monkeypatch.setattr(gemma_service, "generate_with_meta", fake)
    client.post(f"/api/work-orders/{wo}/analyze")
    for _ in range(100):
        job = client.get(f"/api/work-orders/{wo}/analysis").json()
        if job["state"] != "running":
            return job
        time.sleep(0.05)
    raise AssertionError("timeout")


def statuses(wo):
    return [i["status"] for i in client.get(f"/api/work-orders/{wo}/report").json()["assessment"]["requirements"]]


def test_zero_photos_uses_rule_based_missing(monkeypatch):
    wo = make("T-0", with_photos=False)
    called = {"n": 0}

    def boom(*args, **kwargs):
        called["n"] += 1
        raise AssertionError("Gemma must not be called when zero photos exist")

    monkeypatch.setattr(gemma_service, "generate_with_meta", boom)
    client.post(f"/api/work-orders/{wo}/analyze")
    for _ in range(100):
        job = client.get(f"/api/work-orders/{wo}/analysis").json()
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert called["n"] == 0
    report = client.get(f"/api/work-orders/{wo}/report").json()
    assert [r["status"] for r in report["assessment"]["requirements"]] == ["MISSING", "MISSING", "MISSING"]
    assert all(r["source"] == "rule" and r["recapture"] is not None for r in report["assessment"]["requirements"])


def test_missing_from_gemma_and_approval_needs_comment(monkeypatch):
    wo = make("T-1")
    cap = {}
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
                                   ("REQ-03", "MISSING", ["IMG-01"], None, "clear")), capture=cap)
    assert "REQ-03" in cap["prompt"] and "technician_tag_hints" in cap["prompt"]
    assert cap["images"] == ["IMG-01", "IMG-02"]
    report = client.get(f"/api/work-orders/{wo}/report").json()
    assert [r["status"] for r in report["assessment"]["requirements"]] == ["SUPPORTED", "SUPPORTED", "MISSING"]
    # MISSING always clears cited image IDs
    assert report["assessment"]["requirements"][2]["evidence_image_ids"] == []
    assert report["assessment"]["requirements"][2]["recapture"]["requirement_id"] == "REQ-03"
    body = {"decision": "APPROVED", "reviewer": "Sam"}
    assert client.post(f"/api/work-orders/{wo}/review", json=body).status_code == 422


def test_mistagged_image_is_still_evaluated_for_every_requirement(monkeypatch):
    """IMG-02 is tagged only REQ-02, yet Gemma may validly map it to REQ-03."""
    wo = make("T-MISTAG")
    cap = {}
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
                                   ("REQ-03", "SUPPORTED", ["IMG-02"], None, "clear")), capture=cap)
    assert cap["images"] == ["IMG-01", "IMG-02"]
    assert statuses(wo) == ["SUPPORTED", "SUPPORTED", "SUPPORTED"]
    # Approval succeeds without extra comment when evidence is complete
    r = client.post(f"/api/work-orders/{wo}/review", json={"decision": "APPROVED", "reviewer": "Sam"})
    assert r.status_code == 200 and r.json()["review_status"] == "APPROVED"


def test_uncertain_or_unproven_findings_become_unclear(monkeypatch):
    wo = make("T-2")
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "MISMATCH", ["IMG-02"], None, "uncertain"),
                                   ("REQ-03", "MISSING", [], None, "clear")))
    assert statuses(wo) == ["UNCLEAR", "UNCLEAR", "MISSING"]
    reqs = client.get(f"/api/work-orders/{wo}/report").json()["assessment"]["requirements"]
    assert reqs[0]["recapture"] is not None and reqs[0]["recapture"]["framing_guidance"]


def test_real_mismatch_is_kept(monkeypatch):
    wo = make("T-3")
    analyze(wo, monkeypatch, reply(("REQ-01", "MISMATCH", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "UNCLEAR", ["IMG-02"], None, "uncertain"),
                                   ("REQ-03", "MISSING", [], None, "clear")))
    assert statuses(wo)[0] == "MISMATCH"


def test_invented_image_is_rejected(monkeypatch):
    wo = make("T-4")
    job = analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-99"], "WF-204", "clear"),
                                         ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
                                         ("REQ-03", "MISSING", [], None, "clear")))
    assert job["state"] == "failed" and "IMG-99" in job["error"]
    assert client.get(f"/api/work-orders/{wo}/report").json()["assessment"] is None
    assert len(client.get(f"/api/work-orders/{wo}/evidence").json()) == 2


def test_requirement_id_mismatch_and_invalid_json_rejected(monkeypatch):
    wo = make("T-BAD")
    job1 = analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear")))
    assert job1["state"] == "failed" and "do not match" in job1["error"]
    job2 = analyze(wo, monkeypatch, "not json at all")
    assert job2["state"] == "failed" and "valid assessment JSON" in job2["error"]


def test_new_evidence_makes_assessment_stale(monkeypatch):
    wo = make("T-5")
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
                                   ("REQ-03", "MISSING", [], None, "clear")))
    client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-03"]]'},
                files=[("files", ("c.png", png((150, 150, 150), (400, 400), True)))])
    r = client.post(f"/api/work-orders/{wo}/review",
                    json={"decision": "APPROVED", "reviewer": "Sam", "comment": "looks fine to me"})
    assert r.status_code == 409


def test_resolution_timeline_tracks_changes_and_new_images(monkeypatch):
    wo = make("T-TL")
    analyze(wo, monkeypatch, reply(("REQ-01", "MISMATCH", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "MISSING", [], None, "clear"),
                                   ("REQ-03", "MISSING", [], None, "clear")))
    assert client.get(f"/api/work-orders/{wo}/report").json()["timeline"] is None
    client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-03"]]'},
                files=[("files", ("c.png", png((120, 180, 120), (400, 400), True)))])
    analyze(wo, monkeypatch, reply(("REQ-01", "MISMATCH", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
                                   ("REQ-03", "SUPPORTED", ["IMG-03"], None, "clear")))
    report = client.get(f"/api/work-orders/{wo}/report").json()
    tl = report["timeline"]
    assert len(report["history"]) == 2
    assert tl["new_image_ids"] == ["IMG-03"]
    assert tl["resolved"] == ["REQ-02", "REQ-03"]
    assert tl["unresolved"] == ["REQ-01"]
    by_id = {c["requirement_id"]: c for c in tl["changes"]}
    assert (by_id["REQ-01"]["previous_status"], by_id["REQ-01"]["current_status"], by_id["REQ-01"]["outcome"]) == ("MISMATCH", "MISMATCH", "unchanged")
    assert (by_id["REQ-02"]["previous_status"], by_id["REQ-02"]["current_status"], by_id["REQ-02"]["outcome"]) == ("MISSING", "SUPPORTED", "resolved")
    assert (by_id["REQ-03"]["previous_status"], by_id["REQ-03"]["current_status"], by_id["REQ-03"]["outcome"]) == ("MISSING", "SUPPORTED", "resolved")


def test_evidence_fingerprint_and_duplicate_detection():
    wo = make("T-DUP", with_photos=False)
    same = png((90, 130, 170), (400, 400), True)
    r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-01"],["REQ-02"]]'},
                    files=[("files", ("a.png", same)), ("files", ("copy.png", same))])
    assert r.status_code == 201
    ev = r.json()
    assert len(ev[0]["sha256"]) == 64 and ev[0]["sha256"] == ev[1]["sha256"]
    assert ev[0]["sha256_short"] == ev[0]["sha256"][:12]
    assert ev[0]["uploaded_at"] and ev[0]["duplicate_of"] == ["IMG-02"] and ev[1]["duplicate_of"] == ["IMG-01"]
    report = client.get(f"/api/work-orders/{wo}/report").json()
    assert report["integrity"]["duplicate_count"] == 1
    assert report["integrity"]["duplicate_groups"] == [["IMG-01", "IMG-02"]]
    assert any(a["event"] == "Possible duplicate detected" for a in report["audit"])


def test_image_quality_warnings_do_not_block_or_override_status(monkeypatch):
    wo = make("T-QUAL", with_photos=False)
    dark_tiny = png((10, 10, 10), (20, 20), False)
    r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-01"]]'},
                    files=[("files", ("dark.png", dark_tiny))])
    assert r.status_code == 201
    warnings = r.json()[0]["quality_warnings"]
    assert any("Low resolution" in w for w in warnings)
    assert any("Very dark" in w for w in warnings)
    # Quality warning does not override Gemma's status
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "MISSING", [], None, "clear"),
                                   ("REQ-03", "MISSING", [], None, "clear")))
    assert statuses(wo)[0] == "SUPPORTED"


def test_fake_image_rejected():
    wo = make("T-6")
    r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": "[[]]"}, files=[("files", ("x.png", b"not an image"))])
    assert r.status_code == 415


def test_dashboard_stats_and_grouped_activity(monkeypatch):
    dash = client.get("/api/work-orders").json()
    assert "stats" in dash
    assert dash["stats"]["total_orders"] >= 1
    assert dash["stats"]["duplicate_alerts"] >= 1
    assert dash["stats"]["quality_warnings"] >= 1
    # Repeated "Evidence requested" entries for T-QUAL (REQ-02, REQ-03) are grouped
    grouped = [r for r in dash["recent"] if r["event"] == "Evidence requested"]
    assert any(g["count"] >= 2 for g in grouped)


def test_migration_preserves_existing_evidence_rows(tmp_path):
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript("""
        CREATE TABLE work_orders(
          id INTEGER PRIMARY KEY, job_id TEXT UNIQUE NOT NULL, title TEXT NOT NULL, equipment TEXT NOT NULL,
          description TEXT NOT NULL, completion_notes TEXT NOT NULL DEFAULT '',
          review_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW', next_image INTEGER NOT NULL DEFAULT 1,
          evidence_version INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE evidence(
          id INTEGER PRIMARY KEY, work_order_id INTEGER NOT NULL, image_id TEXT NOT NULL,
          filename TEXT NOT NULL, original_name TEXT NOT NULL, tags TEXT NOT NULL, removed INTEGER NOT NULL DEFAULT 0,
          uploaded_at TEXT NOT NULL, UNIQUE(work_order_id, image_id));
        INSERT INTO work_orders VALUES (1, 'OLD-1', 'Legacy', 'Pump', '', '', 'PENDING_REVIEW', 2, 1, '2026-01-01T00:00:00+00:00');
        INSERT INTO evidence VALUES (1, 1, 'IMG-01', 'missing.png', 'old.png', '[]', 0, '2026-01-01T00:00:00+00:00');
    """)
    conn.commit()
    database._migrate(conn)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(evidence)")}
    assert {"sha256", "width", "height", "file_size", "quality_warnings"}.issubset(cols)
    row = conn.execute("SELECT image_id, original_name, sha256 FROM evidence WHERE id=1").fetchone()
    assert row == ("IMG-01", "old.png", "")
    conn.close()
    assert callable(evidence_service.backfill_metadata)


def test_prepare_image_bytes_resizes_oversized_without_modifying_original(tmp_path):
    big_path = tmp_path / "big.jpg"
    Image.new("RGB", (3200, 2400), (200, 200, 200)).save(big_path, "JPEG", quality=92)
    orig_bytes = big_path.read_bytes()
    data, mime = gemma_service.prepare_image_bytes(big_path, max_dim=1600)
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(data)) as resized:
        assert max(resized.size) == 1600
        assert resized.size == (1600, 1200)
    assert big_path.read_bytes() == orig_bytes


def test_non_gemma_model_rejected():
    try:
        gemma_service._ensure_gemma_model("gemini-2.5-flash")
        raise AssertionError("Non-Gemma model must be rejected")
    except gemma_service.GemmaError as e:
        assert e.operation == "model_check"
    assert gemma_service._ensure_gemma_model("gemma-4-31b-it") == "gemma-4-31b-it"


def test_assessment_records_actual_model_identifier(monkeypatch):
    wo = make("T-MODEL")
    analyze(
        wo, monkeypatch,
        reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
              ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear"),
              ("REQ-03", "MISSING", [], None, "clear")),
        model_used="gemma-4-31b-it",
    )
    report = client.get(f"/api/work-orders/{wo}/report").json()
    assert report["assessment"]["model"] == "gemma-4-31b-it"


def test_503_failure_preserves_evidence_and_reports_operation(monkeypatch):
    wo = make("T-503")

    def fail(*args, **kwargs):
        raise gemma_service.GemmaError(
            "Google's Gemma service is temporarily unavailable (HTTP 503 during models.generate_content on model 'gemma-4-26b-a4b-it').",
            operation="models.generate_content", code=503, model="gemma-4-26b-a4b-it",
        )

    monkeypatch.setattr(gemma_service, "generate_with_meta", fail)
    client.post(f"/api/work-orders/{wo}/analyze")
    for _ in range(100):
        job = client.get(f"/api/work-orders/{wo}/analysis").json()
        if job["state"] != "running":
            break
        time.sleep(0.05)
    assert job["state"] == "failed"
    assert "503" in job["error"] and "models.generate_content" in job["error"]
    assert len(client.get(f"/api/work-orders/{wo}/evidence").json()) == 2
    assert client.get(f"/api/work-orders/{wo}/report").json()["assessment"] is None
