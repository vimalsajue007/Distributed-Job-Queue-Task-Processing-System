const EVENT_TEXT = {
  job_created: "was announced to the court",
  job_started: "is being heard by a worker",
  job_completed: "was resolved successfully",
  job_retry: "failed and was returned to the queue for retry",
  job_dead_lettered: "exhausted its retries and was banished to the dead-letter queue",
  job_cancelled: "was withdrawn from consideration",
};

export default function ActivityFeed({ events }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Live Proceedings</h3>
      </div>
      <div className="feed">
        {events.length === 0 && <div className="feed-empty">Awaiting the first petition…</div>}
        {events.map((e, i) => (
          <div className="feed-item" key={i}>
            <span className="feed-time">{e.time}</span>
            <span className="feed-text">
              Job <b>{e.job_id.slice(0, 8)}…</b> {EVENT_TEXT[e.type] || e.type}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
