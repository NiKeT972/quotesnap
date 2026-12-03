export default function Header({ config, tab, setTab, tabs }) {
  return (
    <header className="bg-brand-900 text-white shadow">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
        <div>
          <div className="text-xl font-semibold tracking-tight">QuoteSnap</div>
          <div className="text-xs text-brand-100">
            {config?.company_name || 'Aqualine Industries'} · handwritten order → GST quotation
          </div>
        </div>
        <StatusBadge config={config} />
      </div>
      <nav className="mx-auto flex max-w-7xl gap-1 px-6">
        {tabs.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`rounded-t-md px-4 py-2 text-sm font-medium transition ${
              tab === t ? 'bg-slate-50 text-brand-900' : 'text-brand-100 hover:bg-brand-700'
            }`}
          >
            {t}
          </button>
        ))}
      </nav>
    </header>
  )
}

function StatusBadge({ config }) {
  if (!config) return <span className="text-xs text-brand-100">connecting…</span>
  const demo = config.demo_mode
  return (
    <span
      title={demo ? 'No API keys set: running on local OCR only' : `Extractor: ${config.extractor}`}
      className={`rounded-full px-3 py-1 text-xs font-medium ${
        demo ? 'bg-amber-400 text-amber-950' : 'bg-emerald-400 text-emerald-950'
      }`}
    >
      {demo ? 'Demo mode · local OCR' : `Live · ${config.extractor}`}
    </span>
  )
}
