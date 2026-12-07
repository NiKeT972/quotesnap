import { useState } from 'react'
import { api } from '../lib/api'
import Quotation, { button, input, panel } from './Quotation'

export default function Approvals() {
  const [code, setCode] = useState('')
  const [queue, setQueue] = useState(null)
  const [selected, setSelected] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const headers = { 'X-Manager-Code': code }

  async function perform(action) {
    setError('')
    setBusy(true)
    try {
      await action()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5">
      <section className={panel}>
        <h1 className="mb-3 text-xl font-semibold">Manager approvals</h1>
        <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
          event.preventDefault()
          void perform(async () => {
            setQueue(await api('/api/quotes/pending', null, { headers }))
            setSelected(null)
          })
        }}>
          <label className="text-sm">Manager code
            <input className={input} type="password" autoComplete="off" value={code} required disabled={busy}
              onChange={event => { setCode(event.target.value); setQueue(null); setSelected(null) }} />
          </label>
          <button className={button} disabled={busy}>Load pending quotes</button>
        </form>
        {error && <p className="mt-3 text-sm text-red-800" role="alert">{error}</p>}
        {queue?.length === 0 && <p className="mt-4 text-sm text-slate-600">No quotations are awaiting approval.</p>}
        {queue?.length > 0 && <ul className="mt-4 divide-y divide-slate-200">
          {queue.map(quote => <li key={quote.id} className="py-2">
            <button className="text-sm text-brand-700 underline" type="button" disabled={busy}
              onClick={() => setSelected(quote)}>{quote.number} · {quote.dealer.name}</button>
          </li>)}
        </ul>}
      </section>
      {selected && <>
        <Quotation quote={selected} />
        {selected.status === 'pending_approval' &&
          <button type="button" className={button} disabled={busy}
            onClick={() => perform(async () => {
              const updated = await api('/api/quotes/' + selected.id + '/approve', null, { method: 'POST', headers })
              setSelected(updated)
              setQueue(current => current.filter(quote => quote.id !== updated.id))
            })}>Approve quotation</button>}
      </>}
    </div>
  )
}
