import { useEffect, useRef, useState } from "react";
import Sidebar from "./components/Sidebar";
import StatsGrid from "./components/StatsGrid";
import JobsTable from "./components/JobsTable";
import JobForm from "./components/JobForm";
import JobDetail from "./components/JobDetail";
import ActivityFeed from "./components/ActivityFeed";
import { api, connectSocket } from "./api";

export default function App() {
  const [view, setView] = useState("dashboard");
  const [stats, setStats] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [filters, setFilters] = useState({ status: "", priority: "", job_type: "" });
  const [showForm, setShowForm] = useState(false);
  const [selectedJob, setSelectedJob] = useState(null);
  const [events, setEvents] = useState([]);
  const [connected, setConnected] = useState(false);
  const socketRef = useRef(null);

  async function refreshStats() {
    try {
      setStats(await api.getStats());
    } catch {
      /* backend may be warming up */
    }
  }

  async function refreshJobs() {
    try {
      const data = await api.listJobs(filters);
      setJobs(data.items);
    } catch {
      /* ignore transient errors */
    }
  }

  useEffect(() => {
    refreshStats();
    refreshJobs();
    const statsInterval = setInterval(refreshStats, 4000);
    const jobsInterval = setInterval(refreshJobs, 4000);
    return () => {
      clearInterval(statsInterval);
      clearInterval(jobsInterval);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters]);

  useEffect(() => {
    const conn = connectSocket((msg) => {
      setConnected(true);
      setEvents((prev) => [{ ...msg, time: new Date().toLocaleTimeString() }, ...prev].slice(0, 50));
      refreshJobs();
      refreshStats();
    });
    socketRef.current = conn;

    const check = setInterval(() => {
      const sock = conn.getSocket();
      setConnected(sock && sock.readyState === WebSocket.OPEN);
    }, 2000);

    return () => {
      clearInterval(check);
      conn.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleCancel(jobId) {
    await api.cancelJob(jobId);
    refreshJobs();
    refreshStats();
  }

  useEffect(() => {
  if (view === "submit") {
    setShowForm(true);
    setView("dashboard"); 
  }
}, [view]);

  return (
    <div className="shell">
      <Sidebar view={view} setView={setView} connected={connected} />

      <main className="main">
        <div className="page-header">
          <div>
            <h2>{view === "dashboard" ? "Throne Room Overview" : "Job Ledger"}</h2>
            <p>
              {view === "dashboard"
                ? "A survey of every petition brought before the queue."
                : "Every job ever submitted, sealed by priority and status."}
            </p>
          </div>
          <button className="btn btn-primary" onClick={() => setShowForm(true)}>
            + Submit a job
          </button>
        </div>

        <StatsGrid stats={stats} />

        {view === "dashboard" && <ActivityFeed events={events} />}

        <JobsTable
          jobs={jobs}
          filters={filters}
          setFilters={setFilters}
          onSelect={setSelectedJob}
          onCancel={handleCancel}
        />
      </main>

      {showForm && (
        <JobForm
          onClose={() => setShowForm(false)}
          onCreated={() => {
            refreshJobs();
            refreshStats();
          }}
        />
      )}

      {selectedJob && (
        <JobDetail
          jobId={selectedJob}
          onClose={() => setSelectedJob(null)}
          onCancelled={() => {
            refreshJobs();
            refreshStats();
          }}
        />
      )}
    </div>
  );
}
