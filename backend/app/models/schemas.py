"""Immutable domain models for the Adaptive AI Mock Interview Coach."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class RoleDefinition:
    """Predefined interview target role metadata."""

    id: str
    name: str
    description: str
    suggested_topics: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize role metadata for API responses."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "suggested_topics": list(self.suggested_topics),
        }


@dataclass(frozen=True)
class Question:
    """An interview question served during a session or cached in QuestionBank."""

    question_id: str
    role: str
    category: str
    topic: str
    difficulty: str
    question_text: str
    hints: tuple[str, ...] = ()
    key_points: tuple[str, ...] = ()
    source: str = "seed"
    is_follow_up: bool = False
    parent_question_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize question for API payloads."""
        return {
            "question_id": self.question_id,
            "role": self.role,
            "category": self.category,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "question_text": self.question_text,
            "hints": list(self.hints),
            "key_points": list(self.key_points),
            "source": self.source,
            "is_follow_up": self.is_follow_up,
            "parent_question_id": self.parent_question_id,
        }


@dataclass(frozen=True)
class EvaluationResult:
    """Structured rubric evaluation and communication coaching for an answer."""

    scores: dict[str, int | None]
    overall: float
    strengths: tuple[str, ...]
    gaps: tuple[str, ...]
    communication_notes: tuple[str, ...]
    sample_answer: str
    follow_up_type: str
    follow_up_question: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize evaluation payload."""
        return {
            "scores": dict(self.scores),
            "overall": self.overall,
            "strengths": list(self.strengths),
            "gaps": list(self.gaps),
            "communication_notes": list(self.communication_notes),
            "sample_answer": self.sample_answer,
            "follow_up_type": self.follow_up_type,
            "follow_up_question": self.follow_up_question,
        }


@dataclass(frozen=True)
class AnswerRecord:
    """Stored question + student answer + evaluation inside a session."""

    session_id: str
    question_index: int
    question_id: str
    question_text: str
    difficulty: str
    is_follow_up: bool
    answer_text: str
    evaluation: EvaluationResult
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize answer record for API and storage."""
        return {
            "session_id": self.session_id,
            "question_index": self.question_index,
            "question_id": self.question_id,
            "question_text": self.question_text,
            "difficulty": self.difficulty,
            "is_follow_up": self.is_follow_up,
            "answer_text": self.answer_text,
            "evaluation": self.evaluation.to_dict(),
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class Session:
    """Interview session state tracked across questions."""

    session_id: str
    user_id: str
    role: str
    category: str
    topic: str
    status: str
    total_questions: int
    main_questions_asked: int
    main_questions_answered: int
    current_difficulty: str
    current_question: dict[str, Any] | None
    pending_follow_up: dict[str, Any] | None
    asked_question_ids: tuple[str, ...] = field(default_factory=tuple)
    questions_answered: int = 0
    stretch_follow_up: dict[str, Any] | None = None
    overall_score: float | None = None
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize session state."""
        data = asdict(self)
        data["asked_question_ids"] = list(self.asked_question_ids)
        return data
