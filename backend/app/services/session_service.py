"""Session orchestration service tying QuestionBank, Evaluator, Store, and Report together."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.models.schemas import AnswerRecord, Session
from app.models.store import InterviewStore
from app.services.evaluator import AnswerEvaluator, next_difficulty
from app.services.question_bank import QuestionBankService, resolve_role
from app.services.report import build_session_report


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionNotFoundError(LookupError):
    """Raised when a requested interview session does not exist."""


class InvalidRequestError(ValueError):
    """Raised when client input fails domain validation."""


class SessionService:
    """Coordinates interview lifecycle, adaptive progression, evaluation, and reporting."""

    def __init__(
        self,
        store: InterviewStore,
        question_bank: QuestionBankService,
        evaluator: AnswerEvaluator,
    ) -> None:
        self._store = store
        self._question_bank = question_bank
        self._evaluator = evaluator

    def start_session(
        self,
        user_id: str,
        role_input: str,
        category: str,
        topic: str = "",
        num_questions: int = 5,
        initial_difficulty: str = "easy",
    ) -> dict[str, Any]:
        """Create a new interview session and serve the first question."""
        role_def = resolve_role(role_input)
        if role_def is None:
            raise InvalidRequestError(f"Unknown role: {role_input}")

        normalized_category = category.strip().lower()
        if normalized_category not in {"technical", "behavioral"}:
            raise InvalidRequestError("Category must be 'technical' or 'behavioral'")

        if not isinstance(num_questions, int) or num_questions < 1 or num_questions > 10:
            raise InvalidRequestError("num_questions must be an integer between 1 and 10")

        difficulty = initial_difficulty.strip().lower()
        if difficulty not in {"easy", "medium", "hard"}:
            raise InvalidRequestError("initial_difficulty must be easy, medium, or hard")

        clean_topic = topic.strip()
        if not clean_topic:
            clean_topic = (
                role_def.suggested_topics[0]
                if normalized_category == "technical"
                else "STAR / Behavioral"
            )

        first_question = self._question_bank.get_or_generate_question(
            role=role_def.name,
            category=normalized_category,
            difficulty=difficulty,
            topic=clean_topic,
        )

        now = _utc_now_iso()
        session = Session(
            session_id=f"sess-{uuid.uuid4().hex[:12]}",
            user_id=user_id.strip() or "demo-user",
            role=role_def.name,
            category=normalized_category,
            topic=clean_topic,
            status="in_progress",
            total_questions=num_questions,
            main_questions_asked=1,
            main_questions_answered=0,
            current_difficulty=difficulty,
            current_question=first_question.to_dict(),
            pending_follow_up=None,
            asked_question_ids=(first_question.question_id,),
            questions_answered=0,
            stretch_follow_up=None,
            overall_score=None,
            created_at=now,
            updated_at=now,
        )
        self._store.create_session(session)
        return {
            "session": session.to_dict(),
            "question": session.current_question,
            "completed": False,
        }

    def get_next_question(
        self,
        session_id: str,
        user_id: str | None = None,
        skip_followup: bool = False,
        use_stretch_followup: bool = False,
    ) -> dict[str, Any]:
        """Return the active question, queued follow-up (unless skipped), or next adaptive question."""
        session = self._store.get_session(session_id, user_id=user_id)
        if session is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found")

        if session.status == "completed":
            return {
                "session": session.to_dict(),
                "question": None,
                "completed": True,
            }

        if session.current_question is not None:
            return {
                "session": session.to_dict(),
                "question": session.current_question,
                "completed": False,
            }

        now = _utc_now_iso()
        prior_answers = self._store.list_answers(session.session_id)
        total_answered = max(session.questions_answered, len(prior_answers))

        if total_answered >= session.total_questions:
            avg_score = (
                round(sum(a.evaluation.overall for a in prior_answers) / len(prior_answers), 2)
                if prior_answers
                else 0.0
            )
            completed_session = Session(
                session_id=session.session_id,
                user_id=session.user_id,
                role=session.role,
                category=session.category,
                topic=session.topic,
                status="completed",
                total_questions=session.total_questions,
                main_questions_asked=session.main_questions_asked,
                main_questions_answered=session.main_questions_answered,
                current_difficulty=session.current_difficulty,
                current_question=None,
                pending_follow_up=None,
                asked_question_ids=session.asked_question_ids,
                questions_answered=total_answered,
                stretch_follow_up=None,
                overall_score=avg_score,
                created_at=session.created_at,
                updated_at=now,
            )
            self._store.update_session(completed_session)
            return {
                "session": completed_session.to_dict(),
                "question": None,
                "completed": True,
            }

        if not skip_followup and session.pending_follow_up is not None:
            updated = Session(
                session_id=session.session_id,
                user_id=session.user_id,
                role=session.role,
                category=session.category,
                topic=session.topic,
                status="in_progress",
                total_questions=session.total_questions,
                main_questions_asked=session.main_questions_asked,
                main_questions_answered=session.main_questions_answered,
                current_difficulty=session.current_difficulty,
                current_question=session.pending_follow_up,
                pending_follow_up=None,
                asked_question_ids=session.asked_question_ids,
                questions_answered=total_answered,
                stretch_follow_up=None,
                overall_score=session.overall_score,
                created_at=session.created_at,
                updated_at=now,
            )
            self._store.update_session(updated)
            return {
                "session": updated.to_dict(),
                "question": updated.current_question,
                "completed": False,
            }

        if use_stretch_followup and session.stretch_follow_up is not None:
            updated = Session(
                session_id=session.session_id,
                user_id=session.user_id,
                role=session.role,
                category=session.category,
                topic=session.topic,
                status="in_progress",
                total_questions=session.total_questions,
                main_questions_asked=session.main_questions_asked,
                main_questions_answered=session.main_questions_answered,
                current_difficulty=session.current_difficulty,
                current_question=session.stretch_follow_up,
                pending_follow_up=None,
                asked_question_ids=session.asked_question_ids,
                questions_answered=total_answered,
                stretch_follow_up=None,
                overall_score=session.overall_score,
                created_at=session.created_at,
                updated_at=now,
            )
            self._store.update_session(updated)
            return {
                "session": updated.to_dict(),
                "question": updated.current_question,
                "completed": False,
            }

        avoid_texts = tuple(a.question_text for a in prior_answers)
        next_q = self._question_bank.get_or_generate_question(
            role=session.role,
            category=session.category,
            difficulty=session.current_difficulty,
            topic=session.topic,
            avoid_ids=session.asked_question_ids,
            avoid_texts=avoid_texts,
        )
        updated = Session(
            session_id=session.session_id,
            user_id=session.user_id,
            role=session.role,
            category=session.category,
            topic=session.topic,
            status="in_progress",
            total_questions=session.total_questions,
            main_questions_asked=session.main_questions_asked + 1,
            main_questions_answered=session.main_questions_answered,
            current_difficulty=session.current_difficulty,
            current_question=next_q.to_dict(),
            pending_follow_up=None,
            asked_question_ids=session.asked_question_ids + (next_q.question_id,),
            questions_answered=total_answered,
            stretch_follow_up=None,
            overall_score=session.overall_score,
            created_at=session.created_at,
            updated_at=now,
        )
        self._store.update_session(updated)
        return {
            "session": updated.to_dict(),
            "question": updated.current_question,
            "completed": False,
        }

    def submit_answer(
        self,
        session_id: str,
        answer_text: str,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate the candidate's answer, record feedback, and adapt session state."""
        session = self._store.get_session(session_id, user_id=user_id)
        if session is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found")

        if session.status == "completed":
            raise InvalidRequestError("Session is already completed")

        active_q = session.current_question
        if active_q is None:
            raise InvalidRequestError("No active question; call GET /next first")

        cleaned_answer = answer_text.strip()
        if not cleaned_answer:
            raise InvalidRequestError("Answer cannot be empty")

        evaluation = self._evaluator.evaluate(
            role=session.role,
            category=session.category,
            topic=active_q.get("topic") or session.topic,
            difficulty=active_q.get("difficulty") or session.current_difficulty,
            question=active_q["question_text"],
            answer=cleaned_answer,
        )

        existing_answers = self._store.list_answers(session.session_id)
        now = _utc_now_iso()
        record = AnswerRecord(
            session_id=session.session_id,
            question_index=len(existing_answers) + 1,
            question_id=active_q["question_id"],
            question_text=active_q["question_text"],
            difficulty=active_q.get("difficulty") or session.current_difficulty,
            is_follow_up=bool(active_q.get("is_follow_up", False)),
            answer_text=cleaned_answer,
            evaluation=evaluation,
            created_at=now,
        )
        self._store.save_answer(record)

        all_answers = existing_answers + [record]
        total_answered = len(all_answers)
        is_follow_up = bool(active_q.get("is_follow_up", False))
        main_answered = session.main_questions_answered + (0 if is_follow_up else 1)
        adapted_difficulty = next_difficulty(session.current_difficulty, evaluation.overall)
        is_completed = total_answered >= session.total_questions

        pending_follow_up: dict[str, Any] | None = None
        stretch_follow_up: dict[str, Any] | None = None
        if not is_completed and not is_follow_up:
            if evaluation.follow_up_type == "probing" and evaluation.follow_up_question:
                pending_follow_up = {
                    "question_id": f"{active_q['question_id']}-followup-{total_answered}",
                    "role": session.role,
                    "category": session.category,
                    "topic": active_q.get("topic") or session.topic,
                    "difficulty": session.current_difficulty,
                    "question_text": evaluation.follow_up_question,
                    "hints": [
                        "Address the specific gap identified in the previous feedback.",
                    ],
                    "key_points": [],
                    "source": "adaptive-followup",
                    "is_follow_up": True,
                    "follow_up_kind": "probing",
                    "parent_question_id": active_q["question_id"],
                    "parent_question_text": active_q["question_text"],
                }
            elif evaluation.follow_up_type == "harder" and evaluation.follow_up_question:
                stretch_follow_up = {
                    "question_id": f"{active_q['question_id']}-stretch-{total_answered}",
                    "role": session.role,
                    "category": session.category,
                    "topic": active_q.get("topic") or session.topic,
                    "difficulty": adapted_difficulty,
                    "question_text": evaluation.follow_up_question,
                    "hints": [
                        "Push deeper into scale, trade-offs, or edge-case guarantees.",
                    ],
                    "key_points": [],
                    "source": "adaptive-stretch",
                    "is_follow_up": True,
                    "follow_up_kind": "harder",
                    "parent_question_id": active_q["question_id"],
                    "parent_question_text": active_q["question_text"],
                }

        running_overall = round(
            sum(a.evaluation.overall for a in all_answers) / len(all_answers), 2
        )

        updated_session = Session(
            session_id=session.session_id,
            user_id=session.user_id,
            role=session.role,
            category=session.category,
            topic=session.topic,
            status="completed" if is_completed else "in_progress",
            total_questions=session.total_questions,
            main_questions_asked=session.main_questions_asked,
            main_questions_answered=main_answered,
            current_difficulty=adapted_difficulty,
            current_question=None,
            pending_follow_up=pending_follow_up,
            asked_question_ids=session.asked_question_ids,
            questions_answered=total_answered,
            stretch_follow_up=stretch_follow_up,
            overall_score=running_overall,
            created_at=session.created_at,
            updated_at=now,
        )
        self._store.update_session(updated_session)

        return {
            "session": updated_session.to_dict(),
            "answer_record": record.to_dict(),
            "evaluation": evaluation.to_dict(),
            "completed": is_completed,
            "has_pending_follow_up": pending_follow_up is not None,
            "has_stretch_follow_up": stretch_follow_up is not None,
        }

    def get_report(
        self,
        session_id: str,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        """Generate the aggregated performance report for a session."""
        session = self._store.get_session(session_id, user_id=user_id)
        if session is None:
            raise SessionNotFoundError(f"Session '{session_id}' not found")
        answers = self._store.list_answers(session_id)
        return build_session_report(session, answers)

    def get_history(self, user_id: str, limit: int = 25) -> dict[str, Any]:
        """Return past interview sessions and summary stats for a user."""
        sessions = self._store.list_sessions(user_id=user_id, limit=limit)
        completed = [s for s in sessions if s.overall_score is not None]
        avg_overall = (
            round(sum(s.overall_score for s in completed if s.overall_score is not None) / len(completed), 2)
            if completed
            else None
        )
        return {
            "user_id": user_id,
            "count": len(sessions),
            "average_score": avg_overall,
            "sessions": [s.to_dict() for s in sessions],
        }
