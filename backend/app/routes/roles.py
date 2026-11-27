"""Health and predefined role listing endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify

from app.services.question_bank import ROLES

roles_bp = Blueprint("roles", __name__)


@roles_bp.get("/health")
def health():
    """Return service health and active backend/provider metadata (no secrets)."""
    settings = current_app.config["APP_SETTINGS"]
    return jsonify(
        {
            "status": "ok",
            "storage_backend": settings.storage_backend,
            "llm_provider": settings.llm_provider,
            "llm_fallback_provider": settings.llm_fallback_provider,
            "aws_region": settings.aws_region,
        }
    )


@roles_bp.get("/roles")
def list_roles():
    """Return predefined target interview roles and suggested topics."""
    return jsonify(
        {
            "roles": [role.to_dict() for role in ROLES],
            "categories": ["technical", "behavioral"],
        }
    )
