
import os
from pathlib import Path
from dotenv import load_dotenv

# app directory
BASE_DIR = Path(__file__).resolve().parent

# Project root directory
PROJECT_ROOT = BASE_DIR.parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")

# ==========================================
# UPLOAD FOLDER
# ==========================================

UPLOAD_FOLDER_PATH = str(
    (PROJECT_ROOT / "instance" / "uploads").resolve()
)

# ==========================================
# CHROMA DATABASE
# ==========================================

CHROMA_FOLDER_PATH = str(
    (PROJECT_ROOT / "instance" / "chroma").resolve()
)


class Config:

    SECRET_KEY = os.getenv(
        "FLASK_SECRET_KEY",
        "local-development-only-change-me"
    )

    DEBUG = os.getenv(
        "FLASK_DEBUG",
        "false"
    ).lower() == "true"

    MAX_CONTENT_LENGTH = int(
        os.getenv("MAX_UPLOAD_SIZE", "20971520")
    )

    UPLOAD_FOLDER = UPLOAD_FOLDER_PATH

    CHROMA_PATH = CHROMA_FOLDER_PATH

    GROQ_API_KEY = os.getenv(
        "GROQ_API_KEY",
        ""
    )

    GROQ_MODEL = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-120b"
    )

    EMBEDDING_MODEL = os.getenv(
        "EMBEDDING_MODEL",
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    CHUNK_SIZE = int(
        os.getenv("CHUNK_SIZE", "900")
    )

    CHUNK_OVERLAP = int(
        os.getenv("CHUNK_OVERLAP", "150")
    )

    TOP_K = int(
        os.getenv("TOP_K", "5")
    )

    SIMILARITY_THRESHOLD = os.getenv(
        "SIMILARITY_THRESHOLD",
        ""
    )
