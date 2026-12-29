"""Rules and API tests. Gemma is STUBBED here: these prove nothing about model accuracy."""
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["PROOFLINE_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

import main  # noqa: E402
from services import gemma_service  # noqa: E402

client = TestClient(main.app)


def png():
    b = io.BytesIO()
    Image.new("RGB", (20, 20)).save(b, "PNG")
    return b.getvalue()


def reply(*items):
    return "```json\n" + json.dumps({"requirements": [
        {"requirement_id": r, "status": s, "evidence_image_ids": i, "observed_value": v, "confidence": c,
         "observation": "o", "explanation": "e"} for r, s, i, v, c in items]}) + "\n```"


def make(job):
    wo = client.post("/api/work-orders", json={"job_id": job, "title": "Replace filter", "equipment": "Purifier",
        "requirements": [{"description": "Verify model", "expected_value": "WF-204"},
                         {"description": "Installed component"}, {"description": "Status indicator"}]}).json()["id"]
    r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-01"],["REQ-02"]]'},
                    files=[("files", ("a.png", png())), ("files", ("b.png", png()))])
    assert r.status_code == 201, r.text
    return wo


def analyze(wo, monkeypatch, text):
    def fake(prompt, images, system, on_retry=None, on_mapping=None):
        return text
    monkeypatch.setattr(gemma_service, "generate", fake)
    client.post(f"/api/work-orders/{wo}/analyze")
    for _ in range(100):
        job = client.get(f"/api/work-orders/{wo}/analysis").json()
        if job["state"] != "running":
            return job
        time.sleep(0.05)
    raise AssertionError("timeout")


def statuses(wo):
    return [i["status"] for i in client.get(f"/api/work-orders/{wo}/report").json()["assessment"]["requirements"]]


def test_missing_is_rule_based_and_approval_needs_comment(monkeypatch):
    wo = make("T-1")
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear")))
    assert statuses(wo) == ["SUPPORTED", "SUPPORTED", "MISSING"]
    body = {"decision": "APPROVED", "reviewer": "Sam"}
    assert client.post(f"/api/work-orders/{wo}/review", json=body).status_code == 422


def test_uncertain_or_unproven_findings_become_unclear(monkeypatch):
    wo = make("T-2")
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "MISMATCH", ["IMG-02"], None, "uncertain")))
    assert statuses(wo)[:2] == ["UNCLEAR", "UNCLEAR"]


def test_real_mismatch_is_kept(monkeypatch):
    wo = make("T-3")
    analyze(wo, monkeypatch, reply(("REQ-01", "MISMATCH", ["IMG-01"], "WF-301", "clear"),
                                   ("REQ-02", "UNCLEAR", ["IMG-02"], None, "uncertain")))
    assert statuses(wo)[0] == "MISMATCH"


def test_invented_image_is_rejected(monkeypatch):
    wo = make("T-4")
    job = analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-99"], "WF-204", "clear"),
                                         ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear")))
    assert job["state"] == "failed" and "IMG-99" in job["error"]
    assert client.get(f"/api/work-orders/{wo}/report").json()["assessment"] is None
    assert len(client.get(f"/api/work-orders/{wo}/evidence").json()) == 2


def test_new_evidence_makes_assessment_stale(monkeypatch):
    wo = make("T-5")
    analyze(wo, monkeypatch, reply(("REQ-01", "SUPPORTED", ["IMG-01"], "WF-204", "clear"),
                                   ("REQ-02", "SUPPORTED", ["IMG-02"], None, "clear")))
    client.post(f"/api/work-orders/{wo}/evidence", data={"tags": '[["REQ-03"]]'}, files=[("files", ("c.png", png()))])
    r = client.post(f"/api/work-orders/{wo}/review", json={"decision": "APPROVED", "reviewer": "Sam", "comment": "looks fine to me"})
    assert r.status_code == 409


def test_fake_image_rejected():
    wo = make("T-6")
    r = client.post(f"/api/work-orders/{wo}/evidence", data={"tags": "[[]]"}, files=[("files", ("x.png", b"not an image"))])
    assert r.status_code == 415
