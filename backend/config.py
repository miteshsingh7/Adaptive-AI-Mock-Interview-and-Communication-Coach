"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    """Parse boolean environment variable values safely."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration for the interview coach backend."""

    port: int
    cors_origins: str
    storage_backend: str
    sqlite_db_path: str
    aws_region: str
    sessions_table: str
    answers_table: str
    question_bank_table: str
    llm_provider: str
    llm_fallback_provider: str
    allow_mock_fallback: bool
    bedrock_model_id: str
    llm_temperature: float
    llm_max_tokens: int
    groq_api_key: str
    groq_model: str
    groq_fallback_model: str
    groq_endpoint: str
    llm_timeout_seconds: int
    prompts_dir: Path

    @classmethod
    def from_env(cls) -> Settings:
        """Build a Settings instance from the current environment."""
        return cls(
            port=int(os.getenv("PORT", "8000")),
            cors_origins=os.getenv("CORS_ORIGINS", "*"),
            storage_backend=os.getenv("STORAGE_BACKEND", "sqlite").strip().lower(),
            sqlite_db_path=os.getenv(
                "SQLITE_DB_PATH", str(BASE_DIR / "interview_coach.db")
            ),
            aws_region=os.getenv("AWS_REGION", "ap-southeast-2"),
            sessions_table=os.getenv("SESSIONS_TABLE", "Sessions"),
            answers_table=os.getenv("ANSWERS_TABLE", "Answers"),
            question_bank_table=os.getenv("QUESTION_BANK_TABLE", "QuestionBank"),
            llm_provider=os.getenv("LLM_PROVIDER", "mock").strip().lower(),
            llm_fallback_provider=os.getenv("LLM_FALLBACK_PROVIDER", "groq")
            .strip()
            .lower(),
            allow_mock_fallback=_parse_bool(os.getenv("ALLOW_MOCK_FALLBACK"), False),
            bedrock_model_id=os.getenv(
                "BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0"
            ),
            llm_temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
            llm_max_tokens=int(os.getenv("LLM_MAX_TOKENS", "1024")),
            groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
            groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            groq_fallback_model=os.getenv(
                "GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant"
            ),
            groq_endpoint=os.getenv(
                "GROQ_ENDPOINT", "https://api.groq.com/openai/v1/chat/completions"
            ),
            llm_timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "25")),
            prompts_dir=BASE_DIR / "prompts",
        )
