import { useEffect, useState } from "react";
import { api } from "../api";
import { PrioritySeal, StatusPill } from "./Badges";

export default function JobDetail({ jobId, onClose, onCancelled }) {
  const [job, setJob] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    const [j, l] = await Promise.all([api.getJob(jobId), api.getJobLogs(jobId)]);
    setJob(j);
    setLogs(l);
    setLoading(false);
  }

  useEffect(() => {
    load();
    const interval = setInterval(load, 3000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [jobId]);

  async function handleCancel() {
    await api.cancelJob(jobId);
    onCancelled();
    load();
  }

  const cancellable = job && ["pending", "running"].includes(job.status);

  return (
    <div className="overlay" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <h3>Job Dossier</h3>
        {loading && !job ? (
          <p className="hint">Loading…</p>
        ) : job ? (
          <>
            <div className="detail-grid">
              <div className="detail-item">
                <div className="k">ID</div>
                <div className="v job-id">{job.id}</div>
              </div>
              <div className="detail-item">
                <div className="k">Status</div>
                <div className="v">
                  <StatusPill status={job.status} />
                </div>
              </div>
              <div className="detail-item">
                <div className="k">Type</div>
                <div className="v">{job.job_type.replace("_", " ")}</div>
              </div>
              <div className="detail-item">
                <div className="k">Priority</div>
                <div className="v">
                  <PrioritySeal priority={job.priority} />
                </div>
              </div>
              <div className="detail-item">
                <div className="k">Attempts</div>
                <div className="v">
                  {job.retries} / {job.max_retries} retries
                </div>
              </div>
              <div className="detail-item">
                <div className="k">Processing time</div>
                <div className="v">
                  {job.processing_time_seconds != null ? `${job.processing_time_seconds}s` : "—"}
                </div>
              </div>
            </div>

            <div className="field">
              <label>Payload</label>
              <pre className="code-block">{formatJson(job.payload)}</pre>
            </div>

            {job.result && (
              <div className="field">
                <label>Result</label>
                <pre className="code-block">{formatJson(job.result)}</pre>
              </div>
            )}

            {job.error && (
              <div className="field">
                <label>Last error</label>
                <pre className="code-block" style={{ color: "var(--rose)" }}>
                  {job.error}
                </pre>
              </div>
            )}

            <div className="field">
              <label>Structured logs</label>
              <div className="code-block" style={{ maxHeight: 260 }}>
                {logs.length === 0 && <div className="hint">No log entries yet.</div>}
                {logs.map((l, i) => (
                  <div className={`log-line log-level-${l.level}`} key={i}>
                    [{new Date(l.timestamp + "Z").toLocaleTimeString()}] {l.level}: {l.message}
                  </div>
                ))}
              </div>
            </div>

            <div className="drawer-actions">
              <button className="btn btn-ghost" onClick={onClose}>
                Close
              </button>
              {cancellable && (
                <button className="btn btn-primary" onClick={handleCancel}>
                  Cancel job
                </button>
              )}
            </div>
          </>
        ) : (
          <p className="hint">Job not found.</p>
        )}
      </div>
    </div>
  );
}

function formatJson(text) {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}
