import { useApi } from '../lib/useApi'
import { Table } from './Catalogue'

export default function Dealers({ companyState }) {
  const { data, error } = useApi('/api/dealers')
  return (
    <section>
      <p className="mb-4 text-sm text-slate-600">
        50 fictional dealers. GSTINs are <strong>sample data</strong>: correctly formatted with a valid check digit, but
        randomly generated. Dealers in the company's state (code {companyState}) are billed CGST + SGST; others IGST.
      </p>
      {error && <p className="text-red-600">{error.message}</p>}
      <Table
        cols={['Code', 'Dealer', 'City', 'State', 'GSTIN (sample)', 'Tier', 'Credit', 'GST type']}
        rows={data?.map((d) => [
          d.dealer_code, d.name, d.city, d.state, <code className="text-xs">{d.gstin}</code>, d.tier, d.credit_terms,
          d.state_code === companyState ? 'CGST + SGST' : 'IGST',
        ])}
      />
    </section>
  )
}
