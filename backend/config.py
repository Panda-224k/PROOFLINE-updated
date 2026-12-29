import logging
import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
ENV_PATH = (BASE / ".env").resolve()
ENV_LOADED = load_dotenv(ENV_PATH, override=True)

PRIMARY_MODEL = "gemma-4-26b-a4b-it"
ALTERNATIVE_MODEL = "gemma-4-31b-it"
SUPPORTED_GEMMA_MODELS = (PRIMARY_MODEL, ALTERNATIVE_MODEL)

MODEL = os.getenv("GEMMA_MODEL", PRIMARY_MODEL).strip()
FALLBACK_MODEL = os.getenv("GEMMA_FALLBACK_MODEL", "").strip()
IMAGE_MODE = os.getenv("GEMMA_IMAGE_MODE", "inline").strip().lower()
MAX_MODEL_IMAGE_DIM = int(os.getenv("GEMMA_MAX_IMAGE_DIM", "1600"))
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
DATA_DIR = Path(os.getenv("PROOFLINE_DATA_DIR", BASE / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "proofline.db"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_IMAGES = 8
_extra_cors = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", *_extra_cors]
CORS_ORIGIN_REGEX = r"^https://([a-z0-9-]+\.)*[a-z0-9-]+\.pages\.dev$"

logger = logging.getLogger("proofline.config")


def key_configured() -> bool:
    return bool(API_KEY) and API_KEY != "your_api_key_here"


def log_config() -> None:
    logger.info(
        "Config loaded: env_file=%s (loaded=%s) model=%s fallback=%s image_mode=%s max_dim=%d key_configured=%s",
        ENV_PATH, ENV_LOADED, MODEL, FALLBACK_MODEL or "none", IMAGE_MODE, MAX_MODEL_IMAGE_DIM, key_configured(),
    )


if not MODEL.startswith("gemma-"):
    raise RuntimeError("GEMMA_MODEL must be a Gemma model. PROOFLINE does not run other models.")
if MODEL not in SUPPORTED_GEMMA_MODELS:
    raise RuntimeError(
        f"GEMMA_MODEL '{MODEL}' is not in supported Gemma 4 models: {', '.join(SUPPORTED_GEMMA_MODELS)}."
    )
if FALLBACK_MODEL:
    if not FALLBACK_MODEL.startswith("gemma-"):
        raise RuntimeError("GEMMA_FALLBACK_MODEL must be a Gemma model. PROOFLINE does not run other models.")
    if FALLBACK_MODEL not in SUPPORTED_GEMMA_MODELS:
        raise RuntimeError(
            f"GEMMA_FALLBACK_MODEL '{FALLBACK_MODEL}' is not in supported Gemma 4 models: {', '.join(SUPPORTED_GEMMA_MODELS)}."
        )
if IMAGE_MODE not in ("inline", "files_api"):
    raise RuntimeError("GEMMA_IMAGE_MODE must be 'inline' or 'files_api'.")
