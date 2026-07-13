const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  createJob: (payload) => request("/jobs", { method: "POST", body: JSON.stringify(payload) }),
  listJobs: (params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v != null))
    ).toString();
    return request(`/jobs${qs ? `?${qs}` : ""}`);
  },
  getJob: (id) => request(`/jobs/${id}`),
  getJobLogs: (id) => request(`/jobs/${id}/logs`),
  cancelJob: (id) => request(`/jobs/${id}/cancel`, { method: "POST" }),
  getStats: () => request("/dashboard/stats"),
};

export function connectSocket(onMessage) {
  const wsUrl = BASE_URL.replace(/^http/, "ws") + "/ws/jobs";
  let socket;
  let closedByUser = false;

  function connect() {
    socket = new WebSocket(wsUrl);
    socket.onmessage = (evt) => {
      try {
        onMessage(JSON.parse(evt.data));
      } catch {
        /* ignore malformed frame */
      }
    };
    socket.onclose = () => {
      if (!closedByUser) setTimeout(connect, 2000); // auto-reconnect
    };
  }
  connect();

  return {
    close: () => {
      closedByUser = true;
      socket && socket.close();
    },
    getSocket: () => socket,
  };
}

export { BASE_URL };
