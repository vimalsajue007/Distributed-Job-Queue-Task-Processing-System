export default function StatsGrid({ stats }) {
  if (!stats) return null;

  const cards = [
    { label: "Total Jobs", value: stats.total_jobs, accent: "rgba(212,175,55,0.35)" },
    { label: "Pending", value: stats.pending_jobs, accent: "rgba(219,164,63,0.35)" },
    { label: "Running", value: stats.running_jobs, accent: "rgba(74,127,196,0.35)" },
    { label: "Completed", value: stats.completed_jobs, accent: "rgba(63,150,112,0.35)" },
    { label: "Failed", value: stats.failed_jobs, accent: "rgba(224,84,108,0.35)" },
    { label: "Dead-Lettered", value: stats.dead_lettered_jobs, accent: "rgba(224,84,108,0.2)" },
    { label: "Queue Depth", value: stats.queue_depth, accent: "rgba(140,25,48,0.4)" },
    { label: "In Flight", value: stats.processing_in_flight, accent: "rgba(74,127,196,0.25)" },
    {
      label: "Avg Processing Time",
      value: stats.avg_processing_time_seconds != null ? `${stats.avg_processing_time_seconds}s` : "—",
      accent: "rgba(212,175,55,0.2)",
    },
  ];

  return (
    <div className="stats-grid">
      {cards.map((c) => (
        <div className="stat-card" key={c.label} style={{ "--stat-accent": c.accent }}>
          <div className="stat-label">{c.label}</div>
          <div className="stat-value">{c.value ?? 0}</div>
        </div>
      ))}
    </div>
  );
}
