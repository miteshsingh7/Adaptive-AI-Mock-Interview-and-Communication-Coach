"""User interview history endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from app.services.session_service import SessionService

history_bp = Blueprint("history", __name__)


@history_bp.get("/history")
def get_history():
    """Return past interview sessions and trend summary for a user."""
    user_id = (
        request.args.get("user_id", "").strip()
        or request.headers.get("X-User-Id", "").strip()
        or "demo-user"
    )
    limit_raw = request.args.get("limit", "25")
    try:
        limit = max(1, min(100, int(limit_raw)))
    except ValueError:
        return jsonify({"error": "'limit' must be an integer"}), 400

    service: SessionService = current_app.config["SESSION_SERVICE"]
    return jsonify(service.get_history(user_id=user_id, limit=limit)), 200
