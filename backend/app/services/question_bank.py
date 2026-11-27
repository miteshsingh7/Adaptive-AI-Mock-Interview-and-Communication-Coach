"""Role definitions, seed question bank, and AI question generation + caching."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from app.models.schemas import Question, RoleDefinition
from app.models.store import InterviewStore
from app.services.llm import LLMProvider

ROLES: tuple[RoleDefinition, ...] = (
    RoleDefinition(
        id="associate-software-engineer",
        name="Associate Software Engineer",
        description="Core programming, debugging, data structures, APIs, and team collaboration.",
        suggested_topics=("Python", "Data Structures", "APIs & Databases", "Debugging"),
    ),
    RoleDefinition(
        id="data-analyst",
        name="Data Analyst",
        description="SQL querying, metrics, experiment analysis, Python/Pandas, and stakeholder storytelling.",
        suggested_topics=("SQL", "Python & Pandas", "A/B Testing & Statistics", "Metrics"),
    ),
    RoleDefinition(
        id="frontend-developer",
        name="Frontend Developer",
        description="React state management, JavaScript fundamentals, accessibility, and web performance.",
        suggested_topics=("React", "JavaScript", "CSS & Accessibility", "Web Performance"),
    ),
    RoleDefinition(
        id="backend-developer",
        name="Backend Developer",
        description="REST API design, concurrency, caching, relational/NoSQL databases, and security.",
        suggested_topics=("Python & APIs", "Databases & Caching", "System Design", "Security"),
    ),
    RoleDefinition(
        id="cloud-devops-associate",
        name="Cloud & DevOps Associate",
        description="AWS serverless, IAM least privilege, CI/CD pipelines, observability, and reliability.",
        suggested_topics=("AWS Serverless", "IAM & Security", "CI/CD", "Monitoring"),
    ),
)

ROLE_BY_NAME: dict[str, RoleDefinition] = {r.name.lower(): r for r in ROLES}
ROLE_BY_ID: dict[str, RoleDefinition] = {r.id.lower(): r for r in ROLES}

SEED_QUESTIONS: tuple[dict[str, Any], ...] = (
    # Associate Software Engineer - Technical
    {
        "question_id": "seed-ase-tech-easy-1",
        "role": "Associate Software Engineer",
        "category": "technical",
        "topic": "Python",
        "difficulty": "easy",
        "question_text": "Explain the difference between a Python list and a tuple, and when choosing one over the other affects correctness or performance.",
        "hints": ("Consider mutability, hashability as dict keys, and memory overhead.",),
        "key_points": ("Mutability vs immutability", "Hashability in sets/dicts", "Semantic intent"),
    },
    {
        "question_id": "seed-ase-tech-med-1",
        "role": "Associate Software Engineer",
        "category": "technical",
        "topic": "Python",
        "difficulty": "medium",
        "question_text": "You notice a Python API endpoint slows down linearly as more items are stored in memory because it repeatedly checks membership in a large list. How would you diagnose and optimize it?",
        "hints": ("Compare O(n) list scans vs O(1) average hash lookups.", "Mention profiling first."),
        "key_points": ("Measure/profile before changing", "Use set or dict for O(1) lookup", "Memory vs time trade-off"),
    },
    {
        "question_id": "seed-ase-tech-hard-1",
        "role": "Associate Software Engineer",
        "category": "technical",
        "topic": "APIs & Databases",
        "difficulty": "hard",
        "question_text": "Design an idempotent POST /orders endpoint so network retries from mobile clients never create duplicate orders, even under concurrent requests.",
        "hints": ("Think about client-generated Idempotency-Key headers and atomic DB constraints.",),
        "key_points": ("Idempotency key storage", "Unique constraint / conditional write", "Handling in-flight concurrent requests"),
    },
    # Associate Software Engineer - Behavioral
    {
        "question_id": "seed-ase-beh-easy-1",
        "role": "Associate Software Engineer",
        "category": "behavioral",
        "topic": "Collaboration",
        "difficulty": "easy",
        "question_text": "Tell me about a time you got stuck on a bug or technical concept during a project. How did you unblock yourself and what did you learn?",
        "hints": ("Use STAR: Situation, Task, Action, Result.",),
        "key_points": ("Structured debugging steps", "Asking targeted questions", "Concrete takeaway"),
    },
    {
        "question_id": "seed-ase-beh-med-1",
        "role": "Associate Software Engineer",
        "category": "behavioral",
        "topic": "Ownership",
        "difficulty": "medium",
        "question_text": "Describe a time you received critical feedback on your code or project work. How did you respond and what changed afterward?",
        "hints": ("Show openness, specific revisions made, and outcome.",),
        "key_points": ("Non-defensive mindset", "Concrete improvement", "Measurable or team impact"),
    },
    # Data Analyst - Technical
    {
        "question_id": "seed-da-tech-easy-1",
        "role": "Data Analyst",
        "category": "technical",
        "topic": "SQL",
        "difficulty": "easy",
        "question_text": "What is the difference between INNER JOIN and LEFT JOIN, and how can an unintended join duplicate rows in an aggregation query?",
        "hints": ("Think about one-to-many relationships before GROUP BY.",),
        "key_points": ("Null preservation in LEFT JOIN", "Row multiplication on non-unique keys", "Verify row counts"),
    },
    {
        "question_id": "seed-da-tech-med-1",
        "role": "Data Analyst",
        "category": "technical",
        "topic": "SQL",
        "difficulty": "medium",
        "question_text": "How would you find the top 3 products by monthly revenue within each category using SQL, and handle ties cleanly?",
        "hints": ("Compare ROW_NUMBER(), RANK(), and DENSE_RANK() inside a CTE.",),
        "key_points": ("PARTITION BY category, month", "Window function ranking", "Explicit tie-handling choice"),
    },
    {
        "question_id": "seed-da-tech-hard-1",
        "role": "Data Analyst",
        "category": "technical",
        "topic": "A/B Testing & Statistics",
        "difficulty": "hard",
        "question_text": "An A/B test shows a +4% conversion lift with p = 0.03 after running for 3 days, but the product team wants to ship immediately. What checks do you run before recommending a decision?",
        "hints": ("Consider novelty effect, sample ratio mismatch, peeking, and guardrail metrics.",),
        "key_points": ("Fixed horizon / peeking risk", "Sample Ratio Mismatch (SRM)", "Weekday/novelty bias and guardrails"),
    },
    # Data Analyst - Behavioral
    {
        "question_id": "seed-da-beh-easy-1",
        "role": "Data Analyst",
        "category": "behavioral",
        "topic": "Stakeholder Communication",
        "difficulty": "easy",
        "question_text": "Tell me about a time you had to explain a complex data finding to a non-technical stakeholder. How did you tailor your message?",
        "hints": ("Focus on decision impact rather than formulas.",),
        "key_points": ("Clear business framing", "Visual or plain-language explanation", "Resulting action"),
    },
    # Frontend Developer - Technical
    {
        "question_id": "seed-fe-tech-easy-1",
        "role": "Frontend Developer",
        "category": "technical",
        "topic": "React",
        "difficulty": "easy",
        "question_text": "Why does React require a stable 'key' prop when rendering lists, and why is using the array index risky when items can be reordered or deleted?",
        "hints": ("Think about reconciliation and component local state.",),
        "key_points": ("DOM/state reconciliation by key", "State mismatch bugs on reorder/delete", "Use unique stable IDs"),
    },
    {
        "question_id": "seed-fe-tech-med-1",
        "role": "Frontend Developer",
        "category": "technical",
        "topic": "React",
        "difficulty": "medium",
        "question_text": "A search input triggers an API request on every keystroke, causing slow UI updates and out-of-order responses. How would you fix both problems in React?",
        "hints": ("Combine debouncing with AbortController or request sequencing.",),
        "key_points": ("Debounce input requests", "Cancel stale requests via AbortController", "Loading/error state handling"),
    },
    {
        "question_id": "seed-fe-tech-hard-1",
        "role": "Frontend Developer",
        "category": "technical",
        "topic": "Web Performance",
        "difficulty": "hard",
        "question_text": "A React dashboard takes 4.5 seconds to become interactive on mid-tier mobile devices. Walk through how you would profile and reduce both bundle load and render bottlenecks.",
        "hints": ("Cover Lighthouse/Profiler, code splitting, virtualization, and memoization.",),
        "key_points": ("Measure CWV & React Profiler", "Route/component lazy loading", "List virtualization & avoiding wasted renders"),
    },
    # Frontend Developer - Behavioral
    {
        "question_id": "seed-fe-beh-easy-1",
        "role": "Frontend Developer",
        "category": "behavioral",
        "topic": "UX & Trade-offs",
        "difficulty": "easy",
        "question_text": "Describe a situation where you disagreed with a design or product requirement because of usability or technical constraints. How did you handle it?",
        "hints": ("Use STAR and emphasize data/prototypes over opinions.",),
        "key_points": ("Constructive alignment", "User-centered evidence", "Resolution and outcome"),
    },
    # Backend Developer - Technical
    {
        "question_id": "seed-be-tech-easy-1",
        "role": "Backend Developer",
        "category": "technical",
        "topic": "Databases & Caching",
        "difficulty": "easy",
        "question_text": "When does adding a database index speed up reads, and what write/storage costs should you watch out for?",
        "hints": ("Consider B-tree lookup vs insert/update maintenance.",),
        "key_points": ("Selective filter/join speedup", "Write amplification & storage cost", "Cardinality and query patterns"),
    },
    {
        "question_id": "seed-be-tech-med-1",
        "role": "Backend Developer",
        "category": "technical",
        "topic": "System Design",
        "difficulty": "medium",
        "question_text": "Explain how cache-aside works and how you protect a database from a cache stampede when a hot key expires.",
        "hints": ("Discuss TTL jitter, single-flight/locking, or stale-while-revalidate.",),
        "key_points": ("Cache-aside read/write flow", "Stampede / thundering herd risk", "Mitigation with locking or jitter"),
    },
    # Cloud & DevOps Associate - Technical
    {
        "question_id": "seed-cloud-tech-easy-1",
        "role": "Cloud & DevOps Associate",
        "category": "technical",
        "topic": "AWS Serverless",
        "difficulty": "easy",
        "question_text": "What causes an AWS Lambda cold start, and what practical steps keep API Gateway + Lambda latency low for user-facing endpoints?",
        "hints": ("Mention package size, VPC/initialization, and provisioned concurrency.",),
        "key_points": ("Runtime init & dependency size", "Reuse SDK clients outside handler", "Memory sizing / provisioned concurrency"),
    },
    {
        "question_id": "seed-cloud-beh-easy-1",
        "role": "Cloud & DevOps Associate",
        "category": "behavioral",
        "topic": "Incident Response",
        "difficulty": "easy",
        "question_text": "Tell me about a time something broke unexpectedly in production or during a live demo. How did you stay calm, fix it, and prevent a repeat?",
        "hints": ("Walk through triage, communication, fix, and follow-up action.",),
        "key_points": ("Triage & rollback/mitigation", "Clear stakeholder update", "Root-cause safeguard"),
    },
)


def resolve_role(role_input: str) -> RoleDefinition | None:
    """Resolve a role by display name or slug ID."""
    key = role_input.strip().lower()
    return ROLE_BY_NAME.get(key) or ROLE_BY_ID.get(key)


def _validate_generated_question(payload: dict[str, Any]) -> dict[str, Any]:
    question_text = str(payload.get("question", "")).strip()
    if len(question_text) < 12:
        raise ValueError("Generated question text is too short or missing")
    difficulty = str(payload.get("difficulty", "medium")).strip().lower()
    if difficulty not in {"easy", "medium", "hard"}:
        difficulty = "medium"
    hints = [str(h).strip() for h in payload.get("hints", []) if str(h).strip()][:3]
    key_points = [str(k).strip() for k in payload.get("key_points", []) if str(k).strip()][:4]
    return {
        "question": question_text,
        "difficulty": difficulty,
        "hints": hints,
        "key_points": key_points,
    }


class QuestionBankService:
    """Manages seeded questions and caches AI-generated top-up questions."""

    def __init__(
        self,
        store: InterviewStore,
        llm: LLMProvider,
        prompts_dir: Path,
    ) -> None:
        self._store = store
        self._llm = llm
        self._prompt_template = (prompts_dir / "generate_question.txt").read_text(
            encoding="utf-8"
        )

    def seed_defaults(self) -> int:
        """Insert curated seed questions idempotently into QuestionBank."""
        count = 0
        for item in SEED_QUESTIONS:
            question = Question(
                question_id=item["question_id"],
                role=item["role"],
                category=item["category"],
                topic=item["topic"],
                difficulty=item["difficulty"],
                question_text=item["question_text"],
                hints=tuple(item["hints"]),
                key_points=tuple(item["key_points"]),
                source="seed",
            )
            self._store.save_question(question)
            count += 1
        return count

    def get_or_generate_question(
        self,
        role: str,
        category: str,
        difficulty: str,
        topic: str,
        avoid_ids: tuple[str, ...] = (),
        avoid_texts: tuple[str, ...] = (),
        prefer_ai: bool = False,
    ) -> Question:
        """Serve an unused cached question or generate + cache a fresh one via the LLM."""
        avoid_id_set = set(avoid_ids)
        avoid_text_set = {t.strip().lower() for t in avoid_texts if t.strip()}

        if not prefer_ai:
            cached = self._store.get_questions(
                role=role,
                category=category,
                difficulty=difficulty,
                topic=topic or None,
            )
            for candidate in cached:
                if (
                    candidate.question_id not in avoid_id_set
                    and candidate.question_text.strip().lower() not in avoid_text_set
                ):
                    return candidate

        topic_clause = f" focused on {topic}" if topic else ""
        if avoid_texts:
            recent = " | ".join(avoid_texts[-5:])
            avoid_clause = f"Do NOT repeat or closely paraphrase these already-asked questions: {recent}\n"
        else:
            avoid_clause = ""

        prompt = self._prompt_template.format(
            difficulty=difficulty,
            category=category,
            role=role,
            topic_clause=topic_clause,
            avoid_clause=avoid_clause,
        )
        generated, response = self._llm.call_json(
            prompt, validator=_validate_generated_question
        )

        digest = hashlib.sha256(
            f"{role}:{category}:{topic}:{difficulty}:{generated['question']}".encode("utf-8")
        ).hexdigest()[:12]
        question_id = f"ai-{digest}"
        question = Question(
            question_id=question_id,
            role=role,
            category=category,
            topic=topic or ("STAR / Situational" if category == "behavioral" else "General"),
            difficulty=generated["difficulty"],
            question_text=generated["question"],
            hints=tuple(generated["hints"]),
            key_points=tuple(generated["key_points"]),
            source=f"ai:{response.provider}",
        )
        self._store.save_question(question)
        return question
