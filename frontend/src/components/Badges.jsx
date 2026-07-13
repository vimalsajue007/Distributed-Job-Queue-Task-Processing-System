const PRIORITY_LETTER = { high: "H", medium: "M", low: "L" };

export function PrioritySeal({ priority }) {
  return (
    <span className={`seal seal-${priority}`}>
      <span className="seal-emblem">{PRIORITY_LETTER[priority] || "?"}</span>
      <span className="seal-label">{priority}</span>
    </span>
  );
}

export function StatusPill({ status }) {
  const label = status.replace("_", " ");
  return <span className={`pill pill-${status}`}>{label}</span>;
}
