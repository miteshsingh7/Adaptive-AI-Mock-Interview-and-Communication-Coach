import { useState } from "react";
import { ArrowRightIcon, ChevronDownIcon } from "./Icons";

const RUBRIC_LABELS = {
  technical_accuracy: "Technical Accuracy",
  clarity: "Clarity",
  completeness: "Completeness",
  structure: "Structure / STAR",
};

const RUBRIC_DESCRIPTIONS = {
  technical_accuracy: "Correctness, constraints, trade-offs, and verification.",
  clarity: "Direct phrasing without filler or ambiguous claims.",
  completeness: "Covers edge cases, failure modes, and key requirements.",
  structure: "Logical progression or STAR (Situation, Task, Action, Result).",
};

function difficultyVariant(level) {
  if (level === "easy") return "badge-tonal--pass";
  if (level === "medium") return "badge-tonal--warn";
  if (level === "hard") return "badge-tonal--gap";
  return "";
}

export default function InterviewSession({
  session,
  question,
  evaluationData,
  submittedAnswer = "",
  draftAnswer,
  onDraftChange,
  loading,
  reportLoading = false,
  onSubmitAnswer,
  onNextQuestion,
  onViewReport,
}) {
  const [localAnswer, setLocalAnswer] = useState("");
  const [showHints, setShowHints] = useState(false);
  const [showSample, setShowSample] = useState(false);

  const answer = draftAnswer !== undefined ? draftAnswer : localAnswer;
  const setAnswer = (val) => {
    if (onDraftChange) {
      onDraftChange(val);
    } else {
      setLocalAnswer(val);
    }
  };

  const answeredCount =
    session.questions_answered ?? session.main_questions_answered ?? 0;
  const evaluation = evaluationData?.evaluation;
  const currentNum = Math.min(
    evaluation ? answeredCount : answeredCount + 1,
    session.total_questions
  );
  const progressPct = Math.min(
    100,
    Math.round((answeredCount / session.total_questions) * 100)
  );
  const wordCount = answer.trim() ? answer.trim().split(/\s+/).length : 0;

  const submittedText =
    evaluationData?.answer_record?.answer_text || submittedAnswer || answer;
  const submittedWordCount = submittedText.trim()
    ? submittedText.trim().split(/\s+/).length
    : 0;

  const promptText = evaluation
    ? evaluationData?.answer_record?.question_text || question?.question_text
    : question?.question_text;

  const activeDifficulty =
    question?.difficulty || session.current_difficulty || "easy";

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!answer.trim() || loading) return;
    onSubmitAnswer(answer);
  };

  const handleNextClick = (options = {}) => {
    setAnswer("");
    setShowHints(false);
    setShowSample(false);
    onNextQuestion(options);
  };

  const hasFollowUp = Boolean(evaluationData?.has_pending_follow_up);
  const hasStretchFollowUp = Boolean(evaluationData?.has_stretch_follow_up);
  const isCompleted = Boolean(evaluationData?.completed);

  const activeRubricKeys =
    session.category === "behavioral"
      ? ["clarity", "completeness", "structure"]
      : ["technical_accuracy", "clarity", "completeness", "structure"];

  const scoreEntries = evaluation
    ? Object.entries(evaluation.scores || {}).filter(
        ([, val]) => typeof val === "number"
      )
    : [];

  return (
    <div className="stack">
      <div className="session-header">
        <div className="row-between">
          <div>
            <div className="meta-label">
              {session.role} · {session.category} · {session.topic}
            </div>
            <h1 className="session-counter">
              Question <span className="num">{currentNum}</span> of{" "}
              <span className="num">{session.total_questions}</span>
            </h1>
          </div>
          <div className="button-group">
            {question?.is_follow_up && (
              <span className="badge-tonal badge-tonal--accent">
                {question?.follow_up_kind === "harder"
                  ? "Stretch Follow-up"
                  : "Probing Follow-up"}
              </span>
            )}
            <span
              className={`badge-tonal ${difficultyVariant(activeDifficulty)}`}
            >
              {activeDifficulty}
            </span>
          </div>
        </div>

        <div
          className="progress-track"
          role="progressbar"
          aria-valuenow={progressPct}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Session progress"
        >
          <div className="progress-fill" style={{ width: `${progressPct}%` }} />
        </div>
      </div>

      <div className="studio-split">
        <section
          className="pane-surface"
          aria-label="Question Prompt and Candidate Response"
        >
          {question?.is_follow_up &&
            question?.parent_question_text &&
            !evaluation && (
              <div className="recessed-block" style={{ marginBottom: 16 }}>
                <div className="meta-label" style={{ marginBottom: 4 }}>
                  Follow-up Context
                </div>
                <p className="prose" style={{ margin: 0, fontSize: "0.875rem" }}>
                  {question.parent_question_text}
                </p>
              </div>
            )}

          {promptText && <h2 className="prompt-heading prose">{promptText}</h2>}

          {!evaluation && question && (
            <div className="stack-sm" style={{ marginTop: 18 }}>
              {question.hints && question.hints.length > 0 && (
                <div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    aria-expanded={showHints}
                    onClick={() => setShowHints((prev) => !prev)}
                  >
                    {showHints ? "Hide Hints" : "Show Hints"}{" "}
                    <ChevronDownIcon size={14} rotated={showHints} />
                  </button>
                  {showHints && (
                    <div className="recessed-block" style={{ marginTop: 8 }}>
                      <span className="meta-label">Prompt Hints</span>
                      <ul className="hints-list prose">
                        {question.hints.map((h, i) => (
                          <li key={i}>{h}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              <form onSubmit={handleSubmit} className="stack-sm">
                <div className="field">
                  <label htmlFor="answer-textarea" className="meta-label">
                    Your Response
                  </label>
                  <textarea
                    id="answer-textarea"
                    rows={9}
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    onKeyDown={(e) => {
                      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                        handleSubmit(e);
                      }
                    }}
                    placeholder={
                      session.category === "behavioral"
                        ? "Structure with STAR: Situation, Task, Action (what you did), and measurable Result..."
                        : "Explain your approach clearly, cover trade-offs, and mention edge cases or verification..."
                    }
                  />
                </div>

                <div className="row-between">
                  <span className="composer-meta">
                    <span>
                      <span className="num">{wordCount}</span> words
                    </span>
                    <kbd className="keycap">Cmd/Ctrl + Enter</kbd>
                    <span>to submit</span>
                  </span>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={loading || !answer.trim()}
                  >
                    {loading ? (
                      "Evaluating..."
                    ) : (
                      <>
                        Submit Answer <ArrowRightIcon size={15} />
                      </>
                    )}
                  </button>
                </div>
              </form>
            </div>
          )}

          {evaluation && (
            <div className="hairline-top">
              <div className="row-between">
                <span className="meta-label">Submitted Response</span>
                <span className="meta-label num">
                  {submittedWordCount} words
                </span>
              </div>
              <div className="recessed-block submitted-manuscript prose">
                {submittedText}
              </div>
            </div>
          )}
        </section>

        <aside className="pane-surface" aria-label="Rubric Feedback">
          {!evaluation ? (
            <div>
              <span className="meta-label">Grading Criteria</span>
              <h2 className="section-title" style={{ marginTop: 4 }}>
                Active Rubric
              </h2>

              <div className="rubric-list" style={{ marginTop: 14 }}>
                {activeRubricKeys.map((key) => (
                  <div className="hairline-row" key={key}>
                    <div className="row-between">
                      <span className="subsection-title">
                        {RUBRIC_LABELS[key]}
                      </span>
                      <span className="meta-label num">1-5</span>
                    </div>
                    <p
                      className="prose muted-prose"
                      style={{ margin: "4px 0 0", fontSize: "0.875rem" }}
                    >
                      {RUBRIC_DESCRIPTIONS[key]}
                    </p>
                  </div>
                ))}
              </div>

              <div className="recessed-block" style={{ marginTop: 18 }}>
                <p
                  className="prose muted-prose"
                  style={{ margin: 0, fontSize: "0.875rem" }}
                >
                  Submit your response to see dimension scores, targeted gaps,
                  and an optional sample answer.
                </p>
              </div>
            </div>
          ) : (
            <div className="stack-sm">
              <div className="row-between">
                <div>
                  <span className="meta-label">Evaluation</span>
                  <h2 className="section-title" style={{ marginTop: 2 }}>
                    Rubric Critique
                  </h2>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div className="score-hero num">
                    {evaluation.overall.toFixed(1)}
                    <span className="score-denom"> / 5.0</span>
                  </div>
                  <div className="meta-label">Overall</div>
                </div>
              </div>

              {isCompleted ? (
                <div className="recessed-callout recessed-callout--pass">
                  <strong>Session complete.</strong> All{" "}
                  <span className="num">{session.total_questions}</span>{" "}
                  responses have been evaluated.
                </div>
              ) : hasFollowUp ? (
                <div className="recessed-callout recessed-callout--warn">
                  <strong>Probing follow-up recommended</strong> (score below{" "}
                  <span className="num">3.0</span>):{" "}
                  <em>&ldquo;{evaluation.follow_up_question}&rdquo;</em>
                </div>
              ) : evaluation.overall >= 4.0 ? (
                <div className="recessed-callout recessed-callout--pass">
                  <strong>Strong response</strong> (score{" "}
                  <span className="num">4.0</span> or higher). Next difficulty:{" "}
                  <strong>{evaluationData.session.current_difficulty}</strong>.
                  {hasStretchFollowUp && (
                    <span>
                      {" "}
                      Optional stretch follow-up:{" "}
                      <em>&ldquo;{evaluation.follow_up_question}&rdquo;</em>
                    </span>
                  )}
                </div>
              ) : evaluation.overall < 3.0 ? (
                <div className="recessed-callout recessed-callout--warn">
                  <strong>Additional detail needed</strong> (score below{" "}
                  <span className="num">3.0</span>). Next difficulty:{" "}
                  <strong>{evaluationData.session.current_difficulty}</strong>.
                </div>
              ) : (
                <div className="recessed-callout">
                  <strong>Steady progress.</strong> Next question remains at{" "}
                  <strong>{evaluationData.session.current_difficulty}</strong>{" "}
                  difficulty.
                </div>
              )}

              <div className="hairline-top">
                <div className="rubric-list">
                  {scoreEntries.map(([key, val]) => (
                    <div className="rubric-row" key={key}>
                      <div className="rubric-head">
                        <span>{RUBRIC_LABELS[key] || key}</span>
                        <span className="num">{val} / 5</span>
                      </div>
                      <div className="rubric-bar">
                        <div style={{ width: `${(val / 5) * 100}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="hairline-top" style={{ paddingTop: 4 }}>
                <div className="critique-section">
                  <h3
                    className="subsection-title"
                    style={{ color: "var(--pass-ink)" }}
                  >
                    Strengths
                  </h3>
                  <ul className="critique-list prose">
                    {evaluation.strengths.map((s, idx) => (
                      <li key={idx}>{s}</li>
                    ))}
                  </ul>
                </div>

                <div className="critique-section">
                  <h3
                    className="subsection-title"
                    style={{ color: "var(--gap-ink)" }}
                  >
                    Gaps to Address
                  </h3>
                  <ul className="critique-list prose">
                    {evaluation.gaps.map((g, idx) => (
                      <li key={idx}>{g}</li>
                    ))}
                  </ul>
                </div>

                <div className="critique-section">
                  <h3 className="subsection-title">Communication Notes</h3>
                  <ul className="critique-list prose">
                    {evaluation.communication_notes.map((c, idx) => (
                      <li key={idx}>{c}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  aria-expanded={showSample}
                  onClick={() => setShowSample((prev) => !prev)}
                >
                  {showSample
                    ? "Hide Sample Answer"
                    : "View Stronger Sample Answer"}{" "}
                  <ChevronDownIcon size={14} rotated={showSample} />
                </button>
                {showSample && (
                  <div
                    className="recessed-block prose"
                    style={{ marginTop: 10, fontSize: "0.875rem" }}
                  >
                    {evaluation.sample_answer}
                  </div>
                )}
              </div>

              <div className="hairline-top row-between">
                <span className="meta-label">
                  Progress:{" "}
                  <span className="num">
                    {answeredCount} / {session.total_questions}
                  </span>{" "}
                  answered
                </span>

                {isCompleted ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={onViewReport}
                    disabled={reportLoading}
                  >
                    {reportLoading ? (
                      "Loading Report..."
                    ) : (
                      <>
                        View Performance Report <ArrowRightIcon size={15} />
                      </>
                    )}
                  </button>
                ) : (
                  <div className="button-group">
                    {hasFollowUp && (
                      <>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() =>
                            handleNextClick({ skipFollowup: true })
                          }
                          disabled={loading}
                        >
                          Skip Follow-up
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary"
                          onClick={() => handleNextClick()}
                          disabled={loading}
                        >
                          {loading ? (
                            "Loading..."
                          ) : (
                            <>
                              Answer Probing Follow-up{" "}
                              <ArrowRightIcon size={15} />
                            </>
                          )}
                        </button>
                      </>
                    )}
                    {!hasFollowUp && hasStretchFollowUp && (
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() =>
                          handleNextClick({ useStretchFollowup: true })
                        }
                        disabled={loading}
                      >
                        Try Stretch Follow-up
                      </button>
                    )}
                    {!hasFollowUp && (
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={() => handleNextClick()}
                        disabled={loading}
                      >
                        {loading ? (
                          "Loading..."
                        ) : (
                          <>
                            Next Question <ArrowRightIcon size={15} />
                          </>
                        )}
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
