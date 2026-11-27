"""Tests for report edge cases, AI QuestionBank caching, and AWS Lambda apig-wsgi handler."""

from __future__ import annotations

import importlib
import json
import os
from unittest.mock import patch

from app.models.schemas import Session
from app.models.store import SQLiteStore
from app.services.llm import LLMProvider
from app.services.question_bank import QuestionBankService
from app.services.report import build_session_report
from tests.conftest import make_test_settings


def test_empty_session_report():
    session = Session(
        session_id="s-empty",
        user_id="u1",
        role="Frontend Developer",
        category="behavioral",
        topic="STAR",
        status="in_progress",
        total_questions=5,
        main_questions_asked=1,
        main_questions_answered=0,
        current_difficulty="easy",
        current_question=None,
        pending_follow_up=None,
    )
    report = build_session_report(session, [])
    assert report["overall_score"] == 0.0
    assert report["questions_answered"] == 0
    assert len(report["improvement_tips"]) == 1


def test_question_bank_ai_generation_and_caching():
    settings = make_test_settings(llm_provider="mock")
    store = SQLiteStore(":memory:")
    qb = QuestionBankService(
        store=store,
        llm=LLMProvider(settings),
        prompts_dir=settings.prompts_dir,
    )
    generated = qb.get_or_generate_question(
        role="Data Analyst",
        category="technical",
        difficulty="hard",
        topic="SQL",
        prefer_ai=True,
    )
    assert generated.question_id.startswith("ai-")
    assert generated.source == "ai:mock"

    # Subsequent lookup without prefer_ai serves the cached AI question from QuestionBank
    cached = qb.get_or_generate_question(
        role="Data Analyst",
        category="technical",
        difficulty="hard",
        topic="SQL",
        prefer_ai=False,
    )
    assert cached.question_id == generated.question_id


def test_lambda_handler_apigw_v2_and_v1_requests():
    with patch.dict(
        os.environ,
        {"STORAGE_BACKEND": "sqlite", "SQLITE_DB_PATH": ":memory:", "LLM_PROVIDER": "mock"},
    ):
        import run

        importlib.reload(run)
        event_v2 = {
            "version": "2.0",
            "routeKey": "GET /roles",
            "rawPath": "/roles",
            "rawQueryString": "",
            "headers": {"host": "example.execute-api.ap-southeast-2.amazonaws.com"},
            "requestContext": {
                "http": {
                    "method": "GET",
                    "path": "/roles",
                    "protocol": "HTTP/1.1",
                    "sourceIp": "127.0.0.1",
                }
            },
            "isBase64Encoded": False,
        }
        response_v2 = run.handler(event_v2, {})
        assert response_v2["statusCode"] == 200
        assert len(json.loads(response_v2["body"])["roles"]) >= 3

        event_v1 = {
            "httpMethod": "GET",
            "path": "/health",
            "headers": {"Host": "example.execute-api.ap-southeast-2.amazonaws.com"},
            "queryStringParameters": None,
            "body": None,
            "isBase64Encoded": False,
        }
        response_v1 = run.handler(event_v1, {})
        assert response_v1["statusCode"] == 200
        assert json.loads(response_v1["body"])["status"] == "ok"
