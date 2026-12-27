from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
_PLACEHOLDER_SECRETS = {
    "",
    "change-me",
    "changeme",
    "change-me-auth-secret",
    "change-me-long-random-auth-secret",
    "change-this-local-secret",
    "change-me-admin",
    "change-me-evaluator",
}


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    APP_NAME: str = "LAWSYNC API"
    API_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "postgresql+psycopg://legalmind:legalmind@localhost:5432/legalmind"
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800

    FRONTEND_ORIGIN: str = "http://localhost:5173,http://127.0.0.1:5173"
    COOKIE_SECURE: bool | None = None
    COOKIE_SAMESITE: str | None = None
    COOKIE_DOMAIN: str | None = None

    MAX_UPLOAD_MB: int = 15
    # Storage backend: "local" (dev / Render disk) or "supabase" (Supabase Storage)
    STORAGE_BACKEND: str = "local"
    STORAGE_LOCAL_PATH: str = ""
    SUPABASE_URL: str = ""
    SUPABASE_SECRET_KEY: str = ""
    SUPABASE_BUCKET: str = "lawsync-documents"
    UPLOAD_DIR: str = "../data/uploads"
    PROCESSED_DIR: str = "../data/processed"

    LOG_LEVEL: str = "INFO"
    EMBEDDING_MODEL: str = "sentence-transformers/all-mpnet-base-v2"
    EMBEDDING_FALLBACK_MODEL: str = "sentence-transformers/all-distilroberta-v1"
    EMBEDDING_DIMENSION: int = 768
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    RETRIEVAL_CANDIDATES: int = 50
    RETRIEVAL_TOP_K: int = 10
    RRF_K: int = 60
    ENABLE_EMBEDDINGS: bool = True
    ENABLE_RERANKER: bool = False

    LLM_PROVIDER: str = "openai-compatible"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_TIMEOUT_SECONDS: int = 60
    MIN_EVIDENCE_COVERAGE: float = 0.35
    SUMMARY_MAP_LIMIT: int = 8
    ENABLE_FAITHFULNESS_JUDGE: bool = True
    FAITHFULNESS_JUDGE_MODEL: str = "gpt-4o-mini"

    LEGAL_NER_MODEL: str = "hf-tuner/BERT-Indian-legal-NER"
    LEGAL_NER_MAX_CHARS: int = 12000
    ENABLE_LEGAL_TRANSFORMER_NLP: bool = True
    LEGAL_NLP_VERSION: str = "legal-transformer-ner-v1"
    JURISDICTION: str = "India - Supreme Court judgments"
    OCR_SUPPORTED: bool = False

    RATE_LIMIT_PER_MINUTE: int = 60
    ADMIN_API_KEY: str = ""
    EVALUATOR_API_KEY: str = ""
    AUTH_SECRET: str = "change-me-auth-secret"
    AUTH_SESSION_TTL_SECONDS: int = 28800
    RETENTION_DAYS: int = 0

    REDIS_URL: str = "redis://redis:6379/0"
    # On Render with a single Persistent Disk, keep USE_WORKER=false so API + background processing share the disk.
    USE_WORKER: bool = False
    WORKER_QUEUE: str = "lawsync"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def normalized_database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def effective_cookie_secure(self) -> bool:
        if self.COOKIE_SECURE is not None:
            return bool(self.COOKIE_SECURE)
        return self.is_production

    @property
    def effective_cookie_samesite(self) -> str:
        if self.COOKIE_SAMESITE:
            val = self.COOKIE_SAMESITE.strip().lower()
            if val in {"lax", "strict", "none"}:
                return val
        return "none" if self.is_production else "lax"

    @property
    def upload_path(self) -> Path:
        raw = (self.STORAGE_LOCAL_PATH or self.UPLOAD_DIR).strip()
        p = Path(raw)
        return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()

    @property
    def processed_path(self) -> Path:
        p = Path((self.PROCESSED_DIR or "../data/processed").strip())
        return p.resolve() if p.is_absolute() else (BASE_DIR / p).resolve()

    @property
    def frontend_origins(self) -> list[str]:
        value = (self.FRONTEND_ORIGIN or "").strip()
        origins = [part.strip().rstrip("/") for part in value.split(",") if part.strip()]
        if not origins:
            return ["http://localhost:5173", "http://127.0.0.1:5173"]
        return origins

    def validate_production(self) -> None:
        if not self.is_production:
            return
        errors = []
        if self.AUTH_SECRET.strip().lower() in _PLACEHOLDER_SECRETS or len(self.AUTH_SECRET.strip()) < 24:
            errors.append("AUTH_SECRET must be a strong random value (>= 24 chars) in production.")
        if self.ADMIN_API_KEY.strip().lower() in _PLACEHOLDER_SECRETS:
            errors.append("ADMIN_API_KEY must be set to a non-placeholder secret in production.")
        if self.EVALUATOR_API_KEY.strip().lower() in _PLACEHOLDER_SECRETS:
            errors.append("EVALUATOR_API_KEY must be set to a non-placeholder secret in production.")
        if self.effective_cookie_samesite == "none" and not self.effective_cookie_secure:
            errors.append("COOKIE_SECURE=true is required when COOKIE_SAMESITE=none.")
        backend = self.STORAGE_BACKEND.strip().lower()
        if backend not in {"local", "supabase"}:
            errors.append("STORAGE_BACKEND must be 'local' or 'supabase'.")
        elif backend == "supabase":
            if not self.SUPABASE_URL.strip():
                errors.append("SUPABASE_URL is required when STORAGE_BACKEND=supabase.")
            if not self.SUPABASE_SECRET_KEY.strip():
                errors.append("SUPABASE_SECRET_KEY is required when STORAGE_BACKEND=supabase.")
            if not self.SUPABASE_BUCKET.strip():
                errors.append("SUPABASE_BUCKET is required when STORAGE_BACKEND=supabase.")
        elif self.USE_WORKER:
            errors.append(
                "USE_WORKER=true is not compatible with a single-service Render Persistent Disk; "
                "set USE_WORKER=false so uploads and processing share the mounted disk."
            )
        if errors:
            raise RuntimeError("Invalid production configuration: " + " | ".join(errors))


settings = Settings()
settings.upload_path.mkdir(parents=True, exist_ok=True)
settings.processed_path.mkdir(parents=True, exist_ok=True)
