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
    <div className="workspace-shell">
      <Header config={config} tab={tab} setTab={setTab} tabs={TABS} />
      <div className="workspace-main">
       <div className="workspace-topbar">
         <span>Workspace <span aria-hidden="true">/</span> <strong>{tab}</strong></span>
         <span className="workspace-status" role="status">{config ? 'Sample workspace' : error ? 'Backend offline' : 'Connecting'}</span>
       </div>
       <main className="workspace-content" id="main-content">
        {error && (
          <div className="workspace-error" role="alert">
            The backend is unavailable. Refresh in a moment to reconnect.
          </div>
        )}
        <div hidden={tab !== 'New quote'}><NewQuote config={config} /></div>
        {tab === 'Catalogue' && <h1 className="workspace-title workspace-subpage">Product catalogue</h1>}
        {tab === 'Dealers' && <h1 className="workspace-title workspace-subpage">Dealers</h1>}
        {tab === 'Catalogue' && <Catalogue />}
        {tab === 'Dealers' && <Dealers companyState={config?.company_state_code || '27'} />}
        {tab === 'Approvals' && <Approvals />}
       </main>
       <footer className="workspace-footer">Quotes use fictional dealer, product and tax records.</footer>
      </div>
    </div>
  )
}
