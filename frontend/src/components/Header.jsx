const marks = { 'New quote': '+', Catalogue: '▤', Dealers: '◎', Approvals: '✓' }

export default function Header({ config, tab, setTab, tabs }) {
  return (
    <header className="workspace-rail">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <div className="workspace-brand">
        <span className="workspace-logo" aria-hidden="true">Q</span>
        <span>QuoteSnap</span>
      </div>
      <nav aria-label="Main navigation" className="workspace-nav">
        {tabs.map(name => (
          <button key={name} type="button" onClick={() => setTab(name)}
            aria-current={tab === name ? 'page' : undefined}>
            <span aria-hidden="true">{marks[name]}</span>{name}
          </button>
        ))}
      </nav>
      <div className="workspace-account">
        <span aria-hidden="true">A</span>
        <strong>{config?.company_name || 'Aqualine Industries'}</strong>
      </div>
    </header>
  )
}
