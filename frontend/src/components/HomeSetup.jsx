import { useEffect, useState } from "react";
import { ArrowRightIcon, CheckIcon } from "./Icons";

const DIFFICULTY_LABELS = {
  easy: "Easy",
  medium: "Medium",
  hard: "Hard",
};

export default function HomeSetup({ roles, onStart, loading }) {
  const [selectedRole, setSelectedRole] = useState("");
  const [category, setCategory] = useState("technical");
  const [topic, setTopic] = useState("");
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficulty, setDifficulty] = useState("easy");

  useEffect(() => {
    if (roles.length > 0 && !selectedRole) {
      setSelectedRole(roles[0].name);
      setTopic(roles[0].suggested_topics?.[0] || "");
    }
  }, [roles, selectedRole]);

  const activeRoleObj = roles.find((r) => r.name === selectedRole);
  const suggestedTopics = activeRoleObj?.suggested_topics || [];

  const handleSelectRole = (role) => {
    setSelectedRole(role.name);
    if (category === "technical") {
      setTopic(role.suggested_topics?.[0] || "");
    }
  };

  const handleCategoryChange = (nextCategory) => {
    setCategory(nextCategory);
    if (nextCategory === "behavioral") {
      if (!topic || suggestedTopics.includes(topic)) {
        setTopic("STAR / Behavioral");
      }
    } else if (
      !topic ||
      topic === "STAR / Behavioral" ||
      topic === "STAR / Situational"
    ) {
      setTopic(suggestedTopics[0] || "");
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!selectedRole || loading) return;
    onStart({
      role: selectedRole,
      category,
      topic: category === "technical" ? topic : topic || "STAR / Behavioral",
      num_questions: Number(numQuestions),
      initial_difficulty: difficulty,
    });
  };

  const resolvedTopic =
    category === "technical"
      ? topic.trim() || suggestedTopics[0] || "General"
      : topic.trim() || "STAR / Behavioral";

  return (
    <div className="stack">
      <header className="page-header">
        <h1 className="page-title">Configure Practice Session</h1>
        <p className="page-subhead prose">
          Choose a target role, interview track, and focus topic. Responses are
          graded against four rubric criteria with adaptive follow-up questions.
        </p>
      </header>

      <form className="studio-briefing" onSubmit={handleSubmit}>
        <section className="pane-surface" aria-label="Session Configuration">
          <div className="section-head">
            <span className="meta-label">01</span>
            <h2 className="subsection-title">Target Role</h2>
          </div>

          {roles.length === 0 ? (
            <div className="recessed-block prose">
              Loading target roles. If roles do not appear, confirm the backend
              API is running.
            </div>
          ) : (
            <div className="role-grid">
              {roles.map((role) => {
                const isSelected = selectedRole === role.name;
                return (
                  <button
                    type="button"
                    key={role.id}
                    className={`role-option ${isSelected ? "selected" : ""}`}
                    aria-pressed={isSelected}
                    onClick={() => handleSelectRole(role)}
                  >
                    <span className="role-option-top">
                      <span className="role-name">{role.name}</span>
                      {isSelected && (
                        <span className="role-check">
                          <CheckIcon size={14} />
                        </span>
                      )}
                    </span>
                    <span className="role-desc">{role.description}</span>
                  </button>
                );
              })}
            </div>
          )}

          <div className="hairline-top">
            <div className="section-head">
              <span className="meta-label">02</span>
              <h2 className="subsection-title">Interview Track</h2>
            </div>
            <div className="segmented" role="group" aria-label="Interview Track">
              <button
                type="button"
                className={category === "technical" ? "active" : ""}
                aria-pressed={category === "technical"}
                onClick={() => handleCategoryChange("technical")}
              >
                Technical
              </button>
              <button
                type="button"
                className={category === "behavioral" ? "active" : ""}
                aria-pressed={category === "behavioral"}
                onClick={() => handleCategoryChange("behavioral")}
              >
                Behavioral (STAR)
              </button>
            </div>
          </div>

          <div className="hairline-top">
            <div className="section-head">
              <span className="meta-label">03</span>
              <h2 className="subsection-title">
                {category === "technical" ? "Focus Topic" : "Behavioral Theme"}
              </h2>
            </div>
            <div className="field">
              <label htmlFor="topic-input">
                {category === "technical"
                  ? "Custom or suggested technical topic"
                  : "Behavioral competency or situation theme"}
              </label>
              <input
                id="topic-input"
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder={
                  category === "technical"
                    ? "e.g., Python, SQL, System Design"
                    : "e.g., Leadership, Conflict, Ownership"
                }
              />
            </div>

            {category === "technical" && suggestedTopics.length > 0 && (
              <div className="chip-row" role="group" aria-label="Suggested Topics">
                {suggestedTopics.map((t) => (
                  <button
                    type="button"
                    key={t}
                    className={`topic-chip ${topic === t ? "active" : ""}`}
                    onClick={() => setTopic(t)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="hairline-top">
            <div className="section-head">
              <span className="meta-label">04</span>
              <h2 className="subsection-title">Pacing &amp; Difficulty</h2>
            </div>

            <div className="field-pair">
              <div className="field">
                <label htmlFor="num-questions">Session Length</label>
                <select
                  id="num-questions"
                  value={numQuestions}
                  onChange={(e) => setNumQuestions(Number(e.target.value))}
                >
                  <option value={3}>3 questions (Quick drill)</option>
                  <option value={5}>5 questions (Standard session)</option>
                  <option value={7}>7 questions (Extended practice)</option>
                  <option value={10}>10 questions (Full loop)</option>
                </select>
              </div>

              <div className="field">
                <label htmlFor="difficulty-select">Starting Difficulty</label>
                <select
                  id="difficulty-select"
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                >
                  <option value="easy">Easy (steps up on strong answers)</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
            </div>
          </div>
        </section>

        <aside
          className="pane-surface brief-sticky"
          aria-label="Practice Session Summary"
        >
          <span className="meta-label">Session Brief</span>
          <h2 className="section-title" style={{ marginTop: 4 }}>
            Practice Summary
          </h2>

          <dl className="brief-ledger">
            <div className="brief-row">
              <dt>Role</dt>
              <dd>{selectedRole || "Select a role"}</dd>
            </div>
            <div className="brief-row">
              <dt>Track</dt>
              <dd>
                {category === "technical" ? "Technical" : "Behavioral (STAR)"}
              </dd>
            </div>
            <div className="brief-row">
              <dt>Focus Topic</dt>
              <dd>{resolvedTopic}</dd>
            </div>
            <div className="brief-row">
              <dt>Length</dt>
              <dd className="num">{numQuestions} questions</dd>
            </div>
            <div className="brief-row">
              <dt>Start Level</dt>
              <dd>
                <span
                  className={`badge-tonal ${
                    difficulty === "easy"
                      ? "badge-tonal--pass"
                      : difficulty === "medium"
                      ? "badge-tonal--warn"
                      : "badge-tonal--gap"
                  }`}
                >
                  {DIFFICULTY_LABELS[difficulty] || difficulty}
                </span>
              </dd>
            </div>
          </dl>

          <div className="hairline-top">
            <h3 className="subsection-title">Grading Rubric</h3>
            <ul className="rubric-summary-list">
              {category === "technical" && <li>Technical Accuracy</li>}
              <li>Clarity &amp; Conciseness</li>
              <li>Completeness</li>
              <li>Structure / STAR</li>
            </ul>
            <p className="brief-note">
              Scores below <span className="num">3.0</span> prompt a targeted
              follow-up; scores of <span className="num">4.0</span> or higher
              advance difficulty.
            </p>

            <button
              className="btn btn-primary btn-block"
              type="submit"
              disabled={loading || !selectedRole}
            >
              {loading ? (
                "Starting Session..."
              ) : (
                <>
                  Start Interview <ArrowRightIcon size={15} />
                </>
              )}
            </button>
          </div>
        </aside>
      </form>
    </div>
  );
}
