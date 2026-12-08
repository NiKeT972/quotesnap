import { useState } from 'react'
import { button, input } from './Quotation'

export default function OrderIntake({ busy, catalogueReady, extract, file, maxUpload, pdfSelected,
  providerNames, selectFile, setText, setUseVision, text, useVision }) {
  const [mode, setMode] = useState('document')
  const [dragging, setDragging] = useState(false)

  return (
    <div className="intake-grid">
      <section className="quote-card intake-card" aria-labelledby="intake-title">
        <h2 id="intake-title">Add an order</h2>
        <p className="muted">Upload the original document or paste the order details.</p>
        <div className="source-switch" role="group" aria-label="Order input">
          <button type="button" aria-pressed={mode === 'document'} disabled={busy}
            onClick={() => setMode('document')}>Photo or PDF</button>
          <button type="button" aria-pressed={mode === 'text'} disabled={busy}
            onClick={() => setMode('text')}>Paste email</button>
        </div>
        {mode === 'document' ? (
          <>
            <label className="file-drop" data-dragging={dragging} data-disabled={busy} htmlFor="order-file"
              onDragOver={event => { event.preventDefault(); if (!busy) setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={event => {
                event.preventDefault()
                setDragging(false)
                if (!busy) selectFile(event.dataTransfer.files[0] || null)
              }}>
              <input id="order-file" className="sr-only" type="file" aria-label="Photo or PDF"
                accept="image/jpeg,image/png,image/webp,application/pdf" disabled={busy}
                onChange={event => { selectFile(event.target.files[0] || null); event.target.value = '' }} />
              <span className="upload-mark" aria-hidden="true">↑</span>
              <strong>{file ? file.name : 'Choose an order file'}</strong>
              <span>{file ? 'Choose a different file' : <><b>Browse files</b> or drag one here</>}</span>
              <small>JPEG, PNG, WebP or PDF · Up to {maxUpload} MB</small>
            </label>
            {file && providerNames.length > 0 &&
              <label className="vision-option">
                <input type="checkbox" checked={useVision} disabled={busy}
                  onChange={event => setUseVision(event.target.checked)} />
                {pdfSelected ? 'Use cloud vision. This can send image-only PDFs of up to three pages to ' :
                  'Use cloud vision. This sends the photo to '}{providerNames.join(' or ')}.
              </label>}
            <button className={button} disabled={busy || !file} type="button"
              onClick={() => extract('document')}>Read document <span aria-hidden="true">→</span></button>
          </>
        ) : (
          <>
            <div className="email-label">
              <label className="field-label" htmlFor="order-text">Pasted email</label>
              {!text && <button type="button" className="text-action" disabled={busy}
                onClick={() => setText('110mm SWR bend = 10 dozen')}>Use example</button>}
            </div>
            <textarea id="order-text" className={input + ' email-input'} rows={6} value={text}
              maxLength={20000} disabled={busy} placeholder="Example: 110mm SWR bend = 10 dozen"
              onChange={event => setText(event.target.value)} />
            <button className={button} type="button" disabled={busy || !text.trim()}
              onClick={() => extract('text')}>Read email <span aria-hidden="true">→</span></button>
          </>
        )}
      </section>
      <aside className="sample-card" aria-labelledby="sample-title">
        <div className="sample-art" aria-hidden="true">
          <div className="paper-back" />
          <div className="paper-front">
            <i /><i /><i /><i />
          </div>
          <div className="paper-check">✓</div>
        </div>
        <h2 id="sample-title">Try a sample order</h2>
        <p>Start with a handwritten example and follow it through to a priced PDF and Excel quotation.</p>
        <button className="quote-button quote-button-secondary" type="button"
          disabled={busy || !catalogueReady} onClick={() => extract('sample')}>
          Load sample order <span aria-hidden="true">↗</span>
        </button>
      </aside>
    </div>
  )
}
