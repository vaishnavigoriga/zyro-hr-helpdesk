export default function Header({ onClear, canClear }) {
  return (
    <header className="header">
      <div className="brand">
        <div className="logo" aria-hidden="true">Z</div>
        <div>
          <div className="brand-name">ZYRO DYNAMICS</div>
          <h1 className="brand-sub">AI HR Help Desk</h1>
        </div>
      </div>
      <button className="btn-secondary" onClick={onClear} disabled={!canClear} aria-label="Clear conversation">
        <span className="label-full">Clear conversation</span>
        <span className="label-short" aria-hidden="true">Clear</span>
      </button>
    </header>
  );
}
