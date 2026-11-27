"""Tests for SQLiteStore and DynamoDBStore (via moto)."""

from __future__ import annotations

import boto3
from moto import mock_aws

from app.models.schemas import AnswerRecord, EvaluationResult, Question, Session
from app.models.store import DynamoDBStore, SQLiteStore


def _sample_session(session_id: str = "sess-1", user_id: str = "u1") -> Session:
    return Session(
        session_id=session_id,
        user_id=user_id,
        role="Associate Software Engineer",
        category="technical",
        topic="Python",
        status="in_progress",
        total_questions=5,
        main_questions_asked=1,
        main_questions_answered=0,
        current_difficulty="easy",
        current_question={"question_id": "q1", "question_text": "What is a dict?"},
        pending_follow_up=None,
        asked_question_ids=("q1",),
        overall_score=None,
        created_at="2026-11-25T10:00:00+00:00",
        updated_at="2026-11-25T10:00:00+00:00",
    )


def _sample_answer(session_id: str = "sess-1", idx: int = 1) -> AnswerRecord:
    return AnswerRecord(
        session_id=session_id,
        question_index=idx,
        question_id="q1",
        question_text="What is a dict?",
        difficulty="easy",
        is_follow_up=False,
        answer_text="Hash map mapping keys to values.",
        evaluation=EvaluationResult(
            scores={"technical_accuracy": 4, "clarity": 4, "completeness": 4, "structure": 4},
            overall=4.0,
            strengths=("Accurate",),
            gaps=("Mention hash collisions",),
            communication_notes=("Clear phrasing",),
            sample_answer="A Python dict is an O(1) average hash table.",
            follow_up_type="harder",
            follow_up_question="How are collisions handled in CPython?",
        ),
        created_at="2026-11-25T10:01:00+00:00",
    )


def test_sqlite_store_roundtrip():
    store = SQLiteStore(":memory:")
    sess = _sample_session()
    store.create_session(sess)

    loaded = store.get_session("sess-1")
    assert loaded is not None
    assert loaded.role == "Associate Software Engineer"
    assert store.get_session("sess-1", user_id="other") is None

    store.save_answer(_sample_answer())
    answers = store.list_answers("sess-1")
    assert len(answers) == 1
    assert answers[0].evaluation.overall == 4.0

    q = Question(
        question_id="q-py-1",
        role="Associate Software Engineer",
        category="technical",
        topic="Python",
        difficulty="easy",
        question_text="Explain list vs tuple.",
    )
    store.save_question(q)
    qs = store.get_questions("Associate Software Engineer", "technical", "easy", "Python")
    assert len(qs) == 1
    assert qs[0].question_id == "q-py-1"


@mock_aws
def test_dynamodb_store_roundtrip_with_moto():
    ddb = boto3.client("dynamodb", region_name="ap-southeast-2")
    ddb.create_table(
        TableName="Sessions",
        KeySchema=[
            {"AttributeName": "userId", "KeyType": "HASH"},
            {"AttributeName": "sessionId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "userId", "AttributeType": "S"},
            {"AttributeName": "sessionId", "AttributeType": "S"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "sessionId-index",
                "KeySchema": [{"AttributeName": "sessionId", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.create_table(
        TableName="Answers",
        KeySchema=[
            {"AttributeName": "sessionId", "KeyType": "HASH"},
            {"AttributeName": "questionIndex", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "sessionId", "AttributeType": "S"},
            {"AttributeName": "questionIndex", "AttributeType": "N"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.create_table(
        TableName="QuestionBank",
        KeySchema=[
            {"AttributeName": "roleCategory", "KeyType": "HASH"},
            {"AttributeName": "questionId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "roleCategory", "AttributeType": "S"},
            {"AttributeName": "questionId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )

    store = DynamoDBStore("ap-southeast-2", "Sessions", "Answers", "QuestionBank")
    sess = _sample_session(session_id="sess-ddb-1", user_id="student-1")
    store.create_session(sess)

    # Lookup with user_id (GetItem) and without user_id (GSI Query)
    assert store.get_session("sess-ddb-1", user_id="student-1") is not None
    assert store.get_session("sess-ddb-1") is not None

    store.save_answer(_sample_answer(session_id="sess-ddb-1", idx=1))
    answers = store.list_answers("sess-ddb-1")
    assert len(answers) == 1
    assert answers[0].evaluation.overall == 4.0

    sessions = store.list_sessions("student-1")
    assert len(sessions) == 1
    assert sessions[0].session_id == "sess-ddb-1"
