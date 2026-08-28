from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    provider: str = "fixture"
    model: str = "openai/gpt-4o-mini"
    accounting_url: str = "http://localhost:8080"
    accounting_api_key: str = "demo-key-1234"
    pdf_dpi: int = 300
    llm_timeout: float = 60.0
    llm_max_retries: int = 2
    llm_max_tokens: int = 8192
    allowed_origins: str = ""
    upload_max_mb: int = 20
    upload_dir: str = ".invoice_uploads"
    google_api_key: str = ""

    @classmethod
    def from_env(cls):
        cls._load_dotenv()
        return cls(
            provider=os.getenv("LLM_PROVIDER", "fixture"),
            model=os.getenv("LLM_MODEL", "openai/gpt-4o-mini"),
            accounting_url=os.getenv("ACCOUNTING_BASE_URL", "http://localhost:8080"),
            accounting_api_key=os.getenv("ACCOUNTING_API_KEY", "demo-key-1234"),
            pdf_dpi=int(os.getenv("EXTRACTION_PDF_DPI", "300")),
            llm_timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "60")),
            llm_max_retries=int(os.getenv("LLM_MAX_RETRIES", "2")),
            llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "8192")),
            allowed_origins=os.getenv("API_ALLOWED_ORIGINS", ""),
            upload_max_mb=int(os.getenv("UPLOAD_MAX_MB", "20")),
            google_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", ""),
        )

    @staticmethod
    def _load_dotenv():
        try:
            from dotenv import load_dotenv
        except ImportError:
            return
        env_path = Path(".env")
        if env_path.exists():
            load_dotenv(env_path)
