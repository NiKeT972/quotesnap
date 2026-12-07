import { useState } from 'react'
import Header from './components/Header'
import Catalogue from './components/Catalogue'
import Dealers from './components/Dealers'
import NewQuote from './components/NewQuote'
import Approvals from './components/Approvals'
import { useApi } from './lib/useApi'

const TABS = ['New quote', 'Catalogue', 'Dealers', 'Approvals']

export default function App() {
  const [tab, setTab] = useState('New quote')
  const { data: config, error } = useApi('/api/config')

  return (
    <div className="min-h-screen text-slate-800">
      <Header config={config} tab={tab} setTab={setTab} tabs={TABS} />
      <main className="mx-auto max-w-7xl px-6 py-6">
        {error && (
          <div className="mb-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            Backend not reachable ({error.message}). If the live demo was asleep, wait 30–60 seconds and refresh.
          </div>
        )}
        <div hidden={tab !== 'New quote'}><NewQuote config={config} /></div>
        {tab === 'Catalogue' && <Catalogue />}
        {tab === 'Dealers' && <Dealers companyState={config?.company_state_code || '27'} />}
        {tab === 'Approvals' && <Approvals />}
      </main>
      <footer className="py-6 text-center text-xs text-slate-400">
        Aqualine Industries is a fictional company. All products, prices, dealers and GSTINs are sample data.
      </footer>
    </div>
  )
}
