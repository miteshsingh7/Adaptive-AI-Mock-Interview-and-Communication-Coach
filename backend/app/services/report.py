"""Session performance report aggregation and actionable improvement tips."""

from __future__ import annotations

from typing import Any

from app.models.schemas import AnswerRecord, Session

DIMENSION_LABELS: dict[str, str] = {
    "technical_accuracy": "Technical Accuracy",
    "clarity": "Clarity & Conciseness",
    "completeness": "Completeness & Depth",
    "structure": "Answer Structure (STAR / Flow)",
}

TIP_TEMPLATES: dict[str, str] = {
    "technical_accuracy": (
        "Review core fundamentals, complexity trade-offs, and edge cases for {topic_context} "
        "and explain *why* your approach works before jumping into details."
    ),
    "clarity": (
        "Lead with a 1-sentence direct conclusion, then use short, concrete sentences. "
        "Eliminate hedging filler words like 'basically', 'kind of', or 'stuff like that'."
    ),
    "completeness": (
        "Checklist every part of the question before submitting. Support claims with specific "
        "examples, constraints, verification steps, or measurable outcomes."
    ),
    "structure": (
        "{structure_hint}"
    ),
}


def build_session_report(session: Session, answers: list[AnswerRecord]) -> dict[str, Any]:
    """Aggregate rubric averages, weakest dimensions, and improvement tips for a session."""
    if not answers:
        return {
            "session": session.to_dict(),
            "overall_score": 0.0,
            "questions_answered": 0,
            "dimension_averages": {},
            "weakest_dimensions": [],
            "improvement_tips": [
                "Complete at least one question to generate personalized coaching tips."
            ],
            "top_strengths": [],
            "top_gaps": [],
            "breakdown": [],
        }

    dim_totals: dict[str, list[int]] = {
        "technical_accuracy": [],
        "clarity": [],
        "completeness": [],
        "structure": [],
    }
    strengths_seen: list[str] = []
    gaps_seen: list[str] = []

    for record in answers:
        for dim, val in record.evaluation.scores.items():
            if val is not None and dim in dim_totals:
                dim_totals[dim].append(int(val))
        for item in record.evaluation.strengths:
            if item not in strengths_seen:
                strengths_seen.append(item)
        for item in record.evaluation.gaps:
            if item not in gaps_seen:
                gaps_seen.append(item)

    dimension_averages: dict[str, float] = {
        dim: round(sum(vals) / len(vals), 2)
        for dim, vals in dim_totals.items()
        if vals
    }

    overall_score = round(
        sum(r.evaluation.overall for r in answers) / len(answers),
        2,
    )

    sorted_dims = sorted(dimension_averages.items(), key=lambda pair: pair[1])
    weakest = [dim for dim, _ in sorted_dims[:2]]

    topic_context = session.topic or session.role
    structure_hint = (
        "Practice the STAR format strictly for behavioral answers: Situation (15%), "
        "Task (15%), Action (50% — what YOU did), and Result (20% — measurable impact)."
        if session.category == "behavioral"
        else "Use a consistent 3-part technical structure: 1) High-level approach, "
        "2) Core mechanism & trade-offs, 3) Edge cases & verification."
    )

    improvement_tips: list[str] = []
    for dim in weakest:
        template = TIP_TEMPLATES[dim]
        improvement_tips.append(
            f"{DIMENSION_LABELS[dim]} ({dimension_averages[dim]}/5): "
            + template.format(
                topic_context=topic_context,
                structure_hint=structure_hint,
            )
        )

    if overall_score >= 4.0:
        improvement_tips.append(
            "Strong overall performance — challenge yourself next with 'hard' difficulty "
            "or system-scale follow-ups."
        )

    return {
        "session": session.to_dict(),
        "overall_score": overall_score,
        "questions_answered": len(answers),
        "dimension_averages": dimension_averages,
        "weakest_dimensions": weakest,
        "improvement_tips": improvement_tips,
        "top_strengths": strengths_seen[:5],
        "top_gaps": gaps_seen[:5],
        "breakdown": [record.to_dict() for record in answers],
    }
