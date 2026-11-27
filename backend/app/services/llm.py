"""Unified LLM provider interface with Bedrock primary, Groq fallback, and Mock mode."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import Settings

logger = logging.getLogger(__name__)


class LLMProviderError(RuntimeError):
    """Raised when all configured LLM providers fail or return invalid output."""


@dataclass(frozen=True)
class LLMResponse:
    """Result from an LLM text completion call."""

    text: str
    provider: str
    model: str


def strip_json_fences(raw: str) -> str:
    """Strip markdown code fences and extract the outer JSON object if wrapped in prose."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip()

    if cleaned.startswith("{") and cleaned.endswith("}"):
        return cleaned

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        return cleaned[start : end + 1]
    return cleaned


class LLMProvider:
    """Provider-agnostic LLM client supporting Bedrock, Groq, and deterministic Mock."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._bedrock_client: Any | None = None

    def _get_bedrock_client(self) -> Any:
        """Lazily initialize the Bedrock Runtime client."""
        if self._bedrock_client is None:
            self._bedrock_client = boto3.client(
                "bedrock-runtime",
                region_name=self._settings.aws_region,
            )
        return self._bedrock_client

    def _call_bedrock(self, prompt: str) -> LLMResponse:
        """Invoke Amazon Bedrock Converse API with configured model ID."""
        client = self._get_bedrock_client()
        try:
            response = client.converse(
                modelId=self._settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": prompt}]}],
                inferenceConfig={
                    "maxTokens": self._settings.llm_max_tokens,
                    "temperature": self._settings.llm_temperature,
                },
            )
            content_blocks = response["output"]["message"]["content"]
            text_parts = [
                block["text"] for block in content_blocks if isinstance(block, dict) and "text" in block
            ]
            text = "\n".join(text_parts).strip()
            if not text:
                raise LLMProviderError("Bedrock returned an empty response")
            return LLMResponse(
                text=text,
                provider="bedrock",
                model=self._settings.bedrock_model_id,
            )
        except (ClientError, BotoCoreError, KeyError, IndexError, TypeError) as exc:
            raise LLMProviderError(f"Bedrock invocation failed: {exc}") from exc

    def _call_groq_single(self, prompt: str, model: str, json_mode: bool) -> LLMResponse:
        """Call Groq OpenAI-compatible chat completions endpoint for a single model."""
        if not self._settings.groq_api_key:
            raise LLMProviderError("GROQ_API_KEY is not configured")

        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self._settings.llm_temperature,
            "max_tokens": self._settings.llm_max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        req = urllib.request.Request(
            self._settings.groq_endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._settings.groq_api_key}",
                "User-Agent": "mock-interview-coach/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._settings.llm_timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
            raise LLMProviderError(
                f"Groq HTTP {exc.code} for model {model}: {err_body}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMProviderError(f"Groq request failed for model {model}: {exc}") from exc

        try:
            text = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise LLMProviderError(f"Malformed Groq response payload: {exc}") from exc

        if not text:
            raise LLMProviderError("Groq returned an empty response")
        return LLMResponse(text=text, provider="groq", model=model)

    def _call_groq(self, prompt: str, json_mode: bool = True) -> LLMResponse:
        """Invoke Groq primary model, falling back to secondary Groq model if needed."""
        try:
            return self._call_groq_single(
                prompt, self._settings.groq_model, json_mode=json_mode
            )
        except LLMProviderError as primary_exc:
            fallback_model = self._settings.groq_fallback_model
            if fallback_model and fallback_model != self._settings.groq_model:
                logger.warning(
                    "Primary Groq model %s failed (%s); retrying with %s",
                    self._settings.groq_model,
                    primary_exc,
                    fallback_model,
                )
                return self._call_groq_single(
                    prompt, fallback_model, json_mode=json_mode
                )
            raise

    def _call_mock(self, prompt: str) -> LLMResponse:
        """Return deterministic, context-aware JSON for local testing without API keys."""
        if '"follow_up_type"' in prompt and "Candidate Answer:" in prompt:
            payload = self._mock_evaluation(prompt)
        else:
            payload = self._mock_question(prompt)
        return LLMResponse(
            text=json.dumps(payload),
            provider="mock",
            model="deterministic-mock-v1",
        )

    @staticmethod
    def _extract_field(prompt: str, label: str, default: str = "") -> str:
        match = re.search(rf"-\s*{re.escape(label)}:\s*(.+)", prompt)
        return match.group(1).strip() if match else default

    def _mock_question(self, prompt: str) -> dict[str, Any]:
        """Generate a realistic deterministic question based on prompt context."""
        diff_match = re.search(r"Generate ONE (\w+) (\w+) interview question for a ([^.]+?) candidate", prompt)
        difficulty = diff_match.group(1).lower() if diff_match else "medium"
        category = diff_match.group(2).lower() if diff_match else "technical"
        role = diff_match.group(3).strip() if diff_match else "Software Engineer"
        topic_match = re.search(r"focused on ([^.\n]+)", prompt)
        topic = topic_match.group(1).strip() if topic_match else "core engineering"
        avoid_match = re.search(r"already-asked questions:\s*(.+)", prompt)
        avoid_blob = avoid_match.group(1).lower() if avoid_match else ""

        if category == "behavioral":
            candidates = [
                (
                    f"As a {role} candidate, describe a challenging situation where requirements "
                    f"changed late in a project. How did you adapt and what was the measurable outcome?",
                    [
                        "Use STAR: Situation, Task, Action, Result.",
                        "Highlight your specific decisions and quantify the final impact.",
                    ],
                    ["Clear context and constraints", "Individual ownership", "Concrete outcome"],
                ),
                (
                    f"Tell me about a time in a {role} team setting when you had to resolve a technical "
                    f"disagreement with a peer or stakeholder. How did you reach alignment?",
                    [
                        "Focus on objective evidence and trade-offs rather than blame.",
                        "Explain what changed as a result.",
                    ],
                    ["Active listening", "Data-driven resolution", "Measurable team outcome"],
                ),
                (
                    f"Describe a high-pressure deadline or production issue you faced as a {role} contributor. "
                    f"How did you prioritize tasks and communicate risks?",
                    [
                        "Walk through your triage criteria and communication cadence.",
                    ],
                    ["Prioritization framework", "Stakeholder updates", "Post-incident improvement"],
                ),
                (
                    f"Share an example of a mistake or missed edge case in your work for a {role} project. "
                    f"How did you catch it, fix it, and prevent it from recurring?",
                    [
                        "Be candid about root cause and concrete safeguards added afterward.",
                    ],
                    ["Accountability", "Remediation speed", "Systemic prevention"],
                ),
            ]
        else:
            article = "an" if role[:1].lower() in {"a", "e", "i", "o", "u"} else "a"
            candidates = [
                (
                    f"In {article} {role} role working with {topic} ({difficulty} level), how would you "
                    f"diagnose and resolve a recurring performance bottleneck while preserving correctness?",
                    [
                        f"Explain how you measure and isolate the bottleneck in {topic}.",
                        "Discuss trade-offs between latency, memory, and maintainability.",
                    ],
                    ["Profiling and baseline", "Targeted optimization", "Verification with benchmarks"],
                ),
                (
                    f"For {article} {role} working on {topic} ({difficulty} level), how do you design automated "
                    f"tests and validation checks to catch subtle edge cases before production?",
                    [
                        f"Cover unit vs integration boundaries in {topic}.",
                        "Mention deterministic test data, mocking, and failure modes.",
                    ],
                    ["Edge-case coverage", "Test isolation", "CI reliability"],
                ),
                (
                    f"Suppose a production workflow built with {topic} for {article} {role} team begins failing "
                    f"intermittently under concurrent load ({difficulty} level). How would you debug and harden it?",
                    [
                        "Think about race conditions, retries, timeouts, and observability.",
                    ],
                    ["Reproducing concurrency bugs", "Idempotency / locking", "Monitoring & alerts"],
                ),
                (
                    f"As {article} {role} evaluating architecture choices in {topic} ({difficulty} level), what "
                    f"key trade-offs determine when to optimize for simplicity vs scalability?",
                    [
                        "Anchor your reasoning in concrete constraints, data volume, and maintenance cost.",
                    ],
                    ["Constraint-driven design", "Complexity trade-offs", "Incremental migration path"],
                ),
            ]

        chosen = candidates[0]
        for candidate in candidates:
            if candidate[0].lower() not in avoid_blob:
                chosen = candidate
                break

        return {
            "question": chosen[0],
            "difficulty": difficulty,
            "hints": chosen[1],
            "key_points": chosen[2],
        }

    def _mock_evaluation(self, prompt: str) -> dict[str, Any]:
        """Score answers deterministically based on length, specificity, and STAR cues."""
        category = self._extract_field(prompt, "Category", "technical").lower()
        role = self._extract_field(prompt, "Role", "Software Engineer")
        topic = self._extract_field(prompt, "Topic", "general")
        question_text = self._extract_field(prompt, "Question", "")
        answer_match = re.search(r"-\s*Candidate Answer:\s*(.*)$", prompt, re.DOTALL)
        answer = answer_match.group(1).strip() if answer_match else ""
        # Strip rubric instructions that follow Candidate Answer in the template
        answer = answer.split("\nRubric (score")[0].strip()

        words = [w for w in re.split(r"\s+", answer) if w]
        word_count = len(words)
        lowered = answer.lower()
        q_lower = question_text.lower()

        filler_hits = sum(
            lowered.count(phrase)
            for phrase in ("basically", "kind of", "sort of", "i think maybe", "stuff like that", "etc")
        )
        has_star_cues = any(
            kw in lowered
            for kw in ("situation", "task", "action", "result", "outcome", "impact", "measured", "%")
        )
        has_tech_cues = any(
            kw in lowered
            for kw in ("complexity", "cache", "index", "test", "trade-off", "async", "latency", "memory", "api", "query")
        )

        if word_count < 15:
            base = 2
        elif word_count < 40:
            base = 3
        else:
            base = 4

        clarity = max(1, min(5, base - (1 if filler_hits >= 2 else 0)))
        completeness = max(1, min(5, base + (1 if word_count >= 65 else 0)))
        structure = max(
            1,
            min(
                5,
                base + (1 if (category == "behavioral" and has_star_cues) or word_count >= 55 else 0),
            ),
        )
        tech_score: int | None = None
        if category == "technical":
            tech_score = max(1, min(5, base + (1 if has_tech_cues and word_count >= 35 else 0)))

        numeric_scores = [clarity, completeness, structure] + (
            [tech_score] if tech_score is not None else []
        )
        avg = sum(numeric_scores) / len(numeric_scores)

        strengths: list[str] = []
        gaps: list[str] = []
        comm_notes: list[str] = []

        if word_count >= 35:
            strengths.append("Provided sufficient context instead of a one-line reply.")
        else:
            gaps.append("Answer is too brief; expand with concrete steps and reasoning.")

        if category == "behavioral":
            if has_star_cues:
                strengths.append("Included clear action and outcome cues aligned with STAR.")
            else:
                gaps.append("Missing explicit STAR elements (Situation, Task, Action, Result).")
                comm_notes.append("Structure behavioral stories explicitly as Situation -> Task -> Action -> Result.")
        else:
            if has_tech_cues:
                strengths.append(f"Referenced relevant engineering concepts for {topic}.")
            else:
                gaps.append(f"Add concrete technical details, trade-offs, or edge cases for {topic}.")

        if filler_hits > 0:
            comm_notes.append("Replace hedging or filler phrases ('basically', 'kind of', 'stuff like that') with direct statements.")
        else:
            comm_notes.append("Keep opening with a concise thesis sentence before walking through supporting details.")

        if not strengths:
            strengths.append("Attempted to address the prompt directly.")
        if not gaps:
            gaps.append("Quantify impact with concrete metrics or edge-case checks to make the answer standout.")

        if avg < 3.0:
            follow_up_type = "probing"
            if category == "behavioral":
                follow_up_question = (
                    f"Focusing on that situation, what exact action did *you* take and what measurable result followed?"
                )
            elif "tuple" in q_lower or "list" in q_lower:
                follow_up_question = (
                    "Specifically, how does immutability affect using a tuple vs a list as a dictionary key or set member?"
                )
            elif "bottleneck" in q_lower or "latency" in q_lower or "slow" in q_lower:
                follow_up_question = (
                    f"Which profiling metric would you check first in {topic}, and what time/memory trade-off would your fix introduce?"
                )
            elif "test" in q_lower or "edge case" in q_lower:
                follow_up_question = (
                    f"What specific failure mode or boundary input in {topic} would your automated tests isolate first?"
                )
            elif "concurrent" in q_lower or "idempotent" in q_lower or "race" in q_lower:
                follow_up_question = (
                    f"How would you guarantee two simultaneous requests in {topic} cannot corrupt state or create duplicates?"
                )
            elif "join" in q_lower or "sql" in q_lower or "revenue" in q_lower:
                follow_up_question = (
                    "How would you verify your SQL query does not double-count rows before aggregating?"
                )
            else:
                follow_up_question = (
                    f"Can you walk through one concrete {topic} example, explaining your step-by-step reasoning and how you verify correctness?"
                )
        elif avg >= 4.0:
            follow_up_type = "harder"
            if category == "behavioral":
                follow_up_question = (
                    "Looking back, what trade-off did you reject and what systemic process did you change afterward?"
                )
            else:
                follow_up_question = (
                    f"How would your {topic} approach hold up under 10x traffic or strict tail-latency and failure-recovery SLAs?"
                )
        else:
            follow_up_type = "none"
            follow_up_question = ""

        sample_answer = (
            f"For a {role} scenario ({topic}), I would first establish a clear baseline and constraints, "
            f"break the problem into measurable steps, execute the highest-leverage solution while noting key trade-offs, "
            f"and verify the outcome with concrete metrics or automated tests."
        )

        return {
            "scores": {
                "technical_accuracy": tech_score,
                "clarity": clarity,
                "completeness": completeness,
                "structure": structure,
            },
            "strengths": strengths,
            "gaps": gaps,
            "communication_notes": comm_notes,
            "sample_answer": sample_answer,
            "follow_up_type": follow_up_type,
            "follow_up_question": follow_up_question,
        }

    def _invoke_provider(self, provider: str, prompt: str, json_mode: bool) -> LLMResponse:
        """Dispatch to a single named provider."""
        if provider == "bedrock":
            return self._call_bedrock(prompt)
        if provider == "groq":
            return self._call_groq(prompt, json_mode=json_mode)
        if provider == "mock":
            return self._call_mock(prompt)
        raise LLMProviderError(f"Unsupported LLM provider: {provider}")

    def call_llm(self, prompt: str, json_mode: bool = True) -> LLMResponse:
        """Call primary LLM provider and fall back to configured fallback provider on error."""
        primary = self._settings.llm_provider
        fallback = self._settings.llm_fallback_provider
        errors: list[str] = []

        try:
            return self._invoke_provider(primary, prompt, json_mode=json_mode)
        except LLMProviderError as exc:
            errors.append(f"{primary}: {exc}")
            logger.warning("Primary LLM provider %s failed: %s", primary, exc)

        if fallback and fallback != primary and fallback != "none":
            try:
                return self._invoke_provider(fallback, prompt, json_mode=json_mode)
            except LLMProviderError as exc:
                errors.append(f"{fallback}: {exc}")
                logger.warning("Fallback LLM provider %s failed: %s", fallback, exc)

        if self._settings.allow_mock_fallback and primary != "mock" and fallback != "mock":
            logger.warning("Falling back to deterministic mock provider after errors: %s", "; ".join(errors))
            return self._call_mock(prompt)

        raise LLMProviderError(" | ".join(errors))

    def call_json(
        self,
        prompt: str,
        validator: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        retries: int = 2,
    ) -> tuple[dict[str, Any], LLMResponse]:
        """Call LLM and parse/validate strict JSON, retrying with repair guidance on malformed output."""
        current_prompt = prompt
        last_error: Exception | None = None

        for attempt in range(retries + 1):
            response = self.call_llm(current_prompt, json_mode=True)
            cleaned = strip_json_fences(response.text)
            try:
                parsed = json.loads(cleaned)
                if not isinstance(parsed, dict):
                    raise ValueError("Expected top-level JSON object")
                validated = validator(parsed) if validator else parsed
                return validated, response
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                last_error = exc
                logger.warning(
                    "Malformed JSON from %s on attempt %d/%d: %s",
                    response.provider,
                    attempt + 1,
                    retries + 1,
                    exc,
                )
                current_prompt = (
                    f"{prompt}\n\n"
                    f"IMPORTANT: Your previous response was invalid ({exc}). "
                    f"Return ONLY a single valid JSON object matching the exact schema with no markdown fences."
                )

        raise LLMProviderError(
            f"LLM failed to return valid JSON after {retries + 1} attempts: {last_error}"
        )
