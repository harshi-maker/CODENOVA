import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
SAMPLE_DOCS_DIR = BASE_DIR / "sample_docs"
SAMPLE_DOCS_DIR.mkdir(exist_ok=True)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'gem_compliance.db').as_posix()}"
)
APP_TITLE = os.getenv("APP_TITLE", "GeM AI-Assisted Bid Compliance Engine")
MOCK_LATENCY_MS = int(os.getenv("MOCK_LATENCY_MS", "120"))
