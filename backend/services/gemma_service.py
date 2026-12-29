"""The only place PROOFLINE talks to a model. Gemma via the Google GenAI SDK."""
import io
import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from google import genai
from google.genai import errors, types
from PIL import Image, ImageOps

import config

logger = logging.getLogger("proofline.gemma")

MAX_ATTEMPTS = 3  # initial call + at most 2 automatic retries on temporary 503/504
RETRYABLE_CODES = {503, 504}
TIMEOUT_MS = 120_000
_lock = threading.Semaphore(1)  # one model request at a time
_MIME_BY_SUFFIX = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


@dataclass(frozen=True)
class GemmaResult:
    text: str
    model: str


class GemmaError(Exception):
    def __init__(self, message: str, *, operation: str = "", code: int | None = None, model: str = ""):
        super().__init__(message)
        self.operation = operation
        self.code = code
        self.model = model


def _ensure_gemma_model(model: str) -> str:
    if not model or not model.startswith("gemma-") or model not in config.SUPPORTED_GEMMA_MODELS:
        raise GemmaError(
            f"Refusing to run unsupported or non-Gemma model: {model!r}. "
            f"Allowed: {', '.join(config.SUPPORTED_GEMMA_MODELS)}",
            operation="model_check", model=model,
        )
    return model


def _client() -> genai.Client:
    if not config.key_configured():
        raise GemmaError("GEMINI_API_KEY is not set in backend/.env", operation="auth")
    return genai.Client(api_key=config.API_KEY, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def prepare_image_bytes(path: Path, max_dim: int | None = None) -> tuple[bytes, str]:
    """Resize oversized images in memory while keeping labels sharp; original file on disk is untouched."""
    limit = max_dim or config.MAX_MODEL_IMAGE_DIM
    try:
        with Image.open(path) as img:
            img = ImageOps.exif_transpose(img)
            fmt = (img.format or "").upper()
            orig_w, orig_h = img.size
            if max(orig_w, orig_h) > limit:
                img.thumbnail((limit, limit), Image.Resampling.LANCZOS)
                logger.info(
                    "op=image_prepare resized=%s from=%dx%d to=%dx%d",
                    path.name, orig_w, orig_h, img.width, img.height,
                )
            elif fmt in ("JPEG", "PNG", "WEBP"):
                raw = path.read_bytes()
                return raw, _MIME_BY_SUFFIX.get(path.suffix.lower(), f"image/{fmt.lower()}")
            out = io.BytesIO()
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            img.save(out, format="JPEG", quality=88, optimize=True)
            return out.getvalue(), "image/jpeg"
    except Exception as e:
        logger.error("op=image_prepare failed file=%s error=%s: %s", path.name, type(e).__name__, e)
        raise GemmaError(
            f"Could not prepare image {path.name} for analysis ({type(e).__name__}).",
            operation="image_prepare",
        ) from e


def _friendly_error(operation: str, model: str, code: int | None, status: str | None, detail: str) -> str:
    label = f"model '{model}'" if model else "the Gemma API"
    if code == 503:
        return (
            f"Google's Gemma service is temporarily unavailable (HTTP 503 during {operation} on {label}). "
            "Your uploaded photos and work order are safely saved. Wait a moment and use Retry analysis."
        )
    if code == 504:
        return (
            f"The Gemma request timed out (HTTP 504 during {operation} on {label}). "
            "Your uploaded photos and work order are safely saved. Try again shortly."
        )
    if code == 429:
        return (
            f"Rate limit or quota reached (HTTP 429 during {operation} on {label}). "
            "Your photos are saved. Wait briefly before retrying."
        )
    return f"Gemma API error during {operation} on {label} (HTTP {code} {status}): {detail}"


def _with_retry(operation: str, call, *, model: str = "", on_retry=None):
    """Retry only temporary 503/504 errors, bounded to MAX_ATTEMPTS with exponential backoff (2s, 4s)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.perf_counter()
        try:
            result = call()
            logger.info(
                "op=%s model=%s attempt=%d status=OK elapsed=%.2fs",
                operation, model or "-", attempt, time.perf_counter() - started,
            )
            return result
        except errors.APIError as e:
            elapsed = time.perf_counter() - started
            logger.warning(
                "op=%s model=%s attempt=%d status=HTTP_%s (%s) elapsed=%.2fs message=%s",
                operation, model or "-", attempt, e.code, e.status, elapsed, e.message,
            )
            if e.code in RETRYABLE_CODES and attempt < MAX_ATTEMPTS:
                delay = 2 ** attempt
                if on_retry:
                    on_retry(
                        f"Temporary HTTP {e.code} during {operation} ({model or 'API'}). "
                        f"Retry {attempt} of {MAX_ATTEMPTS - 1} in {delay}s"
                    )
                time.sleep(delay)
                continue
            raise GemmaError(
                _friendly_error(operation, model, e.code, e.status, e.message or ""),
                operation=operation, code=e.code, model=model,
            ) from e
        except Exception as e:  # network failure, timeout
            elapsed = time.perf_counter() - started
            logger.error(
                "op=%s model=%s attempt=%d status=ERROR elapsed=%.2fs error=%s: %s",
                operation, model or "-", attempt, elapsed, type(e).__name__, e,
            )
            raise GemmaError(
                f"Request failed during {operation} ({type(e).__name__}). "
                "Your uploaded photos and work order are saved. Please retry.",
                operation=operation, model=model,
            ) from e


def _build_models_to_try(model: str | None) -> list[str]:
    if model is not None:
        return [_ensure_gemma_model(model)]
    primary = _ensure_gemma_model(config.MODEL)
    models = [primary]
    if config.FALLBACK_MODEL and config.FALLBACK_MODEL != primary:
        models.append(_ensure_gemma_model(config.FALLBACK_MODEL))
    return models


def _call_generate(client: genai.Client, contents: list, system: str | None, model: str, on_retry=None) -> str:
    cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.1)
    response = _with_retry(
        "models.generate_content",
        lambda: client.models.generate_content(model=model, contents=contents, config=cfg),
        model=model,
        on_retry=on_retry,
    )
    if not response.text:
        raise GemmaError(
            f"Gemma returned an empty response (model '{model}'). Your photos are saved. Please retry.",
            operation="models.generate_content", model=model,
        )
    return response.text


def generate_with_meta(
    prompt: str,
    images: list[tuple[str, Path]] = (),
    system: str | None = None,
    on_retry=None,
    on_mapping=None,
    *,
    model: str | None = None,
    image_mode: str | None = None,
) -> GemmaResult:
    """Call Gemma and return both response text and the actual model ID used."""
    client = _client()
    mode = (image_mode or config.IMAGE_MODE).lower()
    if mode not in ("inline", "files_api"):
        raise GemmaError(f"Unsupported image_mode: {mode!r}", operation="image_prepare")
    models = _build_models_to_try(model)
    uploaded = []
    with _lock:
        try:
            contents: list = []
            for image_id, path in images:
                data, mime = prepare_image_bytes(path)
                if mode == "files_api":
                    f = _with_retry(
                        "files.upload",
                        lambda d=data, m=mime, n=path.name: client.files.upload(
                            file=io.BytesIO(d),
                            config=types.UploadFileConfig(mime_type=m, display_name=n),
                        ),
                        on_retry=on_retry,
                    )
                    uploaded.append(f)
                    contents += [f"Image {image_id}:", f]
                else:
                    contents += [f"Image {image_id}:", types.Part.from_bytes(data=data, mime_type=mime)]
            contents.append(prompt)
            if on_mapping:
                on_mapping()

            last_err: GemmaError | None = None
            for idx, candidate in enumerate(models):
                try:
                    text = _call_generate(client, contents, system, candidate, on_retry=on_retry)
                    return GemmaResult(text=text, model=candidate)
                except GemmaError as e:
                    last_err = e
                    has_next = idx + 1 < len(models)
                    if has_next and e.code in RETRYABLE_CODES:
                        next_model = models[idx + 1]
                        logger.warning(
                            "op=model_fallback from=%s to=%s reason=HTTP_%s",
                            candidate, next_model, e.code,
                        )
                        if on_retry:
                            on_retry(f"Model {candidate} returned HTTP {e.code}. Trying configured Gemma model {next_model}.")
                        continue
                    raise
            assert last_err is not None
            raise last_err
        finally:
            for f in uploaded:  # remove temporary copies from the Files API
                try:
                    client.files.delete(name=f.name)
                    logger.info("op=files.delete name=%s status=OK", f.name)
                except Exception as e:
                    logger.warning("op=files.delete name=%s status=WARN error=%s: %s", f.name, type(e).__name__, e)


def generate(
    prompt: str,
    images: list[tuple[str, Path]] = (),
    system: str | None = None,
    on_retry=None,
    on_mapping=None,
    *,
    model: str | None = None,
    image_mode: str | None = None,
) -> str:
    """Backward-compatible wrapper returning response text."""
    return generate_with_meta(
        prompt, images=images, system=system, on_retry=on_retry, on_mapping=on_mapping,
        model=model, image_mode=image_mode,
    ).text
