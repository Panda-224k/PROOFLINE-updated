import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

MODEL = os.getenv("GEMMA_MODEL", "gemma-4-26b-a4b-it")
API_KEY = os.getenv("GEMINI_API_KEY", "")
DATA_DIR = Path(os.getenv("PROOFLINE_DATA_DIR", BASE / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "proofline.db"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_IMAGES = 8
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


def key_configured() -> bool:
    return bool(API_KEY) and API_KEY != "your_api_key_here"


if not MODEL.startswith("gemma-"):
    raise RuntimeError("GEMMA_MODEL must be a Gemma model. PROOFLINE does not run other models.")
