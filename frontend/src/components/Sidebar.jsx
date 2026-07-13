export default function Sidebar({ view, setView, connected }) {
  const items = [
    { id: "dashboard", label: "Throne Room", icon: "◆" },
    { id: "jobs", label: "Job Ledger", icon: "☰" },
    { id: "submit", label: "New Petition", icon: "✦" },
  ];

  return (
    <aside className="sidebar">
      <div className="crest">
        <svg className="crest-mark" viewBox="0 0 48 48" fill="none">
          <circle cx="24" cy="24" r="22" stroke="#d4af37" strokeWidth="1.5" />
          <circle cx="24" cy="24" r="17" stroke="#d4af37" strokeWidth="0.75" opacity="0.5" />
          <path
            d="M24 10 L28 20 L38 20 L30 27 L33 37 L24 31 L15 37 L18 27 L10 20 L20 20 Z"
            fill="#8c1930"
            stroke="#d4af37"
            strokeWidth="1"
          />
        </svg>
        <div className="crest-text">
          <div className="eyebrow">Regia</div>
          <h1>Job Queue</h1>
        </div>
      </div>

      <nav className="nav">
        {items.map((item) => (
          <button
            key={item.id}
            className={`nav-item ${view === item.id ? "active" : ""}`}
            onClick={() => setView(item.id)}
          >
            <span aria-hidden="true">{item.icon}</span>
            {item.label}
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div>
          <span className={`conn-dot ${connected ? "live" : "down"}`} />
          {connected ? "Live updates connected" : "Reconnecting…"}
        </div>
        <div style={{ marginTop: 6 }}>FastAPI · Redis · SQL</div>
      </div>
    </aside>
  );
}
