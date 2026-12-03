import { useState } from 'react'
import { useApi } from '../lib/useApi'
import { inr } from '../lib/api'

export default function Catalogue() {
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const cats = useApi('/api/categories')
  const { data, loading, error } = useApi('/api/products', { q, category, limit: 500 })

  return (
    <section>
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <label className="flex flex-col text-xs font-medium text-slate-600">
          Search SKU, description or how dealers write it
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder='e.g. "pona inch", "nali", "L-bow"'
            className="mt-1 w-80 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </label>
        <label className="flex flex-col text-xs font-medium text-slate-600">
          Category
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All ({cats.data?.reduce((a, c) => a + c.count, 0) ?? '…'})</option>
            {cats.data?.map((c) => (
              <option key={c.category} value={c.category}>{c.category} ({c.count})</option>
            ))}
          </select>
        </label>
        <span className="ml-auto text-sm text-slate-500">{loading ? 'Loading…' : `${data?.total ?? 0} products`}</span>
      </div>
      {error && <p className="text-red-600">Could not load products: {error.message}</p>}
      <Table
        cols={['SKU', 'Description', 'Category', 'Size', 'Class', 'Unit', 'HSN', 'GST', 'List price']}
        rows={data?.items?.map((p) => [
          <code className="text-xs">{p.sku}</code>, p.description, p.category, p.size, p.pressure_class, p.unit,
          p.hsn_code, `${p.gst_rate}%`, <span className="tabular-nums">{inr(p.list_price)}</span>,
        ])}
        alignRight={[7, 8]}
      />
    </section>
  )
}

export function Table({ cols, rows, alignRight = [] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full text-sm">
        <thead className="bg-brand-900 text-left text-xs uppercase tracking-wide text-white">
          <tr>{cols.map((c, i) => <th key={c} className={`px-3 py-2 ${alignRight.includes(i) ? 'text-right' : ''}`}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows?.map((r, i) => (
            <tr key={i} className="border-t border-slate-100 odd:bg-white even:bg-brand-50/40">
              {r.map((cell, j) => (
                <td key={j} className={`px-3 py-1.5 ${alignRight.includes(j) ? 'text-right' : ''}`}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
