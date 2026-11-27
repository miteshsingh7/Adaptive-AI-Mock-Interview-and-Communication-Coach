"""Tests for LLMProvider abstraction, Bedrock->Groq fallback, and JSON retry parsing."""

from __future__ import annotations

import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError

from app.services.llm import LLMProvider, LLMProviderError, LLMResponse, strip_json_fences
from tests.conftest import make_test_settings


def test_strip_json_fences_handles_markdown_and_prose():
    raw = 'Here is the JSON:\n```json\n{"a": 1, "b": "ok"}\n```\nHope that helps!'
    assert strip_json_fences(raw) == '{"a": 1, "b": "ok"}'


def test_bedrock_failure_falls_back_to_groq():
    settings = make_test_settings(
        llm_provider="bedrock",
        llm_fallback_provider="groq",
        groq_api_key="gsk_test_key",
    )
    provider = LLMProvider(settings)

    mock_bedrock = MagicMock()
    mock_bedrock.converse.side_effect = ClientError(
        {"Error": {"Code": "ValidationException", "Message": "Operation not allowed"}},
        "Converse",
    )
    provider._bedrock_client = mock_bedrock

    groq_payload = json.dumps(
        {"choices": [{"message": {"content": '{"question": "What is a closure?"}'}}]}
    ).encode("utf-8")
    mock_resp = MagicMock()
    mock_resp.read.return_value = groq_payload
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", return_value=mock_resp) as mocked_urlopen:
        result = provider.call_llm("Generate a question")

    assert result.provider == "groq"
    assert result.model == "llama-3.3-70b-versatile"
    assert "closure" in result.text
    mock_bedrock.converse.assert_called_once()
    mocked_urlopen.assert_called_once()


def test_groq_primary_model_falls_back_to_secondary_model():
    settings = make_test_settings(
        llm_provider="groq",
        llm_fallback_provider="none",
        groq_api_key="gsk_test_key",
    )
    provider = LLMProvider(settings)

    http_err = urllib.error.HTTPError(
        url=settings.groq_endpoint,
        code=429,
        msg="Too Many Requests",
        hdrs=None,
        fp=io.BytesIO(b'{"error": "rate_limit"}'),
    )
    ok_payload = json.dumps(
        {"choices": [{"message": {"content": '{"ok": true}'}}]}
    ).encode("utf-8")
    ok_resp = MagicMock()
    ok_resp.read.return_value = ok_payload
    ok_resp.__enter__.return_value = ok_resp
    ok_resp.__exit__.return_value = False

    with patch("urllib.request.urlopen", side_effect=[http_err, ok_resp]):
        result = provider.call_llm("Test prompt")

    assert result.provider == "groq"
    assert result.model == "llama-3.1-8b-instant"
    assert result.text == '{"ok": true}'


def test_call_json_retries_on_malformed_output_and_succeeds():
    settings = make_test_settings(llm_provider="mock")
    provider = LLMProvider(settings)

    responses = [
        LLMResponse(text="not valid json at all", provider="groq", model="m1"),
        LLMResponse(text='```json\n{"question": "Explain REST vs GraphQL", "difficulty": "medium"}\n```', provider="groq", model="m1"),
    ]
    with patch.object(provider, "call_llm", side_effect=responses) as mock_call:
        parsed, meta = provider.call_json("Give question", retries=2)

    assert parsed["question"] == "Explain REST vs GraphQL"
    assert meta.provider == "groq"
    assert mock_call.call_count == 2


def test_call_json_raises_after_exhausting_retries():
    settings = make_test_settings(llm_provider="mock")
    provider = LLMProvider(settings)

    bad = LLMResponse(text="{bad json", provider="groq", model="m1")
    with patch.object(provider, "call_llm", return_value=bad):
        with pytest.raises(LLMProviderError, match="after 3 attempts"):
            provider.call_json("Give question", retries=2)
