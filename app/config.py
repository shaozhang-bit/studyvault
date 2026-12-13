"""Application settings.

Names and Bindings demo (see report, Topic 2.1):
- The UPPER_CASE names below are *module-level (global)* names. They are bound
  once, when Python first imports this module (load time), and they live for
  the whole lifetime of the server process.
- Their values come from environment variables, so the same code can be
  bound to different values on a laptop and on the free hosting server.
"""
import os
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent.parent

# Global names bound at import (load) time.
DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(BASE_DIR / "studyvault.db"))
UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-only-secret-change-me-in-production-0123456789")
JWT_ALGORITHM: str = "HS256"
ACCESS_TOKEN_MINUTES: int = int(os.getenv("ACCESS_TOKEN_MINUTES", "30"))

MAX_UPLOAD_MB: int = 2
MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md", ".pdf", ".png", ".jpg"})
CHUNK_SIZE: int = 64 * 1024

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)