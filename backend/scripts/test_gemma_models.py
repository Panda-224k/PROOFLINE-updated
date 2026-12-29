"""Independent live diagnostic for PROOFLINE's officially hosted Gemma 4 models.

Usage:
    python backend/scripts/test_gemma_models.py [path/to/photo.jpg]

Never prints API credentials. Reports exact operation, HTTP status, latency, and outcome.
"""
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from google import genai  # noqa: E402
from google.genai import errors, types  # noqa: E402

import config  # noqa: E402
from services import gemma_service  # noqa: E402

TEXT_PROMPT = "Explain what requirement-to-evidence mapping means."
IMAGE_PROMPT = (
    "You are PROOFLINE, a field-maintenance photo evidence auditor. "
    "Inspect Image IMG-01 and report only what is clearly visible, including any printed model number. "
    "If text is unreadable, say UNREADABLE. Keep your response to 2 short sentences."
)


def _run_call(label: str, model: str, contents) -> bool:
    t0 = time.perf_counter()
    try:
        resp = client.models.generate_content(
            model=model,
            contents=contents,
            config=types.GenerateContentConfig(temperature=0.1),
        )
        elapsed = time.perf_counter() - t0
        preview = (resp.text or "").strip().replace("\n", " ")[:160]
        print(f"  [{label}] PASS HTTP 200 in {elapsed:.2f}s -> {preview!r}")
        return bool(preview)
    except errors.APIError as e:
        elapsed = time.perf_counter() - t0
        print(f"  [{label}] FAIL HTTP {e.code} {e.status} in {elapsed:.2f}s -> {e.message}")
        return False
    except Exception as e:
        elapsed = time.perf_counter() - t0
        print(f"  [{label}] FAIL {type(e).__name__} in {elapsed:.2f}s -> {e}")
        return False


if __name__ == "__main__":
    photo = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND_DIR.parent / "samples" / "synthetic_label_WF-204.jpg"
    print(f"Env file: {config.ENV_PATH} (loaded={config.ENV_LOADED})")
    print(f"Configured GEMMA_MODEL: {config.MODEL}")
    print(f"Configured GEMMA_FALLBACK_MODEL: {config.FALLBACK_MODEL or 'none'}")
    print(f"Configured GEMMA_IMAGE_MODE: {config.IMAGE_MODE}")
    print(f"API key configured: {config.key_configured()}")
    if not config.key_configured():
        sys.exit("ERROR: GEMINI_API_KEY is not configured in backend/.env")
    if not photo.is_file():
        sys.exit(f"ERROR: Test photo not found: {photo}")

    client = genai.Client(api_key=config.API_KEY, http_options=types.HttpOptions(timeout=90_000))
    img_bytes, img_mime = gemma_service.prepare_image_bytes(photo)
    print(f"Test photo: {photo.name} ({img_mime}, {len(img_bytes)} bytes after resize check)")

    print("\n--- Step 1: Google Files API upload ---")
    uploaded = None
    t0 = time.perf_counter()
    try:
        uploaded = client.files.upload(file=str(photo))
        print(f"  files.upload PASS in {time.perf_counter() - t0:.2f}s -> name={uploaded.name}, state={uploaded.state}")
    except errors.APIError as e:
        print(f"  files.upload FAIL HTTP {e.code} {e.status} in {time.perf_counter() - t0:.2f}s -> {e.message}")
    except Exception as e:
        print(f"  files.upload FAIL {type(e).__name__} in {time.perf_counter() - t0:.2f}s -> {e}")

    summary = {}
    try:
        for model in config.SUPPORTED_GEMMA_MODELS:
            print(f"\n=== Model: {model} ===")
            t_ok = _run_call("TEST 1: text", model, TEXT_PROMPT)
            f_ok = False
            if uploaded is not None:
                f_ok = _run_call("TEST 2a: image (Files API)", model, ["Image IMG-01:", uploaded, IMAGE_PROMPT])
            else:
                print("  [TEST 2a: image (Files API)] SKIPPED (upload failed)")
            i_ok = _run_call(
                "TEST 2b: image (inline bytes)",
                model,
                ["Image IMG-01:", types.Part.from_bytes(data=img_bytes, mime_type=img_mime), IMAGE_PROMPT],
            )
            summary[model] = {"text": t_ok, "files_api_image": f_ok, "inline_image": i_ok}
    finally:
        if uploaded is not None:
            t0 = time.perf_counter()
            try:
                client.files.delete(name=uploaded.name)
                print(f"\nfiles.delete PASS in {time.perf_counter() - t0:.2f}s")
            except Exception as e:
                print(f"\nfiles.delete WARN {type(e).__name__}: {e}")

    print("\n--- Summary ---")
    any_img = False
    for m, s in summary.items():
        print(f"  {m}: text={'PASS' if s['text'] else 'FAIL'} | files_api_image={'PASS' if s['files_api_image'] else 'FAIL'} | inline_image={'PASS' if s['inline_image'] else 'FAIL'}")
        if s["files_api_image"] or s["inline_image"]:
            any_img = True
    sys.exit(0 if any_img else 1)
