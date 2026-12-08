import { apiUrl, inr } from '../lib/api'

export const button = 'quote-button'
export const input = 'quote-input'
export const panel = 'quote-card'

export default function Quotation({ quote }) {
  const pending = quote.status === 'pending_approval'
  const amounts = [
    ['Taxable value', 'taxable'], ['CGST', 'cgst'], ['SGST', 'sgst'],
    ['IGST', 'igst'], ['Rounding', 'rounding'], ['Grand total', 'total'],
  ]
  return (
    <section className={panel + ' quotation-card'}>
      <div className="quotation-heading">
        <div>
          <h2>{quote.number}</h2>
          <p className="muted">{quote.dealer.name} · {quote.dealer.city} · {quote.dealer.state}</p>
        </div>
        <div className="quotation-downloads">
          <p className="quote-state" data-pending={pending}>
            {pending ? 'Pending manager approval' : quote.status === 'approved' ? 'Manager approved' : 'Ready to export'}
          </p>
          {!pending && Object.entries({ pdf: 'Download PDF', xlsx: 'Download Excel' }).map(([extension, label]) => (
            <a key={extension} className={button + (extension === 'pdf' ? '' : ' quote-button-secondary')}
              href={apiUrl('/api/quotes/' + quote.id + '/export/' + extension)}>{label} <span aria-hidden="true">↓</span></a>
          ))}
        </div>
      </div>
      {pending && (
        <ul className="my-4 list-disc rounded-md bg-amber-50 py-2 pr-4 pl-8 text-sm text-amber-900">
          {quote.approval_reasons.map(reason => <li key={reason}>{reason}</li>)}
        </ul>
      )}
      <div className="quotation-table">
        <table className="w-full text-left text-sm">
          <thead className="bg-brand-50">
            <tr>{['Product', 'Qty', 'Net rate', 'Taxable', 'CGST', 'SGST', 'IGST', 'Total'].map(label =>
              <th key={label} scope="col" className="p-2">{label}</th>)}</tr>
          </thead>
          <tbody>
            {quote.lines.map((line, index) => (
              <tr className="border-b border-slate-100" key={line.sku + '-' + index}>
                <td className="p-2">{line.description}<br /><span className="text-xs text-slate-600">{line.sku}</span></td>
                <td className="whitespace-nowrap p-2">{Number(line.quantity)} {line.unit}</td>
                {['rate', 'taxable', 'cgst', 'sgst', 'igst', 'total'].map(key =>
                  <td className="p-2" key={key}>{inr(line[key])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="quotation-totals">
        {amounts.map(([label, key]) => (
          <div key={key} data-total={key === 'total'}>
            <dt>{label}</dt><dd>{inr(quote.totals[key])}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
