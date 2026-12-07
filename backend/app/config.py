"""Runtime settings, read from environment variables and the repo-root `.env` file.

Every setting has a safe default, so the app starts with no `.env` at all (demo mode).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- general
    data_dir: Path = Path("backend/storage")
    reset_on_start: bool = False
    log_level: str = "INFO"

    # --- extraction
    extractor: str = "auto"  # auto | groq | gemini | local
    groq_api_key: str = ""
    groq_vision_model: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    gemini_api_key: str = ""
    gemini_vision_model: str = "gemini-2.5-flash"
    llm_timeout_s: int = 45
    local_ocr_engine: str = "rapidocr"
    tesseract_cmd: str = ""

    # --- matching
    match_auto_threshold: float = 85
    match_min_margin: float = 5
    use_embeddings: bool = False
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # --- company (fictional)
    company_name: str = "Aqualine Industries"
    company_state_code: str = "27"
    quote_validity_days: int = 15
    quote_manager_code: str = ""

    # --- public demo protection
    max_upload_mb: int = 8
    rate_limit_per_hour: int = 20
    allowed_origins: str = "https://quotesnap.vercel.app"

    # --- fixed paths (not normally overridden)
    products_csv: Path = REPO_ROOT / "data" / "products.csv"
    dealers_csv: Path = REPO_ROOT / "data" / "dealers.csv"
    pricing_yaml: Path = REPO_ROOT / "config" / "pricing.yaml"
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"

    # Localhost dev origins are always allowed in addition to ALLOWED_ORIGINS
    dev_origins: list[str] = Field(default_factory=lambda: [
        "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"])

    @property
    def storage_dir(self) -> Path:
        """Absolute data directory (relative paths are taken from the repo root, not the cwd)."""
        p = self.data_dir if self.data_dir.is_absolute() else REPO_ROOT / self.data_dir
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(self.storage_dir / 'quotesnap.db').as_posix()}"

    @property
    def cors_origins(self) -> list[str]:
        extra = [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]
        return list(dict.fromkeys(extra + self.dev_origins))

    @property
    def active_extractor(self) -> str:
        """Which extractor `auto` resolves to, given the keys present."""
        if self.extractor != "auto":
            return self.extractor
        if self.groq_api_key:
            return "groq"
        if self.gemini_api_key:
            return "gemini"
        return "local"

    @property
    def demo_mode(self) -> bool:
        """True when no LLM key is configured: the app runs on local OCR only."""
        return not (self.groq_api_key or self.gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
