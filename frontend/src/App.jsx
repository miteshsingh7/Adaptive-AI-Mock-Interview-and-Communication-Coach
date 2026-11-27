import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import HistoryView from "./components/HistoryView";
import HomeSetup from "./components/HomeSetup";
import { AlertIcon, StudioMark } from "./components/Icons";
import InterviewSession from "./components/InterviewSession";
import SessionReport from "./components/SessionReport";

export default function App() {
  const [view, setView] = useState("home"); // home | interview | report | history
  const [userId, setUserId] = useState("demo-user");
  const [health, setHealth] = useState(null);
  const [roles, setRoles] = useState([]);
  const [session, setSession] = useState(null);
  const [question, setQuestion] = useState(null);
  const [evaluationData, setEvaluationData] = useState(null);
  const [submittedAnswer, setSubmittedAnswer] = useState("");
  const [draftAnswer, setDraftAnswer] = useState("");
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState(null);
  const [startLoading, setStartLoading] = useState(false);
  const [sessionActionLoading, setSessionActionLoading] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [resumeLoading, setResumeLoading] = useState(false);
  const [error, setError] = useState("");
  const lastHistoryUidRef = useRef(null);
  const historyReqIdRef = useRef(0);
  const sessionReqIdRef = useRef(0);
  const reportReqIdRef = useRef(0);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "auto" });
  }, [view, question?.question_id]);

  useEffect(() => {
    api
      .health()
      .then((h) => setHealth(h))
      .catch(() => setHealth({ status: "offline" }));

    api
      .getRoles()
      .then((res) => setRoles(res.roles || []))
      .catch((err) => setError(err.message));
  }, []);

  const loadHistory = useCallback(async (uid) => {
    const normalizedUid = (uid || "").trim() || "demo-user";
    lastHistoryUidRef.current = normalizedUid;
    const reqId = ++historyReqIdRef.current;
    setHistoryLoading(true);
    setError("");
    try {
      const data = await api.getHistory(normalizedUid);
      if (reqId === historyReqIdRef.current) {
        setHistory(data);
      }
    } catch (err) {
      if (reqId === historyReqIdRef.current) {
        lastHistoryUidRef.current = null;
        setError(err.message);
      }
    } finally {
      if (reqId === historyReqIdRef.current) {
        setHistoryLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    if (view !== "history") return;
    const normalizedUid = userId.trim() || "demo-user";
    if (normalizedUid === lastHistoryUidRef.current) return;
    const timer = setTimeout(() => {
      loadHistory(normalizedUid);
    }, 250);
    return () => clearTimeout(timer);
  }, [view, userId, loadHistory]);

  const handleStartSession = async (payload) => {
    const reqId = ++sessionReqIdRef.current;
    setStartLoading(true);
    setError("");
    try {
      const res = await api.startSession({
        ...payload,
        user_id: userId.trim() || "demo-user",
      });
      if (reqId !== sessionReqIdRef.current) return;
      setSession(res.session);
      setQuestion(res.question);
      setEvaluationData(null);
      setSubmittedAnswer("");
      setDraftAnswer("");
      setReport(null);
      setSessionActionLoading(false);
      setView("interview");
    } catch (err) {
      if (reqId === sessionReqIdRef.current) {
        setError(err.message);
      }
    } finally {
      setStartLoading(false);
    }
  };

  const handleSubmitAnswer = async (answerText) => {
    if (!session) return;
    const reqId = ++sessionReqIdRef.current;
    setSessionActionLoading(true);
    setError("");
    try {
      const res = await api.submitAnswer(
        session.session_id,
        answerText,
        userId.trim() || "demo-user"
      );
      if (reqId !== sessionReqIdRef.current) return;
      setSession(res.session);
      setEvaluationData(res);
      setSubmittedAnswer(res.answer_record?.answer_text ?? answerText);
      setDraftAnswer("");
    } catch (err) {
      if (reqId === sessionReqIdRef.current) {
        setError(err.message);
      }
    } finally {
      if (reqId === sessionReqIdRef.current) {
        setSessionActionLoading(false);
      }
    }
  };

  const handleNextQuestion = async (options = {}) => {
    if (!session) return;
    const reqId = ++sessionReqIdRef.current;
    const targetSessionId = session.session_id;
    const uid = userId.trim() || "demo-user";
    setSessionActionLoading(true);
    setError("");
    try {
      const res = await api.getNextQuestion(targetSessionId, uid, options);
      if (reqId !== sessionReqIdRef.current) return;
      setSession(res.session);
      if (res.completed) {
        const rep = await api.getReport(targetSessionId, uid);
        if (reqId !== sessionReqIdRef.current) return;
        setReport(rep);
        setView("report");
      } else {
        setQuestion(res.question);
        setEvaluationData(null);
        setSubmittedAnswer("");
        setDraftAnswer("");
        setView("interview");
      }
    } catch (err) {
      if (reqId === sessionReqIdRef.current) {
        setError(err.message);
      }
    } finally {
      if (reqId === sessionReqIdRef.current) {
        setSessionActionLoading(false);
      }
    }
  };

  const handleViewReport = async (targetSessionId) => {
    const sid = targetSessionId || session?.session_id;
    if (!sid) return;
    const reqId = ++reportReqIdRef.current;
    setReportLoading(true);
    setError("");
    try {
      const rep = await api.getReport(sid, userId.trim() || "demo-user");
      if (reqId !== reportReqIdRef.current) return;
      setReport(rep);
      setView("report");
    } catch (err) {
      if (reqId === reportReqIdRef.current) {
        setError(err.message);
      }
    } finally {
      if (reqId === reportReqIdRef.current) {
        setReportLoading(false);
      }
    }
  };

  const handleResumeSession = async (targetSessionId) => {
    const reqId = ++sessionReqIdRef.current;
    const uid = userId.trim() || "demo-user";
    setResumeLoading(true);
    setError("");
    try {
      const res = await api.getNextQuestion(targetSessionId, uid);
      if (reqId !== sessionReqIdRef.current) return;
      setSession(res.session);
      if (res.completed) {
        const rep = await api.getReport(targetSessionId, uid);
        if (reqId !== sessionReqIdRef.current) return;
        setReport(rep);
        setView("report");
      } else {
        setQuestion(res.question);
        setEvaluationData(null);
        setSubmittedAnswer("");
        setDraftAnswer("");
        setSessionActionLoading(false);
        setView("interview");
      }
    } catch (err) {
      if (reqId === sessionReqIdRef.current) {
        setError(err.message);
      }
    } finally {
      setResumeLoading(false);
    }
  };

  const openHistory = () => {
    setView("history");
    loadHistory(userId.trim() || "demo-user");
  };

  const hasActiveSession = Boolean(session && session.status !== "completed");

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <button
            type="button"
            className="brand-btn"
            onClick={() => setView("home")}
          >
            <StudioMark size={22} />
            <span className="brand-text">
              <span className="brand-title">Interview Studio</span>
              <span className="brand-subtitle">
                Technical &amp; Behavioral Coaching
              </span>
            </span>
          </button>

          <div className="nav-controls">
            <nav aria-label="Primary" className="nav-links">
              <button
                type="button"
                className={`nav-btn ${view === "home" ? "active" : ""}`}
                aria-current={view === "home" ? "page" : undefined}
                onClick={() => setView("home")}
              >
                New Practice
              </button>
              {hasActiveSession && (
                <button
                  type="button"
                  className={`nav-btn ${view === "interview" ? "active" : ""}`}
                  aria-current={view === "interview" ? "page" : undefined}
                  onClick={() => setView("interview")}
                >
                  Active Session
                </button>
              )}
              <button
                type="button"
                className={`nav-btn ${view === "history" ? "active" : ""}`}
                aria-current={view === "history" ? "page" : undefined}
                onClick={openHistory}
              >
                History
              </button>
            </nav>

            <label
              className="user-field"
              title="Candidate identifier for saved history"
            >
              <span className="user-field-label">User</span>
              <input
                aria-label="User ID"
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
              />
            </label>
          </div>
        </div>
      </header>

      <main className="main-container">
        {error && (
          <div className="error-banner" role="alert">
            <AlertIcon size={16} />
            <span className="error-text">{error}</span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => setError("")}
              aria-label="Dismiss error"
            >
              Dismiss
            </button>
          </div>
        )}

        {view === "home" && (
          <HomeSetup
            roles={roles}
            onStart={handleStartSession}
            loading={startLoading}
          />
        )}

        {view === "interview" && session && (
          <InterviewSession
            session={session}
            question={question}
            evaluationData={evaluationData}
            submittedAnswer={submittedAnswer}
            draftAnswer={draftAnswer}
            onDraftChange={setDraftAnswer}
            loading={sessionActionLoading}
            reportLoading={reportLoading}
            onSubmitAnswer={handleSubmitAnswer}
            onNextQuestion={handleNextQuestion}
            onViewReport={() => handleViewReport(session.session_id)}
          />
        )}

        {view === "report" && (
          <SessionReport
            report={report}
            onPracticeAgain={() => setView("home")}
            onOpenHistory={openHistory}
          />
        )}

        {view === "history" && (
          <HistoryView
            history={history}
            loading={historyLoading}
            actionLoading={reportLoading || resumeLoading}
            onViewReport={handleViewReport}
            onResumeSession={handleResumeSession}
            onStartNew={() => setView("home")}
          />
        )}
      </main>

      <footer className="app-footer">
        <span>Interview Studio · Rubric-based technical and STAR coaching</span>
        <span className="footer-status" title={`API endpoint: ${api.baseUrl}`}>
          <span
            className={`status-dot ${
              health === null
                ? ""
                : health?.status === "ok"
                ? "status-dot--ok"
                : "status-dot--offline"
            }`}
            aria-hidden="true"
          />
          <span>
            {health === null
              ? "API: Connecting..."
              : health?.status === "ok"
              ? `API: Connected (${health.llm_provider})`
              : "API: Offline"}
          </span>
        </span>
      </footer>
    </div>
  );
}
