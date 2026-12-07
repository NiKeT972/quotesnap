import { useEffect, useState } from 'react'
import { api, apiUrl } from '../lib/api'
import { useApi } from '../lib/useApi'
import Quotation, { button, input, panel } from './Quotation'

const json = (body) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const emptyRow = () => ({ id: crypto.randomUUID(), raw: '', sku: '', quantity: '', extra: '',
  candidates: [], reasons: ['Confirm the manually added item'], confirmed: false })

export default function NewQuote({ config }) {
  const { data: dealers, error: dealerError } = useApi('/api/dealers')
  const { data: catalogue, error: catalogueError } = useApi('/api/products?limit=500')
  const [text, setText] = useState('')
  const [file, setFile] = useState(null)
  const [useVision, setUseVision] = useState(false)
  const [preview, setPreview] = useState(null)
  const [source, setSource] = useState(null)
  const [rows, setRows] = useState([])
  const [dealer, setDealer] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [quote, setQuote] = useState(null)
  const products = new Map((catalogue?.items || []).map(item => [item.sku, item]))
  const providerLabels = { groq: 'Groq', gemini: 'Gemini' }
  const providerNames = (config?.vision_providers || []).map(provider => providerLabels[provider])
  const photoSelected = file && file.type !== 'application/pdf' && !/\.pdf$/i.test(file.name)

  useEffect(() => {
    if (!source?.file) return
    const url = URL.createObjectURL(source.file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [source])

  async function run(action) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  function extract(mode) {
    void run(async () => {
      const result = mode === 'sample' ? await api('/api/orders/sample') :
        mode === 'text' ? await api('/api/orders/text', null, json({ text })) :
          await api('/api/orders/document', { vision: photoSelected && useVision }, { method: 'POST', body: file })
      setRows(result.lines.map(line => ({
        id: crypto.randomUUID(), raw: line.raw, sku: line.selected_sku || '',
        quantity: line.selected_sku ? line.candidates[0].quantity : '', extra: '',
        candidates: line.candidates, reasons: line.review_reasons, confirmed: !line.review_reasons.length,
      })))
      setDealer(result.dealer_code || '')
      setSource({ ...result, file: mode === 'document' ? file : null, text: mode === 'text' ? text : null })
      setQuote(null)
      setUseVision(false)
    })
  }

  function changeRow(id, patch) {
    setRows(current => current.map(row => row.id === id ? { ...row, ...patch } : row))
  }

  function choose(row, sku) {
    const candidate = row.candidates.find(item => item.sku === sku)
    changeRow(row.id, { sku, quantity: candidate?.quantity ?? '', confirmed: false })
  }

  function submit(event) {
    event.preventDefault()
    void run(async () => {
      const order = { dealer_code: dealer, items: rows.map(row =>
        ({ sku: row.sku, quantity: row.quantity, extra_discount: row.extra || '0' })) }
      setQuote(await api('/api/quotes', null, json(order)))
    })
  }

  const editable = !busy && !quote
  const valid = rows.length > 0 && rows.every(row =>
    products.has(row.sku) && Number(row.quantity) > 0 && row.confirmed)

  return (
    <div className="space-y-5">
      <section className={panel}>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">New quotation</h1>
            <p className="mt-1 text-sm text-slate-600">Upload an order photo or PDF, paste an email, or open a labelled sample.</p>
          </div>
          <button className={button} type="button" disabled={busy} onClick={() => extract('sample')}>Load sample order</button>
        </div>
        <div className="mt-5 grid gap-5 md:grid-cols-2">
          <div className="space-y-2">
            <label htmlFor="order-file" className="block text-sm font-medium">Photo or PDF</label>
            <input id="order-file" className={input} type="file" accept="image/jpeg,image/png,image/webp,application/pdf"
              disabled={busy} onChange={event => {
                setFile(event.target.files[0] || null)
                setUseVision(false)
              }} />
            <p className="text-xs text-slate-600">JPEG, PNG, WebP or PDF · up to {config?.max_upload_mb || 8} MB</p>
            {photoSelected && providerNames.length > 0 &&
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={useVision} disabled={busy}
                  onChange={event => setUseVision(event.target.checked)} />
                Use cloud vision. This sends the photo to {providerNames.join(' or ')}.
              </label>}
            <button className={button} disabled={busy || !file} type="button" onClick={() => extract('document')}>Read document</button>
          </div>
          <div className="space-y-2">
            <label htmlFor="order-text" className="block text-sm font-medium">Pasted email</label>
            <textarea id="order-text" className={input} rows={3} value={text} maxLength={20000} disabled={busy}
              placeholder="Example: 110mm SWR bend = 10 dozen" onChange={event => setText(event.target.value)} />
            <button className={button} type="button" disabled={busy || !text.trim()} onClick={() => extract('text')}>Read email</button>
          </div>
        </div>
      </section>
      {busy && <p role="status" className="text-sm">Processing…</p>}
      {(error || dealerError || catalogueError) &&
        <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error || dealerError?.message || catalogueError?.message}
        </p>}
      {source && !quote && (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
          <section className={panel}>
            <h2 className="mb-3 font-semibold">Source order</h2>
            {source.mode === 'sample transcript' && <p className="mb-3 text-sm text-slate-600">Synthetic photo with a prepared transcript.</p>}
            {source.extractor && <p className="mb-3 text-sm text-slate-600">
              {source.vision_fallback ? 'Cloud vision was unavailable. Read locally.' :
                source.extractor === 'local' ? 'Read locally' : 'Read with ' + providerLabels[source.extractor]}
            </p>}
            {source.source_url && <img className="w-full rounded-md" src={apiUrl(source.source_url)} alt="Synthetic handwritten order" />}
            {source.file && preview && (source.file.type === 'application/pdf' || /\.pdf$/i.test(source.file.name) ?
              <a className="text-brand-700 underline" href={preview} target="_blank" rel="noreferrer">Open original PDF</a> :
              <img className="w-full rounded-md" src={preview} alt="Uploaded order" />)}
            {source.text && <pre className="whitespace-pre-wrap break-words text-sm">{source.text}</pre>}
          </section>
          <form className={panel} onSubmit={submit}>
            <h2 className="font-semibold">Review order</h2>
            <p className="my-2 text-sm text-slate-600">{source.warning}</p>
            <div className="my-4">
              <label htmlFor="quote-dealer" className="block text-sm font-medium">Dealer</label>
              <select id="quote-dealer" className={input} value={dealer} required disabled={!editable}
                onChange={event => setDealer(event.target.value)}>
                <option value="">Choose a dealer</option>
                {(dealers || []).map(item => <option key={item.dealer_code} value={item.dealer_code}>{item.name} · {item.state}</option>)}
              </select>
            </div>
            <datalist id="quote-sku-options">
              {[...products.values()].map(item => <option key={item.sku} value={item.sku}>{item.description}</option>)}
            </datalist>
            {!rows.length && <p className="text-sm text-amber-900">No lines were detected. Add items from the original order.</p>}
            <div className="space-y-3">
              {rows.map((row, index) => (
                <fieldset key={row.id} disabled={!editable} className={'rounded-md border p-3 ' +
                  (row.confirmed ? 'border-slate-200' : 'border-amber-300 bg-amber-50')}>
                  <legend className="px-1 text-sm font-medium">Line {index + 1}</legend>
                  {row.raw && <p className="mb-2 break-words text-sm">{row.raw}</p>}
                  {!row.confirmed && row.reasons.length > 0 &&
                    <p className="mb-2 text-sm text-amber-900">{row.reasons.join(' · ')}</p>}
                  {row.candidates.length > 0 && <div className="mb-3 flex flex-wrap gap-2">
                    {row.candidates.map(candidate => (
                      <button key={candidate.sku} title={candidate.description} type="button"
                        aria-pressed={row.sku === candidate.sku} onClick={() => choose(row, candidate.sku)}
                        className="rounded border border-slate-300 bg-white px-2 py-1 text-xs aria-pressed:border-brand-700">
                        {candidate.sku} · {candidate.score}%
                      </button>
                    ))}
                  </div>}
                  <div className="grid gap-2 sm:grid-cols-[2fr_1fr_1fr]">
                    <label className="text-sm">Search catalogue SKU
                      <input className={input} list="quote-sku-options" value={row.sku} required
                        onChange={event => choose(row, event.target.value.toUpperCase())} />
                    </label>
                    <label className="text-sm">Qty {products.has(row.sku) && '(' + products.get(row.sku).unit + ')'}
                      <input className={input} type="number" min="0.0001" max="100000" step="0.0001" required
                        value={row.quantity} onChange={event => changeRow(row.id, { quantity: event.target.value, confirmed: false })} />
                    </label>
                    <label className="text-sm">Extra discount %
                      <input className={input} type="number" min="0" max="99.99" step="0.01" value={row.extra}
                        onChange={event => changeRow(row.id, { extra: event.target.value, confirmed: false })} />
                    </label>
                  </div>
                  {products.has(row.sku) && <p className="mt-2 text-xs text-slate-600">{products.get(row.sku).description}</p>}
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <label className="flex items-center gap-2">
                      <input type="checkbox" checked={row.confirmed} disabled={!products.has(row.sku) || !Number(row.quantity)}
                        onChange={event => changeRow(row.id, { confirmed: event.target.checked })} /> Confirm line
                    </label>
                    <button type="button" className="text-red-700 underline"
                      onClick={() => setRows(current => current.filter(item => item.id !== row.id))}>Remove line</button>
                  </div>
                </fieldset>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap justify-between gap-3">
              <button type="button" className="rounded-md border border-slate-300 px-3 py-2 text-sm"
                disabled={!editable || rows.length >= 100} onClick={() => setRows(current => [...current, emptyRow()])}>Add item</button>
              <button type="submit" className={button} disabled={!editable || !dealer || !valid}>Price reviewed order</button>
            </div>
          </form>
        </div>
      )}
      {quote && <>
        <Quotation quote={quote} />
        <div className="flex gap-4 text-sm">
          <button type="button" className="text-brand-700 underline" onClick={() => setQuote(null)}>Return to review</button>
          {quote.status === 'pending_approval' && <button type="button" className="text-brand-700 underline"
            disabled={busy} onClick={() => run(async () => setQuote(await api('/api/quotes/' + quote.id)))}>Refresh approval status</button>}
        </div>
      </>}
    </div>
  )
}
