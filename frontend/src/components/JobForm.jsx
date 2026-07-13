import { useState } from "react";
import { api } from "../api";

const JOB_TYPE_TEMPLATES = {
  file_processing: { filename: "quarterly_report.csv", lines: 2000 },
  data_transformation: { records: 1500, transformation: "normalize" },
  email_sending: { recipient: "student@example.com", failure_rate: 0.1 },
  report_generation: { report_name: "monthly_summary", pages: 8 },
};

export default function JobForm({ onClose, onCreated }) {
  const [jobType, setJobType] = useState("file_processing");
  const [priority, setPriority] = useState("medium");
  const [maxRetries, setMaxRetries] = useState(3);
  const [payloadText, setPayloadText] = useState(JSON.stringify(JOB_TYPE_TEMPLATES.file_processing, null, 2));
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  function handleTypeChange(type) {
    setJobType(type);
    setPayloadText(JSON.stringify(JOB_TYPE_TEMPLATES[type], null, 2));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    let payload;
    try {
      payload = JSON.parse(payloadText);
    } catch {
      setError("Payload must be valid JSON.");
      return;
    }
    setSubmitting(true);
    try {
      await api.createJob({
        job_type: jobType,
        priority,
        payload,
        max_retries: Number(maxRetries),
      });
      onCreated();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="overlay" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <h3>Submit a Petition</h3>
        {error && <div className="error-banner">{error}</div>}
        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Job type</label>
            <select value={jobType} onChange={(e) => handleTypeChange(e.target.value)}>
              <option value="file_processing">File processing</option>
              <option value="data_transformation">Data transformation</option>
              <option value="email_sending">Email sending (simulated)</option>
              <option value="report_generation">Report generation</option>
            </select>
          </div>

          <div className="field">
            <label>Priority</label>
            <select value={priority} onChange={(e) => setPriority(e.target.value)}>
              <option value="high">High — heard first</option>
              <option value="medium">Medium</option>
              <option value="low">Low — heard last</option>
            </select>
          </div>

          <div className="field">
            <label>Max retries on failure</label>
            <input
              type="number"
              min="0"
              max="10"
              value={maxRetries}
              onChange={(e) => setMaxRetries(e.target.value)}
            />
          </div>

          <div className="field">
            <label>Payload (JSON)</label>
            <textarea value={payloadText} onChange={(e) => setPayloadText(e.target.value)} spellCheck={false} />
            <div className="hint">
              Tip: add <code>"simulate_failure": true</code> to test the retry &amp; dead-letter flow.
            </div>
          </div>

          <div className="drawer-actions">
            <button type="button" className="btn btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Submitting…" : "Submit job"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
