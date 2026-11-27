"""Persistence layer supporting local SQLite and AWS DynamoDB."""

from __future__ import annotations

import json
import sqlite3
import threading
from decimal import Decimal
from typing import Any, Protocol

import boto3
from boto3.dynamodb.conditions import Key

from app.models.schemas import AnswerRecord, EvaluationResult, Question, Session


class InterviewStore(Protocol):
    """Storage interface shared by local SQLite and AWS DynamoDB backends."""

    def create_session(self, session: Session) -> None: ...

    def get_session(self, session_id: str, user_id: str | None = None) -> Session | None: ...

    def update_session(self, session: Session) -> None: ...

    def list_sessions(self, user_id: str, limit: int = 25) -> list[Session]: ...

    def save_answer(self, record: AnswerRecord) -> None: ...

    def list_answers(self, session_id: str) -> list[AnswerRecord]: ...

    def get_questions(
        self,
        role: str,
        category: str,
        difficulty: str | None = None,
        topic: str | None = None,
    ) -> list[Question]: ...

    def save_question(self, question: Question) -> None: ...


def _to_dynamo(value: Any) -> Any:
    """Convert Python floats recursively to Decimal for DynamoDB serialization."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value: Any) -> Any:
    """Convert DynamoDB Decimal values recursively back to int/float."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


def _row_to_session(data: dict[str, Any]) -> Session:
    return Session(
        session_id=data["session_id"],
        user_id=data["user_id"],
        role=data["role"],
        category=data["category"],
        topic=data.get("topic", ""),
        status=data["status"],
        total_questions=int(data["total_questions"]),
        main_questions_asked=int(data["main_questions_asked"]),
        main_questions_answered=int(data["main_questions_answered"]),
        current_difficulty=data["current_difficulty"],
        current_question=data.get("current_question"),
        pending_follow_up=data.get("pending_follow_up"),
        asked_question_ids=tuple(data.get("asked_question_ids", [])),
        questions_answered=int(
            data.get("questions_answered", data.get("main_questions_answered", 0))
        ),
        stretch_follow_up=data.get("stretch_follow_up"),
        overall_score=(
            float(data["overall_score"]) if data.get("overall_score") is not None else None
        ),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
    )


def _row_to_answer(data: dict[str, Any]) -> AnswerRecord:
    ev = data["evaluation"]
    evaluation = EvaluationResult(
        scores=dict(ev["scores"]),
        overall=float(ev["overall"]),
        strengths=tuple(ev.get("strengths", [])),
        gaps=tuple(ev.get("gaps", [])),
        communication_notes=tuple(ev.get("communication_notes", [])),
        sample_answer=ev.get("sample_answer", ""),
        follow_up_type=ev.get("follow_up_type", "none"),
        follow_up_question=ev.get("follow_up_question", ""),
    )
    return AnswerRecord(
        session_id=data["session_id"],
        question_index=int(data["question_index"]),
        question_id=data["question_id"],
        question_text=data["question_text"],
        difficulty=data["difficulty"],
        is_follow_up=bool(data["is_follow_up"]),
        answer_text=data["answer_text"],
        evaluation=evaluation,
        created_at=data.get("created_at", ""),
    )


def _row_to_question(data: dict[str, Any]) -> Question:
    return Question(
        question_id=data["question_id"],
        role=data["role"],
        category=data["category"],
        topic=data.get("topic", ""),
        difficulty=data["difficulty"],
        question_text=data["question_text"],
        hints=tuple(data.get("hints", [])),
        key_points=tuple(data.get("key_points", [])),
        source=data.get("source", "seed"),
        is_follow_up=bool(data.get("is_follow_up", False)),
        parent_question_id=data.get("parent_question_id"),
    )


class SQLiteStore:
    """SQLite persistence implementation for local-first development and tests."""

    def __init__(self, db_path: str = "interview_coach.db") -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._shared_conn: sqlite3.Connection | None = (
            sqlite3.connect(":memory:", check_same_thread=False)
            if db_path == ":memory:"
            else None
        )
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._shared_conn is not None:
            self._shared_conn.row_factory = sqlite3.Row
            return self._shared_conn
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if self._shared_conn is None:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        category TEXT NOT NULL,
                        topic TEXT NOT NULL,
                        status TEXT NOT NULL,
                        overall_score REAL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        payload TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_sessions_user
                        ON sessions (user_id, created_at DESC);

                    CREATE TABLE IF NOT EXISTS answers (
                        session_id TEXT NOT NULL,
                        question_index INTEGER NOT NULL,
                        payload TEXT NOT NULL,
                        PRIMARY KEY (session_id, question_index)
                    );

                    CREATE TABLE IF NOT EXISTS question_bank (
                        role_category TEXT NOT NULL,
                        question_id TEXT NOT NULL,
                        difficulty TEXT NOT NULL,
                        topic TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        PRIMARY KEY (role_category, question_id)
                    );
                    """
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def create_session(self, session: Session) -> None:
        self.update_session(session)

    def get_session(self, session_id: str, user_id: str | None = None) -> Session | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT payload FROM sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None:
                    return None
                session = _row_to_session(json.loads(row["payload"]))
                if user_id and session.user_id != user_id:
                    return None
                return session
            finally:
                self._close_if_needed(conn)

    def update_session(self, session: Session) -> None:
        payload = json.dumps(session.to_dict())
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO sessions (
                        session_id, user_id, role, category, topic, status,
                        overall_score, created_at, updated_at, payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        status = excluded.status,
                        overall_score = excluded.overall_score,
                        updated_at = excluded.updated_at,
                        payload = excluded.payload
                    """,
                    (
                        session.session_id,
                        session.user_id,
                        session.role,
                        session.category,
                        session.topic,
                        session.status,
                        session.overall_score,
                        session.created_at,
                        session.updated_at,
                        payload,
                    ),
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def list_sessions(self, user_id: str, limit: int = 25) -> list[Session]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT payload FROM sessions
                    WHERE user_id = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
                return [_row_to_session(json.loads(row["payload"])) for row in rows]
            finally:
                self._close_if_needed(conn)

    def save_answer(self, record: AnswerRecord) -> None:
        payload = json.dumps(record.to_dict())
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO answers (session_id, question_index, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT(session_id, question_index) DO UPDATE SET
                        payload = excluded.payload
                    """,
                    (record.session_id, record.question_index, payload),
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)

    def list_answers(self, session_id: str) -> list[AnswerRecord]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    """
                    SELECT payload FROM answers
                    WHERE session_id = ?
                    ORDER BY question_index ASC
                    """,
                    (session_id,),
                ).fetchall()
                return [_row_to_answer(json.loads(row["payload"])) for row in rows]
            finally:
                self._close_if_needed(conn)

    def get_questions(
        self,
        role: str,
        category: str,
        difficulty: str | None = None,
        topic: str | None = None,
    ) -> list[Question]:
        role_category = f"{role}#{category}"
        with self._lock:
            conn = self._connect()
            try:
                if difficulty:
                    rows = conn.execute(
                        """
                        SELECT payload FROM question_bank
                        WHERE role_category = ? AND difficulty = ?
                        """,
                        (role_category, difficulty),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT payload FROM question_bank WHERE role_category = ?",
                        (role_category,),
                    ).fetchall()
                questions = [_row_to_question(json.loads(row["payload"])) for row in rows]
            finally:
                self._close_if_needed(conn)

        if topic:
            topic_lower = topic.strip().lower()
            exact = [q for q in questions if q.topic.strip().lower() == topic_lower]
            if exact:
                return exact
        return questions

    def save_question(self, question: Question) -> None:
        role_category = f"{question.role}#{question.category}"
        payload = json.dumps(question.to_dict())
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO question_bank (
                        role_category, question_id, difficulty, topic, payload
                    ) VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(role_category, question_id) DO UPDATE SET
                        payload = excluded.payload
                    """,
                    (
                        role_category,
                        question.question_id,
                        question.difficulty,
                        question.topic,
                        payload,
                    ),
                )
                conn.commit()
            finally:
                self._close_if_needed(conn)


class DynamoDBStore:
    """AWS DynamoDB persistence using Sessions, Answers, and QuestionBank tables."""

    def __init__(
        self,
        region_name: str,
        sessions_table_name: str,
        answers_table_name: str,
        question_bank_table_name: str,
    ) -> None:
        dynamodb = boto3.resource("dynamodb", region_name=region_name)
        self._sessions = dynamodb.Table(sessions_table_name)
        self._answers = dynamodb.Table(answers_table_name)
        self._question_bank = dynamodb.Table(question_bank_table_name)

    def create_session(self, session: Session) -> None:
        self.update_session(session)

    def get_session(self, session_id: str, user_id: str | None = None) -> Session | None:
        if user_id:
            resp = self._sessions.get_item(
                Key={"userId": user_id, "sessionId": session_id}
            )
            item = resp.get("Item")
            if item:
                return _row_to_session(_from_dynamo(item["payload"]))

        resp = self._sessions.query(
            IndexName="sessionId-index",
            KeyConditionExpression=Key("sessionId").eq(session_id),
            Limit=1,
        )
        items = resp.get("Items", [])
        if not items:
            return None
        session = _row_to_session(_from_dynamo(items[0]["payload"]))
        if user_id and session.user_id != user_id:
            return None
        return session

    def update_session(self, session: Session) -> None:
        item = {
            "userId": session.user_id,
            "sessionId": session.session_id,
            "role": session.role,
            "category": session.category,
            "topic": session.topic,
            "status": session.status,
            "createdAt": session.created_at,
            "updatedAt": session.updated_at,
            "payload": _to_dynamo(session.to_dict()),
        }
        if session.overall_score is not None:
            item["overallScore"] = _to_dynamo(session.overall_score)
        self._sessions.put_item(Item=item)

    def list_sessions(self, user_id: str, limit: int = 25) -> list[Session]:
        resp = self._sessions.query(
            KeyConditionExpression=Key("userId").eq(user_id),
        )
        sessions = [
            _row_to_session(_from_dynamo(item["payload"]))
            for item in resp.get("Items", [])
        ]
        sessions.sort(key=lambda s: s.created_at, reverse=True)
        return sessions[:limit]

    def save_answer(self, record: AnswerRecord) -> None:
        self._answers.put_item(
            Item={
                "sessionId": record.session_id,
                "questionIndex": record.question_index,
                "payload": _to_dynamo(record.to_dict()),
            }
        )

    def list_answers(self, session_id: str) -> list[AnswerRecord]:
        resp = self._answers.query(
            KeyConditionExpression=Key("sessionId").eq(session_id),
            ScanIndexForward=True,
        )
        return [
            _row_to_answer(_from_dynamo(item["payload"]))
            for item in resp.get("Items", [])
        ]

    def get_questions(
        self,
        role: str,
        category: str,
        difficulty: str | None = None,
        topic: str | None = None,
    ) -> list[Question]:
        role_category = f"{role}#{category}"
        resp = self._question_bank.query(
            KeyConditionExpression=Key("roleCategory").eq(role_category),
        )
        questions = [
            _row_to_question(_from_dynamo(item["payload"]))
            for item in resp.get("Items", [])
        ]
        if difficulty:
            questions = [q for q in questions if q.difficulty == difficulty]
        if topic:
            topic_lower = topic.strip().lower()
            exact = [q for q in questions if q.topic.strip().lower() == topic_lower]
            if exact:
                return exact
        return questions

    def save_question(self, question: Question) -> None:
        role_category = f"{question.role}#{question.category}"
        self._question_bank.put_item(
            Item={
                "roleCategory": role_category,
                "questionId": question.question_id,
                "difficulty": question.difficulty,
                "topic": question.topic,
                "payload": _to_dynamo(question.to_dict()),
            }
        )
