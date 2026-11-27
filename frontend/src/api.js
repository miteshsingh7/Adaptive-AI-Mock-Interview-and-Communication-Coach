const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

async function request(path, options = {}) {
  const { headers: customHeaders, ...restOptions } = options;
  const res = await fetch(`${API_BASE}${path}`, {
    ...restOptions,
    headers: {
      "Content-Type": "application/json",
      ...(customHeaders || {}),
    },
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  baseUrl: API_BASE,
  health: () => request("/health"),
  getRoles: () => request("/roles"),
  startSession: (payload) =>
    request("/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getNextQuestion: (sessionId, userId, options = {}) => {
    const params = new URLSearchParams();
    if (options.skipFollowup) params.set("skip_followup", "true");
    if (options.useStretchFollowup) params.set("use_stretch_followup", "true");
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request(`/sessions/${encodeURIComponent(sessionId)}/next${qs}`, {
      headers: { "X-User-Id": userId },
    });
  },
  submitAnswer: (sessionId, answer, userId) =>
    request(`/sessions/${encodeURIComponent(sessionId)}/answer`, {
      method: "POST",
      headers: { "X-User-Id": userId },
      body: JSON.stringify({ answer, user_id: userId }),
    }),
  getReport: (sessionId, userId) =>
    request(`/sessions/${encodeURIComponent(sessionId)}/report`, {
      headers: { "X-User-Id": userId },
    }),
  getHistory: (userId) =>
    request(`/history?user_id=${encodeURIComponent(userId)}`),
};
