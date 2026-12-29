"""The only place PROOFLINE talks to a model. Gemma via the Google GenAI SDK."""
import threading
import time
from pathlib import Path

from google import genai
from google.genai import errors, types

import config

MAX_ATTEMPTS = 4
TIMEOUT_MS = 180_000
_lock = threading.Semaphore(1)  # one model request at a time


class GemmaError(Exception):
    pass


def _client() -> genai.Client:
    if not config.key_configured():
        raise GemmaError("GEMINI_API_KEY is not set in backend/.env")
    return genai.Client(api_key=config.API_KEY, http_options=types.HttpOptions(timeout=TIMEOUT_MS))


def _with_retry(call, on_retry=None):
    """Retry only temporary 503s, with exponential backoff (2s, 4s, 8s)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return call()
        except errors.APIError as e:
            if e.code == 503 and attempt < MAX_ATTEMPTS:
                delay = 2 ** attempt
                if on_retry:
                    on_retry(f"Gemma is busy (HTTP 503). Retry {attempt} of {MAX_ATTEMPTS - 1} in {delay}s")
                time.sleep(delay)
                continue
            raise GemmaError(f"Gemma API error HTTP {e.code} {e.status}: {e.message}") from e
        except Exception as e:  # network failure, timeout
            raise GemmaError(f"Gemma request failed: {type(e).__name__}: {e}") from e


def generate(prompt: str, images: list[tuple[str, Path]] = (), system: str | None = None,
             on_retry=None, on_mapping=None) -> str:
    """images: (image_id, path). Each image is preceded by its ID so the model can cite it."""
    client = _client()
    uploaded = []
    with _lock:
        try:
            contents = []
            for image_id, path in images:
                f = _with_retry(lambda: client.files.upload(file=str(path)), on_retry)
                uploaded.append(f)
                contents += [f"Image {image_id}:", f]
            contents.append(prompt)
            if on_mapping:
                on_mapping()
            cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.1)
            response = _with_retry(
                lambda: client.models.generate_content(model=config.MODEL, contents=contents, config=cfg),
                on_retry)
            if not response.text:
                raise GemmaError("Gemma returned an empty response")
            return response.text
        finally:
            for f in uploaded:  # remove temporary copies from the Files API
                try:
                    client.files.delete(name=f.name)
                except Exception:
                    pass
