import { apiUrl, inr } from '../lib/api'

export const button = 'rounded-md bg-brand-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50'
export const input = 'w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm'
export const panel = 'rounded-lg border border-slate-200 bg-white p-5'

export default function Quotation({ quote }) {
  const pending = quote.status === 'pending_approval'
  const amounts = [
    ['Taxable value', 'taxable'], ['CGST', 'cgst'], ['SGST', 'sgst'],
    ['IGST', 'igst'], ['Rounding', 'rounding'], ['Grand total', 'total'],
  ]
  return (
    <section className={panel}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">{quote.number}</h2>
          <p className="text-sm text-slate-600">{quote.dealer.name} · {quote.dealer.city} · {quote.dealer.state}</p>
        </div>
        <p className="rounded-md bg-slate-100 px-3 py-2 text-sm font-medium">
          {pending ? 'Pending manager approval' : quote.status === 'approved' ? 'Manager approved' : 'Ready to export'}
        </p>
      </div>
      {pending && (
        <ul className="my-4 list-disc rounded-md bg-amber-50 py-2 pr-4 pl-8 text-sm text-amber-900">
          {quote.approval_reasons.map(reason => <li key={reason}>{reason}</li>)}
        </ul>
      )}
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-100">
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
      <dl className="my-4 ml-auto grid max-w-xs grid-cols-2 gap-2 text-sm">
        {amounts.map(([label, key]) => (
          <div key={key} className={'contents ' + (key === 'total' ? 'font-bold' : '')}>
            <dt>{label}</dt><dd className="text-right">{inr(quote.totals[key])}</dd>
          </div>
        ))}
      </dl>
      {!pending && (
        <div className="flex flex-wrap justify-end gap-3">
          {Object.entries({ pdf: 'Download PDF', xlsx: 'Download Excel' }).map(([extension, label]) => (
            <a key={extension} className={button} href={apiUrl('/api/quotes/' + quote.id + '/export/' + extension)}>{label}</a>
          ))}
        </div>
      )}
    </section>
  )
}
