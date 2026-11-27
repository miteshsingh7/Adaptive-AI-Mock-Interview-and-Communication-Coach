"""End-to-end Flask API tests covering adaptive interview flow, follow-ups, report, and history."""

from __future__ import annotations


def test_health_and_roles_endpoints(client):
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.get_json()["status"] == "ok"

    roles_resp = client.get("/roles")
    assert roles_resp.status_code == 200
    data = roles_resp.get_json()
    names = [r["name"] for r in data["roles"]]
    assert "Associate Software Engineer" in names
    assert "Data Analyst" in names
    assert "Frontend Developer" in names


def test_full_adaptive_interview_lifecycle_respects_total_budget(client):
    # Start a 3-question technical session for Associate Software Engineer
    start_resp = client.post(
        "/sessions",
        json={
            "user_id": "alice",
            "role": "Associate Software Engineer",
            "category": "technical",
            "topic": "Python",
            "num_questions": 3,
        },
    )
    assert start_resp.status_code == 201
    start_data = start_resp.get_json()
    session_id = start_data["session"]["session_id"]
    assert start_data["question"]["difficulty"] == "easy"

    # 1) Submit a weak, vague answer -> should trigger question-specific probing follow-up
    weak_resp = client.post(
        f"/sessions/{session_id}/answer",
        json={"answer": "Lists are mutable and tuples are not."},
    )
    assert weak_resp.status_code == 200
    weak_data = weak_resp.get_json()
    assert weak_data["evaluation"]["overall"] < 3.0
    assert weak_data["evaluation"]["follow_up_type"] == "probing"
    assert weak_data["has_pending_follow_up"] is True
    assert weak_data["completed"] is False
    assert weak_data["session"]["questions_answered"] == 1

    # 2) GET /next serves the probing follow-up with parent question context
    followup_next = client.get(f"/sessions/{session_id}/next")
    assert followup_next.status_code == 200
    fu_data = followup_next.get_json()
    assert fu_data["question"]["is_follow_up"] is True
    assert fu_data["question"]["follow_up_kind"] == "probing"
    assert "Explain the difference" in fu_data["question"]["parent_question_text"]

    # 3) Answer the follow-up strongly -> difficulty escalates to medium
    strong_answer = (
        "In Python, lists support in-place mutation and dynamic resizing, while tuples are immutable "
        "sequences. Because tuples of immutable elements are hashable, they can serve as dictionary "
        "keys or set members, and they also have lower memory overhead. For performance, membership "
        "testing in a large list is O(n) whereas converting to a set or dict gives O(1) average lookup "
        "and we verify improvements with unit tests and latency benchmarks."
    )
    fu_submit = client.post(
        f"/sessions/{session_id}/answer",
        json={"answer": strong_answer},
    )
    assert fu_submit.status_code == 200
    assert fu_submit.get_json()["evaluation"]["overall"] >= 4.0
    assert fu_submit.get_json()["session"]["current_difficulty"] == "medium"
    assert fu_submit.get_json()["session"]["questions_answered"] == 2
    assert fu_submit.get_json()["completed"] is False

    # 4) GET /next serves Q3 (main question) at escalated 'medium' difficulty
    q3_resp = client.get(f"/sessions/{session_id}/next")
    assert q3_resp.status_code == 200
    q3_data = q3_resp.get_json()
    assert q3_data["question"]["is_follow_up"] is False
    assert q3_data["question"]["difficulty"] == "medium"

    # 5) Submit strong answer to Q3 -> session completes at exact total_questions=3
    q3_submit = client.post(
        f"/sessions/{session_id}/answer",
        json={"answer": strong_answer},
    )
    assert q3_submit.status_code == 200
    assert q3_submit.get_json()["completed"] is True
    assert q3_submit.get_json()["session"]["questions_answered"] == 3

    # 6) Report should include dimension averages, weakest tips, and exact 3 Q&A records
    report_resp = client.get(f"/sessions/{session_id}/report")
    assert report_resp.status_code == 200
    report = report_resp.get_json()
    assert report["questions_answered"] == 3
    assert len(report["improvement_tips"]) >= 2
    assert "technical_accuracy" in report["dimension_averages"]

    # 7) History should list Alice's completed session
    hist_resp = client.get("/history?user_id=alice")
    assert hist_resp.status_code == 200
    hist = hist_resp.get_json()
    assert hist["count"] == 1
    assert hist["sessions"][0]["session_id"] == session_id
    assert hist["sessions"][0]["status"] == "completed"


def test_five_question_weak_answers_never_exceed_budget(client):
    start = client.post(
        "/sessions",
        json={
            "user_id": "weak-budget",
            "role": "Associate Software Engineer",
            "category": "technical",
            "topic": "Python",
            "num_questions": 5,
            "initial_difficulty": "easy",
        },
    ).get_json()
    sid = start["session"]["session_id"]
    asked_questions = [start["question"]["question_text"]]

    for step in range(5):
        res = client.post(
            f"/sessions/{sid}/answer",
            json={"answer": "I think just use a loop."},
        ).get_json()
        assert res["session"]["questions_answered"] == step + 1
        if step < 4:
            assert res["completed"] is False
            nxt = client.get(f"/sessions/{sid}/next").get_json()
            assert nxt["completed"] is False
            asked_questions.append(nxt["question"]["question_text"])
        else:
            assert res["completed"] is True

    assert len(asked_questions) == 5
    # Verify follow-ups did not repeat the exact same string across different questions
    assert len(set(asked_questions)) == 5


def test_skip_probing_and_opt_in_stretch_followup(client):
    start = client.post(
        "/sessions",
        json={
            "user_id": "controls",
            "role": "Backend Developer",
            "category": "technical",
            "topic": "System Design",
            "num_questions": 3,
            "initial_difficulty": "easy",
        },
    ).get_json()
    sid = start["session"]["session_id"]

    # Weak answer queues probing follow-up
    weak = client.post(f"/sessions/{sid}/answer", json={"answer": "Use Redis."}).get_json()
    assert weak["has_pending_follow_up"] is True

    # Skip probing follow-up -> gets a fresh main question instead
    skipped = client.get(f"/sessions/{sid}/next?skip_followup=true").get_json()
    assert skipped["question"]["is_follow_up"] is False

    # Strong answer queues stretch follow-up
    strong = client.post(
        f"/sessions/{sid}/answer",
        json={
            "answer": (
                "With cache-aside, the application checks Redis first on read and only queries the "
                "database on a cache miss, then populates Redis with a bounded TTL plus jitter. To "
                "prevent a cache stampede when a hot key expires under high concurrency, I use "
                "single-flight locking or stale-while-revalidate, monitor hit rate and query latency "
                "metrics, and verify edge cases with automated integration tests."
            )
        },
    ).get_json()
    assert strong["has_stretch_follow_up"] is True
    assert strong["has_pending_follow_up"] is False

    # Opt into stretch follow-up
    stretch = client.get(f"/sessions/{sid}/next?use_stretch_followup=true").get_json()
    assert stretch["question"]["is_follow_up"] is True
    assert stretch["question"]["follow_up_kind"] == "harder"


def test_five_question_session_serves_unique_questions(client):
    start_resp = client.post(
        "/sessions",
        json={
            "user_id": "bob",
            "role": "Associate Software Engineer",
            "category": "technical",
            "topic": "Python",
            "num_questions": 5,
            "initial_difficulty": "easy",
        },
    )
    assert start_resp.status_code == 201
    data = start_resp.get_json()
    sid = data["session"]["session_id"]
    seen_texts = {data["question"]["question_text"]}

    strong = (
        "First I profile with cProfile to isolate hot paths, then replace O(n) scans with "
        "dict/set O(1) lookups while balancing memory usage, and verify correctness with pytest."
    )
    for idx in range(5):
        ans_resp = client.post(f"/sessions/{sid}/answer", json={"answer": strong})
        assert ans_resp.status_code == 200
        if idx < 4:
            nxt = client.get(f"/sessions/{sid}/next").get_json()
            q_text = nxt["question"]["question_text"]
            assert q_text not in seen_texts
            seen_texts.add(q_text)

    assert len(seen_texts) == 5


def test_validation_and_error_responses(client):
    assert client.post("/sessions", json={"role": "Unknown", "category": "technical"}).status_code == 400
    assert client.post("/sessions", json={"role": "Data Analyst", "category": "invalid"}).status_code == 400
    assert client.get("/sessions/nonexistent/next").status_code == 404
    assert client.get("/sessions/nonexistent/report").status_code == 404

    created = client.post(
        "/sessions",
        json={"role": "Data Analyst", "category": "behavioral", "num_questions": 1},
    ).get_json()
    sid = created["session"]["session_id"]

    assert client.post(f"/sessions/{sid}/answer", json={"answer": "   "}).status_code == 400
    client.post(
        f"/sessions/{sid}/answer",
        json={
            "answer": "Situation: Our dashboard metrics conflicted. Task: Align definitions. Action: Audited SQL joins and documented KPI logic with stakeholders. Result: Reduced reporting errors by 80%."
        },
    )
    # Session is now completed; submitting another answer returns 400
    assert client.post(f"/sessions/{sid}/answer", json={"answer": "extra"}).status_code == 400
