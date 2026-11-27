"""Shared pytest fixtures for backend unit and integration tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app
from app.models.store import SQLiteStore
from config import BASE_DIR, Settings


def make_test_settings(
    llm_provider: str = "mock",
    llm_fallback_provider: str = "none",
    groq_api_key: str = "",
    storage_backend: str = "sqlite",
) -> Settings:
    """Build isolated test Settings without reading external AWS/Groq state."""
    return Settings(
        port=8000,
        cors_origins="*",
        storage_backend=storage_backend,
        sqlite_db_path=":memory:",
        aws_region="ap-southeast-2",
        sessions_table="Sessions",
        answers_table="Answers",
        question_bank_table="QuestionBank",
        llm_provider=llm_provider,
        llm_fallback_provider=llm_fallback_provider,
        allow_mock_fallback=False,
        bedrock_model_id="global.amazon.nova-2-lite-v1:0",
        llm_temperature=0.2,
        llm_max_tokens=1024,
        groq_api_key=groq_api_key,
        groq_model="llama-3.3-70b-versatile",
        groq_fallback_model="llama-3.1-8b-instant",
        groq_endpoint="https://api.groq.com/openai/v1/chat/completions",
        llm_timeout_seconds=10,
        prompts_dir=Path(BASE_DIR) / "prompts",
    )


@pytest.fixture
def test_settings() -> Settings:
    return make_test_settings()


@pytest.fixture
def sqlite_store() -> SQLiteStore:
    return SQLiteStore(":memory:")


@pytest.fixture
def client(test_settings: Settings, sqlite_store: SQLiteStore):
    app = create_app(settings=test_settings, store=sqlite_store, seed_questions=True)
    app.config["TESTING"] = True
    return app.test_client()
