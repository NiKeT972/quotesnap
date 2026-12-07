import { useEffect, useRef, useState } from 'react'
import { api, apiUrl } from '../lib/api'
import { useApi } from '../lib/useApi'
import Quotation, { button, input, panel } from './Quotation'
import OrderIntake from './OrderIntake'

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
  const [editingSource, setEditingSource] = useState(false)
  const [rows, setRows] = useState([])
  const [dealer, setDealer] = useState('')
  const [activity, setActivity] = useState('')
  const [error, setError] = useState('')
  const [quote, setQuote] = useState(null)
  const heading = useRef(null)
  const busy = Boolean(activity)
  const stage = quote ? 2 : source && !editingSource ? 1 : 0
  const products = new Map((catalogue?.items || []).map(item => [item.sku, item]))
  const providerLabels = { groq: 'Groq', gemini: 'Gemini' }
  const providerNames = (config?.vision_providers || []).map(provider => providerLabels[provider])
  const photoSelected = file && file.type !== 'application/pdf' && !/\.pdf$/i.test(file.name)
  const maxUpload = config?.max_upload_mb || 8
  const confirmed = rows.filter(row => row.confirmed).length
  const pdfSource = source?.file && (source.file.type === 'application/pdf' || /\.pdf$/i.test(source.file.name))
  const photoUrl = source?.source_url ? apiUrl(source.source_url) : source?.file && !pdfSource ? preview : null

  useEffect(() => {
    if (stage) {
      heading.current?.focus({ preventScroll: true })
      heading.current?.scrollIntoView({ block: 'nearest' })
    }
  }, [stage])

  useEffect(() => {
    if (!source?.file) return
    const url = URL.createObjectURL(source.file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [source])

  async function run(message, action) {
    setActivity(message)
    setError('')
    try {
      await action()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setActivity('')
    }
  }

  function extract(mode) {
    const message = mode === 'sample' ? 'Loading the sample order…' : 'Reading the order…'
    void run(message, async () => {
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
      setEditingSource(false)
      setQuote(null)
      setUseVision(false)
    })
  }

  function selectFile(nextFile) {
    setError('')
    setUseVision(false)
    if (nextFile && !/\.(?:jpe?g|png|webp|pdf)$/i.test(nextFile.name)) {
      setFile(null)
      setError('Choose a JPEG, PNG, WebP or PDF file.')
      return
    }
    if (nextFile?.size > maxUpload * 1024 * 1024) {
      setFile(null)
      setError('Choose a file under ' + maxUpload + ' MB.')
      return
    }
    setFile(nextFile)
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
    void run('Calculating quotation…', async () => {
      const order = { dealer_code: dealer, items: rows.map(row =>
        ({ sku: row.sku, quantity: row.quantity, extra_discount: row.extra || '0' })) }
      setQuote(await api('/api/quotes', null, json(order)))
    })
  }

  const editable = !busy && !quote
  const valid = rows.length > 0 && rows.every(row =>
    products.has(row.sku) && Number(row.quantity) > 0 && row.confirmed)

  return (
    <div className="quote-workflow">
      <div className="workflow-heading" data-stage={stage}>
          <div>
            <h1 className="workspace-title" ref={heading} tabIndex={-1}>
              {stage === 0 ? 'Create a quotation' : stage === 1 ? 'Review your order' : 'Your quotation'}
            </h1>
            <p className="muted">{stage === 0 ? 'Turn order notes, PDFs and emails into itemised GST quotations.' :
              stage === 1 ? 'Check catalogue matches and quantities against the original order.' :
                'Review the totals and download a copy for your records.'}</p>
          </div>
          {stage === 1 && <button type="button" className="quote-button quote-button-secondary"
            disabled={busy} onClick={() => { setEditingSource(true); setError('') }}>← Change source</button>}
          {stage === 0 && source && <button type="button" className="quote-button quote-button-secondary"
            disabled={busy} onClick={() => { setEditingSource(false); setError('') }}>Resume review →</button>}
          {stage === 0 && <button type="button" className="quote-button mobile-sample"
            disabled={busy || !catalogue || !dealers} onClick={() => extract('sample')}>
            Load sample order <span aria-hidden="true">↗</span>
          </button>}
      </div>
      <ol className="workflow-steps" aria-label="Quotation progress">
        {['Source order', 'Review items', 'Export quote'].map((name, index) => (
          <li key={name} aria-current={index === stage ? 'step' : undefined} data-complete={index < stage}>
            <span aria-hidden="true">{index < stage ? '✓' : index + 1}</span>{name}
          </li>
        ))}
      </ol>
      {activity && <p role="status" className="workspace-progress"><span aria-hidden="true" />{activity}</p>}
      {(error || dealerError || catalogueError) &&
        <p role="alert" className="workspace-error">
          {error || dealerError?.message || catalogueError?.message}
        </p>}
      {stage === 0 && <OrderIntake busy={busy} catalogueReady={Boolean(catalogue && dealers)} extract={extract}
        file={file} maxUpload={maxUpload} photoSelected={photoSelected} providerNames={providerNames}
        selectFile={selectFile} setText={setText} setUseVision={setUseVision} text={text} useVision={useVision} />}
      {stage === 1 && (
        <div className="review-grid">
          <section className={panel + ' source-card'}>
            <h2>Source order</h2>
            {source.mode === 'sample transcript' && <p className="mb-3 text-sm text-slate-600">Synthetic photo with a prepared transcript.</p>}
            {source.extractor && <p className="mb-3 text-sm text-slate-600">
              {source.vision_fallback ? 'Cloud vision was unavailable. Read locally.' :
                source.extractor === 'local' ? 'Read locally' : 'Read with ' + providerLabels[source.extractor]}
            </p>}
            {photoUrl && (
              <a className="source-photo" href={photoUrl} target="_blank" rel="noreferrer">
                <img className="w-full rounded-md" src={photoUrl}
                  alt={source.source_url ? 'Synthetic handwritten order' : 'Uploaded order'} />
                <span>Open full-size image <span aria-hidden="true">↗</span></span>
              </a>
            )}
            {pdfSource && preview && <a className="quote-button quote-button-secondary" href={preview}
              target="_blank" rel="noreferrer">Open original PDF <span aria-hidden="true">↗</span></a>}
            {source.text && <pre className="whitespace-pre-wrap break-words text-sm">{source.text}</pre>}
          </section>
          <form className={panel + ' review-card'} onSubmit={submit}>
            <div className="review-heading">
              <h2>Order items</h2>
              <span>{confirmed} of {rows.length} confirmed</span>
            </div>
            <p className="muted mt-1">{source.warning}</p>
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
                <fieldset key={row.id} disabled={!editable} className="review-row" data-confirmed={row.confirmed}>
                  <legend className="px-1 text-sm font-medium">Line {index + 1}</legend>
                  {row.raw && <p className="mb-2 break-words text-sm">{row.raw}</p>}
                  {!row.confirmed && row.reasons.length > 0 &&
                    <p className="mb-2 text-sm text-amber-900">{row.reasons.join(' · ')}</p>}
                  {row.candidates.length > 0 && !row.confirmed && <div className="mb-3 flex flex-wrap gap-2">
                    {row.candidates.map(candidate => (
                      <button key={candidate.sku} title={candidate.description} type="button"
                        aria-pressed={row.sku === candidate.sku} onClick={() => choose(row, candidate.sku)}
                        className="candidate-option">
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
            <div className="review-actions">
              <button type="button" className="quote-button quote-button-secondary"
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
            disabled={busy} onClick={() => run('Checking approval…', async () => setQuote(await api('/api/quotes/' + quote.id)))}>Refresh approval status</button>}
        </div>
      </>}
    </div>
  )
}
