"""Interview session lifecycle routes."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from app.services.llm import LLMProviderError
from app.services.session_service import (
    InvalidRequestError,
    SessionNotFoundError,
    SessionService,
)

sessions_bp = Blueprint("sessions", __name__)


def _get_service() -> SessionService:
    return current_app.config["SESSION_SERVICE"]


def _resolve_user_id(payload: dict | None = None) -> str | None:
    if payload and isinstance(payload.get("user_id"), str) and payload["user_id"].strip():
        return payload["user_id"].strip()
    header_uid = request.headers.get("X-User-Id", "").strip()
    return header_uid or None


@sessions_bp.post("/sessions")
def create_session():
    """Start a new mock interview session and return the first question."""
    payload = request.get_json(silent=True) or {}
    role = str(payload.get("role", "")).strip()
    category = str(payload.get("category", "")).strip()
    topic = str(payload.get("topic", "")).strip()
    num_questions = payload.get("num_questions", 5)
    initial_difficulty = str(payload.get("initial_difficulty", "easy")).strip()
    user_id = _resolve_user_id(payload) or "demo-user"

    if not role or not category:
        return jsonify({"error": "Both 'role' and 'category' are required"}), 400

    try:
        result = _get_service().start_session(
            user_id=user_id,
            role_input=role,
            category=category,
            topic=topic,
            num_questions=num_questions,
            initial_difficulty=initial_difficulty,
        )
        return jsonify(result), 201
    except InvalidRequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except LLMProviderError as exc:
        return jsonify({"error": f"LLM service unavailable: {exc}"}), 502


@sessions_bp.get("/sessions/<session_id>/next")
def get_next_question(session_id: str):
    """Fetch the next adaptive question or pending probing follow-up."""
    skip_followup = request.args.get("skip_followup", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    use_stretch = request.args.get("use_stretch_followup", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    try:
        result = _get_service().get_next_question(
            session_id=session_id,
            user_id=_resolve_user_id(),
            skip_followup=skip_followup,
            use_stretch_followup=use_stretch,
        )
        return jsonify(result), 200
    except SessionNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except LLMProviderError as exc:
        return jsonify({"error": f"LLM service unavailable: {exc}"}), 502


@sessions_bp.post("/sessions/<session_id>/answer")
def submit_answer(session_id: str):
    """Evaluate a submitted answer and return rubric scores, coaching, and follow-up state."""
    payload = request.get_json(silent=True) or {}
    answer = payload.get("answer")
    if not isinstance(answer, str):
        return jsonify({"error": "'answer' must be a string"}), 400

    try:
        result = _get_service().submit_answer(
            session_id=session_id,
            answer_text=answer,
            user_id=_resolve_user_id(payload),
        )
        return jsonify(result), 200
    except SessionNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except InvalidRequestError as exc:
        return jsonify({"error": str(exc)}), 400
    except LLMProviderError as exc:
        return jsonify({"error": f"LLM service unavailable: {exc}"}), 502


@sessions_bp.get("/sessions/<session_id>/report")
def get_session_report(session_id: str):
    """Return aggregated scores, weakest dimensions, tips, and Q&A breakdown."""
    try:
        result = _get_service().get_report(
            session_id=session_id,
            user_id=_resolve_user_id(),
        )
        return jsonify(result), 200
    except SessionNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
