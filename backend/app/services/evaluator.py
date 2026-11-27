"""Answer evaluation, strict rubric JSON validation, and adaptive difficulty engine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.models.schemas import EvaluationResult
from app.services.llm import LLMProvider

DIFFICULTY_LEVELS: tuple[str, ...] = ("easy", "medium", "hard")


def next_difficulty(current: str, overall_score: float) -> str:
    """Adapt next main question difficulty based on the candidate's score."""
    normalized = current.strip().lower()
    idx = DIFFICULTY_LEVELS.index(normalized) if normalized in DIFFICULTY_LEVELS else 1

    if overall_score >= 4.0:
        return DIFFICULTY_LEVELS[min(idx + 1, len(DIFFICULTY_LEVELS) - 1)]
    if overall_score < 3.0:
        return DIFFICULTY_LEVELS[max(idx - 1, 0)]
    return DIFFICULTY_LEVELS[idx]


def _clamp_score(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("Score must be an integer 1-5, not boolean")
    num = int(round(float(value)))
    if num < 1 or num > 5:
        raise ValueError(f"Score {num} out of valid range 1-5")
    return num


def _clean_str_list(value: Any, fallback: tuple[str, ...]) -> tuple[str, ...]:
    if not isinstance(value, list):
        return fallback
    items = tuple(str(item).strip() for item in value if str(item).strip())
    return items[:4] if items else fallback


def _build_validator(category: str):
    """Build a strict category-aware rubric JSON validator."""

    def _validate(payload: dict[str, Any]) -> dict[str, Any]:
        raw_scores = payload.get("scores")
        if not isinstance(raw_scores, dict):
            raise ValueError("Missing 'scores' object")

        clarity = _clamp_score(raw_scores.get("clarity"))
        completeness = _clamp_score(raw_scores.get("completeness"))
        structure = _clamp_score(raw_scores.get("structure"))

        tech_accuracy: int | None = None
        if category == "technical":
            if raw_scores.get("technical_accuracy") is None:
                raise ValueError("'technical_accuracy' is required for technical questions")
            tech_accuracy = _clamp_score(raw_scores.get("technical_accuracy"))

        applicable = [clarity, completeness, structure]
        if tech_accuracy is not None:
            applicable.append(tech_accuracy)
        overall = round(sum(applicable) / len(applicable), 2)

        strengths = _clean_str_list(
            payload.get("strengths"),
            ("Addressed the core prompt.",),
        )
        gaps = _clean_str_list(
            payload.get("gaps"),
            ("Add more concrete examples, metrics, or edge-case detail.",),
        )
        comm_notes = _clean_str_list(
            payload.get("communication_notes"),
            ("Lead with a concise summary sentence, then support it with structured points.",),
        )
        sample_answer = str(payload.get("sample_answer", "")).strip()
        if len(sample_answer) < 15:
            raise ValueError("Missing or too-short 'sample_answer'")

        follow_up_question = str(payload.get("follow_up_question", "")).strip()
        if overall < 3.0:
            follow_up_type = "probing"
            if not follow_up_question:
                follow_up_question = (
                    "Can you clarify the specific steps you took and give one concrete "
                    "example or measurable outcome?"
                )
        elif overall >= 4.0:
            follow_up_type = "harder"
            if not follow_up_question:
                follow_up_question = (
                    "How would your solution or decision change if constraints were twice as strict?"
                )
        else:
            follow_up_type = "none"
            follow_up_question = ""

        return {
            "scores": {
                "technical_accuracy": tech_accuracy,
                "clarity": clarity,
                "completeness": completeness,
                "structure": structure,
            },
            "overall": overall,
            "strengths": list(strengths),
            "gaps": list(gaps),
            "communication_notes": list(comm_notes),
            "sample_answer": sample_answer,
            "follow_up_type": follow_up_type,
            "follow_up_question": follow_up_question,
        }

    return _validate


class AnswerEvaluator:
    """Scores candidate answers via LLMProvider with strict JSON validation and retries."""

    def __init__(self, llm: LLMProvider, prompts_dir: Path) -> None:
        self._llm = llm
        self._prompt_template = (prompts_dir / "evaluate_answer.txt").read_text(
            encoding="utf-8"
        )

    def evaluate(
        self,
        role: str,
        category: str,
        topic: str,
        difficulty: str,
        question: str,
        answer: str,
        retries: int = 2,
    ) -> EvaluationResult:
        """Evaluate a candidate answer against the fixed rubric and return validated result."""
        cleaned_answer = answer.strip()
        if not cleaned_answer:
            raise ValueError("Answer cannot be empty")

        prompt = self._prompt_template.format(
            role=role,
            category=category,
            topic=topic or "General",
            difficulty=difficulty,
            question=question,
            answer=cleaned_answer,
        )
        validated, _ = self._llm.call_json(
            prompt,
            validator=_build_validator(category.strip().lower()),
            retries=retries,
        )
        return EvaluationResult(
            scores=validated["scores"],
            overall=float(validated["overall"]),
            strengths=tuple(validated["strengths"]),
            gaps=tuple(validated["gaps"]),
            communication_notes=tuple(validated["communication_notes"]),
            sample_answer=validated["sample_answer"],
            follow_up_type=validated["follow_up_type"],
            follow_up_question=validated["follow_up_question"],
        )
