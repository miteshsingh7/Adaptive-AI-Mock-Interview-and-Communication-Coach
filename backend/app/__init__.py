"""Flask application factory wiring storage, LLM provider, services, and routes."""

from __future__ import annotations

from flask import Flask, jsonify
from flask_cors import CORS

from app.models.store import DynamoDBStore, InterviewStore, SQLiteStore
from app.routes.history import history_bp
from app.routes.roles import roles_bp
from app.routes.sessions import sessions_bp
from app.services.evaluator import AnswerEvaluator
from app.services.llm import LLMProvider
from app.services.question_bank import QuestionBankService
from app.services.session_service import SessionService
from config import Settings


def _build_store(settings: Settings) -> InterviewStore:
    if settings.storage_backend == "dynamodb":
        return DynamoDBStore(
            region_name=settings.aws_region,
            sessions_table_name=settings.sessions_table,
            answers_table_name=settings.answers_table,
            question_bank_table_name=settings.question_bank_table,
        )
    return SQLiteStore(db_path=settings.sqlite_db_path)


def create_app(
    settings: Settings | None = None,
    store: InterviewStore | None = None,
    llm: LLMProvider | None = None,
    seed_questions: bool = True,
) -> Flask:
    """Create and configure the Flask application."""
    cfg = settings or Settings.from_env()
    app = Flask(__name__)

    origins = (
        "*"
        if cfg.cors_origins.strip() == "*"
        else [o.strip() for o in cfg.cors_origins.split(",") if o.strip()]
    )
    CORS(app, resources={r"/*": {"origins": origins}})

    active_store = store or _build_store(cfg)
    active_llm = llm or LLMProvider(cfg)
    question_bank = QuestionBankService(
        store=active_store,
        llm=active_llm,
        prompts_dir=cfg.prompts_dir,
    )
    if seed_questions and cfg.storage_backend == "sqlite":
        question_bank.seed_defaults()

    evaluator = AnswerEvaluator(llm=active_llm, prompts_dir=cfg.prompts_dir)
    session_service = SessionService(
        store=active_store,
        question_bank=question_bank,
        evaluator=evaluator,
    )

    app.config["APP_SETTINGS"] = cfg
    app.config["STORE"] = active_store
    app.config["QUESTION_BANK"] = question_bank
    app.config["SESSION_SERVICE"] = session_service

    app.register_blueprint(roles_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(history_bp)

    @app.errorhandler(404)
    def handle_not_found(_err):
        return jsonify({"error": "Endpoint not found"}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return jsonify({"error": "Method not allowed"}), 405

    return app
