import { PrioritySeal, StatusPill } from "./Badges";

export default function JobsTable({ jobs, filters, setFilters, onSelect, onCancel }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Job Ledger</h3>
        <div className="filters">
          <select
            value={filters.status}
            onChange={(e) => setFilters((f) => ({ ...f, status: e.target.value }))}
          >
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="running">Running</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="dead_lettered">Dead-lettered</option>
            <option value="cancelled">Cancelled</option>
          </select>
          <select
            value={filters.priority}
            onChange={(e) => setFilters((f) => ({ ...f, priority: e.target.value }))}
          >
            <option value="">All priorities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            value={filters.job_type}
            onChange={(e) => setFilters((f) => ({ ...f, job_type: e.target.value }))}
          >
            <option value="">All types</option>
            <option value="file_processing">File processing</option>
            <option value="data_transformation">Data transformation</option>
            <option value="email_sending">Email sending</option>
            <option value="report_generation">Report generation</option>
          </select>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>Job</th>
            <th>Type</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Attempts</th>
            <th>Submitted</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {jobs.length === 0 && (
            <tr className="empty-row">
              <td colSpan={7}>No jobs match these filters yet. Submit a petition to begin.</td>
            </tr>
          )}
          {jobs.map((job) => (
            <tr key={job.id} style={{ cursor: "pointer" }} onClick={() => onSelect(job.id)}>
              <td className="job-id">{job.id.slice(0, 8)}…</td>
              <td>{job.job_type.replace("_", " ")}</td>
              <td>
                <PrioritySeal priority={job.priority} />
              </td>
              <td>
                <StatusPill status={job.status} />
              </td>
              <td>
                {job.retries}/{job.max_retries}
              </td>
              <td className="job-id">{new Date(job.created_at + "Z").toLocaleTimeString()}</td>
              <td>
                {["pending", "running"].includes(job.status) && (
                  <button
                    className="btn btn-ghost"
                    style={{ padding: "5px 12px", fontSize: 12 }}
                    onClick={(e) => {
                      e.stopPropagation();
                      onCancel(job.id);
                    }}
                  >
                    Cancel
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
