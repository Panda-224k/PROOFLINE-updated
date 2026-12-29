import hashlib
import io
import json
import uuid

from fastapi import HTTPException
from PIL import Image, ImageFilter, ImageOps, ImageStat

import config
import database
from services import work_order_service as orders

FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MIN_DIMENSION_PX = 320
LOW_BRIGHTNESS_THRESHOLD = 45.0
BLUR_LAP_VAR_THRESHOLD = 140.0
_LAPLACIAN = ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128)


def quality_check(img: Image.Image) -> list[str]:
    """Lightweight Pillow-only diagnostics. Warnings never block uploads or decide Gemma status."""
    warnings: list[str] = []
    w, h = img.size
    if w < MIN_DIMENSION_PX or h < MIN_DIMENSION_PX:
        warnings.append(f"Low resolution ({w}x{h} px). Small details or labels may be hard to read.")
    gray = img.convert("L")
    sample = gray.copy()
    sample.thumbnail((512, 512))
    mean_brightness = ImageStat.Stat(sample).mean[0]
    if mean_brightness < LOW_BRIGHTNESS_THRESHOLD:
        warnings.append(f"Very dark image (brightness {mean_brightness:.0f}/255). Retake with better lighting.")
    if min(sample.size) >= 16:
        lap_var = ImageStat.Stat(sample.filter(_LAPLACIAN)).var[0]
        if lap_var < BLUR_LAP_VAR_THRESHOLD:
            warnings.append("Possible blur or low contrast detected. Verify subject sharpness.")
    return warnings


def _clean(data: bytes) -> tuple[bytes, str, str, int, int, list[str]]:
    """Verify it really is an image, normalize & re-encode (stripping EXIF/GPS), then fingerprint & check quality."""
    if len(data) > config.MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image is larger than 8 MB")
    try:
        img = Image.open(io.BytesIO(data))
        fmt = img.format
        if fmt not in FORMATS:
            raise HTTPException(415, "Only JPEG, PNG and WebP are allowed")
        if img.width <= 0 or img.height <= 0:
            raise HTTPException(415, "Image has unsupported dimensions")
        if img.width * img.height > config.MAX_PIXELS:
            raise HTTPException(413, "Image has too many pixels")
        img = ImageOps.exif_transpose(img)
        if fmt == "JPEG":
            img = img.convert("RGB")
        warnings = quality_check(img)
        width, height = img.size
        out = io.BytesIO()
        img.save(out, fmt, quality=92)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(415, "File is not a readable image")
    cleaned = out.getvalue()
    sha256 = hashlib.sha256(cleaned).hexdigest()
    return cleaned, FORMATS[fmt], sha256, width, height, warnings


def backfill_metadata():
    """Populate SHA-256 and quality warnings for pre-migration rows without deleting data."""
    with database.connect() as db:
        rows = db.execute("SELECT id, filename FROM evidence WHERE sha256='' OR width IS NULL").fetchall()
        for r in rows:
            path = config.UPLOAD_DIR / r["filename"]
            if not path.is_file():
                continue
            try:
                raw = path.read_bytes()
                sha256 = hashlib.sha256(raw).hexdigest()
                with Image.open(io.BytesIO(raw)) as img:
                    warnings = quality_check(img)
                    width, height = img.size
                db.execute("UPDATE evidence SET sha256=?, width=?, height=?, file_size=?, quality_warnings=? WHERE id=?",
                           (sha256, width, height, len(raw), json.dumps(warnings), r["id"]))
            except Exception:
                continue


def add(wo_id: int, files: list[tuple[str, bytes]], tags: list[list[str]], notes: str | None):
    with database.connect() as db:
        wo = orders.get(db, wo_id)
        valid = {r["req_id"] for r in wo["requirements"]}
        if len(tags) != len(files) or any(t not in valid for group in tags for t in group):
            raise HTTPException(422, "Tags must be a list per file of this work order's requirement IDs")
        count = db.execute("SELECT COUNT(*) FROM evidence WHERE work_order_id=? AND removed=0", (wo_id,)).fetchone()[0]
        if count + len(files) > config.MAX_IMAGES:
            raise HTTPException(422, f"At most {config.MAX_IMAGES} images per work order")
        cleaned = [_clean(data) for _, data in files]  # validate everything before saving anything
        seen_hashes: dict[str, str] = {
            r["sha256"]: r["image_id"]
            for r in db.execute("SELECT image_id, sha256 FROM evidence WHERE work_order_id=? AND removed=0 AND sha256!=''", (wo_id,))
        }
        number = wo["next_image"]
        uploaded_ids = []
        dup_notes = []
        for (name, _), (data, ext, sha256, width, height, warnings), group in zip(files, cleaned, tags):
            img_id = f"IMG-{number:02d}"
            filename = uuid.uuid4().hex + ext
            (config.UPLOAD_DIR / filename).write_bytes(data)
            db.execute(
                "INSERT INTO evidence(work_order_id,image_id,filename,original_name,tags,uploaded_at,"
                "sha256,width,height,file_size,quality_warnings) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (wo_id, img_id, filename, name[:200], json.dumps(group), database.now(),
                 sha256, width, height, len(data), json.dumps(warnings)))
            if sha256 in seen_hashes:
                dup_notes.append(f"{img_id} matches {seen_hashes[sha256]}")
            else:
                seen_hashes[sha256] = img_id
            uploaded_ids.append(img_id)
            number += 1
        if notes is not None:
            db.execute("UPDATE work_orders SET completion_notes=? WHERE id=?", (notes[:2000], wo_id))
        _changed(db, wo_id, number)
        database.audit(db, wo_id, "Images uploaded", f"{len(files)} image(s): {', '.join(uploaded_ids)}")
        if dup_notes:
            database.audit(db, wo_id, "Possible duplicate detected", "; ".join(dup_notes))


def _changed(db, wo_id, next_image=None):
    """New or removed evidence makes the assessment stale and reopens review."""
    db.execute("UPDATE work_orders SET evidence_version=evidence_version+1, review_status='PENDING_REVIEW', "
               "next_image=COALESCE(?,next_image) WHERE id=?", (next_image, wo_id))


def remove(wo_id: int, image_id: str):
    with database.connect() as db:
        cur = db.execute("UPDATE evidence SET removed=1 WHERE work_order_id=? AND image_id=? AND removed=0",
                         (wo_id, image_id))
        if not cur.rowcount:
            raise HTTPException(404, "Image not found")
        _changed(db, wo_id)
        database.audit(db, wo_id, "Image removed", image_id)


def listing(db, wo_id: int, include_removed=False) -> list[dict]:
    sql = "SELECT * FROM evidence WHERE work_order_id=?" + ("" if include_removed else " AND removed=0")
    rows = db.execute(sql + " ORDER BY id", (wo_id,)).fetchall()
    active_by_hash: dict[str, list[str]] = {}
    for r in rows:
        if not r["removed"] and r["sha256"]:
            active_by_hash.setdefault(r["sha256"], []).append(r["image_id"])
    items = []
    for r in rows:
        sha = r["sha256"] or ""
        peers = [x for x in active_by_hash.get(sha, []) if x != r["image_id"]] if not r["removed"] else []
        try:
            q_warnings = json.loads(r["quality_warnings"] or "[]")
        except ValueError:
            q_warnings = []
        items.append({
            "image_id": r["image_id"],
            "original_name": r["original_name"],
            "tags": json.loads(r["tags"]),
            "uploaded_at": r["uploaded_at"],
            "removed": bool(r["removed"]),
            "filename": r["filename"],
            "sha256": sha,
            "sha256_short": sha[:12] if sha else "",
            "width": r["width"],
            "height": r["height"],
            "file_size": r["file_size"],
            "quality_warnings": q_warnings,
            "duplicate_of": peers,
            "url": f"/api/work-orders/{wo_id}/evidence/{r['image_id']}/file",
        })
    return items
