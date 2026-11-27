import { useState } from "react";
import { ArrowRightIcon, ChevronDownIcon } from "./Icons";

const LABELS = {
  technical_accuracy: "Technical Accuracy",
  clarity: "Clarity & Conciseness",
  completeness: "Completeness",
  structure: "Structure / STAR",
};

function difficultyVariant(level) {
  if (level === "easy") return "badge-tonal--pass";
  if (level === "medium") return "badge-tonal--warn";
  if (level === "hard") return "badge-tonal--gap";
  return "";
}

export default function SessionReport({
  report,
  onPracticeAgain,
  onOpenHistory,
}) {
  const [expandedIdx, setExpandedIdx] = useState(0);

  if (!report) return null;
  const { session } = report;

  const dimEntries = Object.entries(report.dimension_averages || {}).filter(
    ([, avg]) => typeof avg === "number"
  );
  const improvementTips = report.improvement_tips || [];
  const topStrengths = report.top_strengths || [];
  const topGaps = report.top_gaps || [];
  const breakdown = report.breakdown || [];
  const overallScore =
    typeof report.overall_score === "number" ? report.overall_score : 0;

  return (
    <div className="stack">
      <section className="pane-surface" aria-label="Session Performance Summary">
        <div className="row-between">
          <div>
            <span className="meta-label">Performance Dossier</span>
            <h1 className="page-title" style={{ marginTop: 4 }}>
              {session.role}
            </h1>
            <p className="page-subhead prose" style={{ marginTop: 6 }}>
              {session.category} · {session.topic} ·{" "}
              <span className="num">{report.questions_answered}</span> responses
              evaluated · {session.status}
            </p>
          </div>

          <div style={{ textAlign: "right" }}>
            <div className="score-hero num">
              {overallScore.toFixed(2)}
              <span className="score-denom"> / 5.00</span>
            </div>
            <div className="meta-label">Session Average</div>
          </div>
        </div>

        <div className="hairline-top">
          <h2 className="section-title">Rubric Dimension Averages</h2>
          {dimEntries.length === 0 ? (
            <div className="recessed-block prose" style={{ marginTop: 12 }}>
              No rubric dimensions scored yet. Complete at least one question to
              view dimension averages.
            </div>
          ) : (
            <div className="rubric-ledger">
              {dimEntries.map(([dim, avg]) => (
                <div className="rubric-ledger-item" key={dim}>
                  <div className="rubric-head">
                    <span>{LABELS[dim] || dim}</span>
                    <span className="num">{avg.toFixed(2)} / 5</span>
                  </div>
                  <div className="rubric-bar">
                    <div style={{ width: `${(avg / 5) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {improvementTips.length > 0 && (
          <div className="hairline-top">
            <div className="recessed-callout recessed-callout--accent">
              <h2 className="subsection-title">Priority Improvement Plan</h2>
              <ol className="numbered-ledger prose">
                {improvementTips.map((tip, i) => (
                  <li key={i}>
                    <span className="meta-label num">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <span>{tip}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}

        <div className="hairline-top ledger-two-col">
          <div>
            <h2
              className="subsection-title"
              style={{ color: "var(--pass-ink)" }}
            >
              Consistent Strengths
            </h2>
            {topStrengths.length === 0 ? (
              <p className="prose muted-prose" style={{ fontSize: "0.875rem" }}>
                Complete more questions to surface consistent strengths.
              </p>
            ) : (
              <ul className="critique-list prose">
                {topStrengths.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            )}
          </div>

          <div>
            <h2
              className="subsection-title"
              style={{ color: "var(--gap-ink)" }}
            >
              Recurring Gaps
            </h2>
            {topGaps.length === 0 ? (
              <p className="prose muted-prose" style={{ fontSize: "0.875rem" }}>
                No recurring gaps flagged in this session.
              </p>
            ) : (
              <ul className="critique-list prose">
                {topGaps.map((g, i) => (
                  <li key={i}>{g}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="hairline-top row-between">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onOpenHistory}
          >
            View Session History
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={onPracticeAgain}
          >
            Start Another Practice Session <ArrowRightIcon size={15} />
          </button>
        </div>
      </section>

      <section className="pane-surface" aria-label="Question Breakdown Transcript">
        <span className="meta-label">Transcript</span>
        <h2 className="section-title" style={{ marginTop: 4 }}>
          Question-by-Question Breakdown
        </h2>

        {breakdown.length === 0 ? (
          <div className="recessed-block prose" style={{ marginTop: 14 }}>
            No evaluated questions recorded in this session yet.
          </div>
        ) : (
          <div className="transcript-list">
            {breakdown.map((item, idx) => {
              const isOpen = expandedIdx === idx;
              const itemScores = Object.entries(
                item.evaluation?.scores || {}
              ).filter(([, val]) => typeof val === "number");

              return (
                <div className="transcript-item" key={item.question_index}>
                  <button
                    type="button"
                    className="transcript-trigger"
                    aria-expanded={isOpen}
                    onClick={() => setExpandedIdx(isOpen ? -1 : idx)}
                  >
                    <span className="transcript-trigger-main">
                      <span className="transcript-meta">
                        <span className="meta-label num">
                          #{String(item.question_index).padStart(2, "0")}
                        </span>
                        <span
                          className={`badge-tonal ${difficultyVariant(
                            item.difficulty
                          )}`}
                        >
                          {item.difficulty}
                        </span>
                        {item.is_follow_up && (
                          <span className="badge-tonal badge-tonal--accent">
                            Follow-up
                          </span>
                        )}
                      </span>
                      <span className="transcript-question prose">
                        {item.question_text}
                      </span>
                    </span>

                    <span className="transcript-trigger-right">
                      <span className="num score-inline">
                        {item.evaluation.overall.toFixed(2)} / 5
                      </span>
                      <ChevronDownIcon size={15} rotated={isOpen} />
                    </span>
                  </button>

                  {isOpen && (
                    <div className="transcript-panel">
                      {itemScores.length > 0 && (
                        <div className="chip-row" style={{ marginTop: 0 }}>
                          {itemScores.map(([dim, val]) => (
                            <span className="badge-tonal" key={dim}>
                              {LABELS[dim] || dim}:{" "}
                              <strong className="num">{val}/5</strong>
                            </span>
                          ))}
                        </div>
                      )}

                      <div className="recessed-block">
                        <span className="meta-label">Your Answer</span>
                        <p
                          className="prose submitted-manuscript"
                          style={{ margin: "6px 0 0" }}
                        >
                          {item.answer_text}
                        </p>
                      </div>

                      <div>
                        <h3 className="subsection-title">Communication Notes</h3>
                        <ul className="critique-list prose">
                          {(item.evaluation?.communication_notes || []).map(
                            (n, ni) => (
                              <li key={ni}>{n}</li>
                            )
                          )}
                        </ul>
                      </div>

                      <div>
                        <h3 className="subsection-title">
                          Sample Stronger Answer
                        </h3>
                        <p
                          className="prose muted-prose"
                          style={{ margin: "6px 0 0", fontSize: "0.875rem" }}
                        >
                          {item.evaluation?.sample_answer}
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
