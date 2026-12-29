import io
import json
import uuid

from fastapi import HTTPException
from PIL import Image, ImageOps

import config
import database
from services import work_order_service as orders

FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


def _clean(data: bytes) -> tuple[bytes, str]:
    """Verify it really is an image, then re-encode it, which drops EXIF/GPS and hidden payloads."""
    if len(data) > config.MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image is larger than 8 MB")
    try:
        img = Image.open(io.BytesIO(data))
        fmt = img.format
        if fmt not in FORMATS:
            raise HTTPException(415, "Only JPEG, PNG and WebP are allowed")
        if img.width * img.height > config.MAX_PIXELS:
            raise HTTPException(413, "Image has too many pixels")
        img = ImageOps.exif_transpose(img)
        if fmt == "JPEG":
            img = img.convert("RGB")
        out = io.BytesIO()
        img.save(out, fmt, quality=92)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(415, "File is not a readable image")
    return out.getvalue(), FORMATS[fmt]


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
        number = wo["next_image"]
        for (name, _), (data, ext), group in zip(files, cleaned, tags):
            filename = uuid.uuid4().hex + ext
            (config.UPLOAD_DIR / filename).write_bytes(data)
            db.execute("INSERT INTO evidence(work_order_id,image_id,filename,original_name,tags,uploaded_at) "
                       "VALUES(?,?,?,?,?,?)",
                       (wo_id, f"IMG-{number:02d}", filename, name[:200], json.dumps(group), database.now()))
            number += 1
        if notes is not None:
            db.execute("UPDATE work_orders SET completion_notes=? WHERE id=?", (notes[:2000], wo_id))
        _changed(db, wo_id, number)
        database.audit(db, wo_id, "Images uploaded", f"{len(files)} image(s)")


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
    return [{"image_id": r["image_id"], "original_name": r["original_name"], "tags": json.loads(r["tags"]),
             "uploaded_at": r["uploaded_at"], "removed": bool(r["removed"]), "filename": r["filename"],
             "url": f"/api/work-orders/{wo_id}/evidence/{r['image_id']}/file"}
            for r in db.execute(sql + " ORDER BY id", (wo_id,))]
