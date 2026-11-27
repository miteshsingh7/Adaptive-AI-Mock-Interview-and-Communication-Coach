import { useState } from "react";
import { ArrowRightIcon } from "./Icons";

function ScoreTrendChart({ sessions }) {
  const [activeIdx, setActiveIdx] = useState(null);

  const scored = [...sessions]
    .filter((s) => typeof s.overall_score === "number")
    .reverse();

  if (scored.length < 2) {
    return (
      <div className="recessed-block prose" style={{ marginTop: 12 }}>
        Complete at least 2 scored sessions to plot a score trend.
      </div>
    );
  }

  const width = 680;
  const height = 210;
  const padLeft = 60;
  const padRight = 28;
  const padTop = 30;
  const padBottom = 34;
  const innerW = width - padLeft - padRight;
  const innerH = height - padTop - padBottom;

  const points = scored.map((s, idx) => {
    const x = padLeft + (idx / (scored.length - 1)) * innerW;
    const y = padTop + ((5 - s.overall_score) / 4) * innerH;
    return {
      x,
      y,
      score: s.overall_score,
      label: `S${idx + 1}`,
      role: s.role,
      topic: s.topic,
    };
  });

  const polyline = points.map((p) => `${p.x},${p.y}`).join(" ");
  const labelStride = points.length > 12 ? Math.ceil(points.length / 8) : 1;
  const activePoint =
    activeIdx !== null && points[activeIdx] ? points[activeIdx] : null;

  return (
    <div className="chart-wrap">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="chart-svg"
        role="img"
        aria-label="Score trend across completed sessions"
      >
        {[1, 2, 3, 4, 5].map((tick) => {
          const y = padTop + ((5 - tick) / 4) * innerH;
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="#E7E2D8"
                strokeWidth="1"
              />
              <text
                x={12}
                y={y + 4}
                fontSize="11"
                fontFamily="IBM Plex Mono, monospace"
                fill="#635D56"
              >
                {tick}.0
              </text>
            </g>
          );
        })}

        <polyline
          fill="none"
          stroke="#B84A2E"
          strokeWidth="2.25"
          strokeLinejoin="round"
          strokeLinecap="round"
          points={polyline}
        />

        {points.map((p, idx) => {
          const isActive = activeIdx === idx;
          const showXLabel =
            idx === 0 || idx === points.length - 1 || idx % labelStride === 0;
          return (
            <g key={idx}>
              {showXLabel && (
                <text
                  x={p.x}
                  y={height - 10}
                  textAnchor="middle"
                  fontSize="11"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="#635D56"
                >
                  {p.label}
                </text>
              )}

              <g
                className="chart-point-group"
                tabIndex={0}
                role="button"
                aria-label={`${p.label}: ${p.role}, ${p.topic}, score ${p.score.toFixed(
                  2
                )} out of 5`}
                onMouseEnter={() => setActiveIdx(idx)}
                onMouseLeave={() => setActiveIdx(null)}
                onFocus={() => setActiveIdx(idx)}
                onBlur={() => setActiveIdx(null)}
                onClick={() => setActiveIdx(idx)}
              >
                <circle
                  cx={p.x}
                  cy={p.y}
                  r={12}
                  fill="transparent"
                />
                <circle
                  cx={p.x}
                  cy={p.y}
                  r={isActive ? 6 : 4.5}
                  fill={isActive ? "#9C3B22" : "#B84A2E"}
                  stroke="#FFFDF9"
                  strokeWidth="2"
                />
                <text
                  x={p.x}
                  y={p.y - 12}
                  textAnchor="middle"
                  fontSize="11"
                  fontWeight="500"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="#181715"
                >
                  {p.score.toFixed(1)}
                </text>
              </g>
            </g>
          );
        })}
      </svg>

      <div className="chart-inspector">
        {activePoint
          ? `${activePoint.label}: ${activePoint.role} · ${activePoint.topic} · ${activePoint.score.toFixed(
              2
            )} / 5.00`
          : "Hover or focus a point to inspect session details."}
      </div>
    </div>
  );
}

export default function HistoryView({
  history,
  loading,
  actionLoading = false,
  onViewReport,
  onResumeSession,
  onStartNew,
}) {
  if (loading) {
    return <div className="pane-surface">Loading session history...</div>;
  }

  const sessions = history?.sessions || [];
  const completedSessions = sessions.filter((s) => s.status === "completed");
  const latestScored = sessions.find(
    (s) => typeof s.overall_score === "number"
  );

  return (
    <div className="stack">
      <section className="pane-surface" aria-label="Candidate Session History">
        <div className="row-between">
          <div>
            <span className="meta-label">Candidate Archive</span>
            <h1 className="page-title" style={{ marginTop: 4 }}>
              Session History
            </h1>
            <p className="page-subhead">
              User: <span className="num">{history?.user_id || "demo-user"}</span>{" "}
              · <span className="num">{sessions.length}</span> session
              {sessions.length === 1 ? "" : "s"}
            </p>
          </div>
        </div>

        <div className="kpi-strip">
          <div className="kpi-cell">
            <div className="meta-label">Sessions</div>
            <div className="kpi-val num">{sessions.length}</div>
          </div>
          <div className="kpi-cell">
            <div className="meta-label">Completed</div>
            <div className="kpi-val num">{completedSessions.length}</div>
          </div>
          <div className="kpi-cell">
            <div className="meta-label">Average Score</div>
            <div className="kpi-val num">
              {typeof history?.average_score === "number"
                ? `${history.average_score.toFixed(2)} / 5`
                : "N/A"}
            </div>
          </div>
          <div className="kpi-cell">
            <div className="meta-label">Latest Score</div>
            <div className="kpi-val num">
              {typeof latestScored?.overall_score === "number"
                ? `${latestScored.overall_score.toFixed(2)} / 5`
                : "N/A"}
            </div>
          </div>
        </div>

        <div className="hairline-top">
          <h2 className="section-title">Score Trend (1.0 to 5.0)</h2>
          <ScoreTrendChart sessions={sessions} />
        </div>

        <div className="hairline-top">
          <h2 className="section-title">Session Ledger</h2>

          {sessions.length === 0 ? (
            <div className="recessed-block stack-sm" style={{ marginTop: 12 }}>
              <p className="prose" style={{ margin: 0 }}>
                No interview sessions recorded for this user yet. Start a
                3-question or 5-question drill to build your rubric history.
              </p>
              <div>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={onStartNew}
                >
                  Start First Session <ArrowRightIcon size={15} />
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="history-table-wrap">
                <table className="history-table">
                  <thead>
                    <tr>
                      <th>Role</th>
                      <th>Track &amp; Topic</th>
                      <th className="numeric">Progress</th>
                      <th className="numeric">Score</th>
                      <th>Status</th>
                      <th className="numeric">Date</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessions.map((s) => (
                      <tr key={s.session_id}>
                        <td>
                          <strong>{s.role}</strong>
                        </td>
                        <td>
                          {s.category} · {s.topic}
                        </td>
                        <td className="numeric">
                          {s.questions_answered ?? s.main_questions_answered} /{" "}
                          {s.total_questions}
                        </td>
                        <td className="numeric">
                          {typeof s.overall_score === "number"
                            ? `${s.overall_score.toFixed(2)} / 5`
                            : "--"}
                        </td>
                        <td>
                          <span
                            className={`badge-tonal ${
                              s.status === "completed"
                                ? "badge-tonal--pass"
                                : "badge-tonal--warn"
                            }`}
                          >
                            {s.status}
                          </span>
                        </td>
                        <td
                          className="numeric"
                          style={{
                            fontSize: "0.78rem",
                            color: "var(--ink-muted)",
                          }}
                        >
                          {s.created_at
                            ? new Date(s.created_at).toLocaleString()
                            : "--"}
                        </td>
                        <td>
                          {s.status === "completed" ? (
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => onViewReport(s.session_id)}
                              disabled={actionLoading}
                            >
                              View Report
                            </button>
                          ) : (
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => onResumeSession(s.session_id)}
                              disabled={actionLoading}
                            >
                              Resume
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="history-mobile-list">
                {sessions.map((s) => (
                  <div className="history-mobile-row" key={s.session_id}>
                    <div className="row-between">
                      <strong>{s.role}</strong>
                      <span
                        className={`badge-tonal ${
                          s.status === "completed"
                            ? "badge-tonal--pass"
                            : "badge-tonal--warn"
                        }`}
                      >
                        {s.status}
                      </span>
                    </div>

                    <div
                      style={{
                        fontSize: "0.875rem",
                        color: "var(--ink-secondary)",
                      }}
                    >
                      {s.category} · {s.topic}
                    </div>

                    <div
                      className="num"
                      style={{
                        fontSize: "0.78rem",
                        color: "var(--ink-muted)",
                      }}
                    >
                      {s.created_at
                        ? new Date(s.created_at).toLocaleString()
                        : "--"}
                    </div>

                    <div className="row-between">
                      <span className="num" style={{ fontSize: "0.875rem" }}>
                        {s.questions_answered ?? s.main_questions_answered} /{" "}
                        {s.total_questions} answered ·{" "}
                        {typeof s.overall_score === "number"
                          ? `${s.overall_score.toFixed(2)} / 5`
                          : "--"}
                      </span>

                      {s.status === "completed" ? (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onViewReport(s.session_id)}
                          disabled={actionLoading}
                        >
                          View Report
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => onResumeSession(s.session_id)}
                          disabled={actionLoading}
                        >
                          Resume
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
