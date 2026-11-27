"""Tests for rubric validation, behavioral STAR scoring, and adaptive difficulty."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from app.services.evaluator import AnswerEvaluator, next_difficulty
from app.services.llm import LLMProvider, LLMResponse
from tests.conftest import make_test_settings


def test_next_difficulty_progression():
    assert next_difficulty("easy", 4.5) == "medium"
    assert next_difficulty("medium", 4.0) == "hard"
    assert next_difficulty("hard", 4.8) == "hard"
    assert next_difficulty("medium", 3.5) == "medium"
    assert next_difficulty("hard", 2.5) == "medium"
    assert next_difficulty("easy", 1.5) == "easy"


def test_evaluator_computes_deterministic_overall_and_probing_followup():
    settings = make_test_settings(llm_provider="mock")
    llm = LLMProvider(settings)
    evaluator = AnswerEvaluator(llm=llm, prompts_dir=settings.prompts_dir)

    llm_json = {
        "scores": {
            "technical_accuracy": 2,
            "clarity": 3,
            "completeness": 2,
            "structure": 2,
        },
        "overall": 4.9,  # Deliberately wrong LLM math; evaluator must recompute (2+3+2+2)/4 = 2.25
        "strengths": ["Mentioned caching."],
        "gaps": ["Did not explain cache invalidation."],
        "communication_notes": ["Avoid vague phrasing."],
        "sample_answer": "Cache-aside checks Redis first, falls back to DB, and sets a bounded TTL.",
        "follow_up_type": "none",  # Evaluator enforces probing when overall < 3.0
        "follow_up_question": "",
    }
    with patch.object(
        llm,
        "call_llm",
        return_value=LLMResponse(text=json.dumps(llm_json), provider="mock", model="m"),
    ):
        result = evaluator.evaluate(
            role="Backend Developer",
            category="technical",
            topic="Databases & Caching",
            difficulty="medium",
            question="Explain cache-aside.",
            answer="You use a cache so the DB is faster.",
        )

    assert result.overall == 2.25
    assert result.follow_up_type == "probing"
    assert len(result.follow_up_question) > 10


def test_evaluator_handles_behavioral_null_technical_accuracy():
    settings = make_test_settings(llm_provider="mock")
    llm = LLMProvider(settings)
    evaluator = AnswerEvaluator(llm=llm, prompts_dir=settings.prompts_dir)

    llm_json = {
        "scores": {
            "technical_accuracy": None,
            "clarity": 5,
            "completeness": 4,
            "structure": 4,
        },
        "strengths": ["Clear STAR structure."],
        "gaps": ["Could mention team follow-up."],
        "communication_notes": ["Strong concise opening."],
        "sample_answer": "Situation: Outage before launch. Task: Restore checkout. Action: Rolled back feature flag. Result: Restored 99.9% traffic in 6 mins.",
        "follow_up_type": "harder",
        "follow_up_question": "What automated guardrail did you add after the incident?",
    }
    with patch.object(
        llm,
        "call_llm",
        return_value=LLMResponse(text=json.dumps(llm_json), provider="mock", model="m"),
    ):
        result = evaluator.evaluate(
            role="Associate Software Engineer",
            category="behavioral",
            topic="Ownership",
            difficulty="easy",
            question="Tell me about a production mistake.",
            answer="Situation: We shipped a bug. Task: Fix fast. Action: Reverted PR. Result: Zero data loss.",
        )

    assert result.scores["technical_accuracy"] is None
    assert result.overall == 4.33
    assert result.follow_up_type == "harder"


def test_evaluator_rejects_empty_answer():
    settings = make_test_settings(llm_provider="mock")
    evaluator = AnswerEvaluator(llm=LLMProvider(settings), prompts_dir=settings.prompts_dir)
    with pytest.raises(ValueError, match="cannot be empty"):
        evaluator.evaluate("Data Analyst", "technical", "SQL", "easy", "What is JOIN?", "   ")
