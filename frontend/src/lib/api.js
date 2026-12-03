// Thin fetch wrapper. Locally the backend serves the UI (same origin) or Vite proxies /api.
// On Vercel, VITE_API_BASE_URL points at the Hugging Face Space.
const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export async function api(path, params) {
  const url = new URL(BASE + path, window.location.origin)
  if (params) Object.entries(params).forEach(([k, v]) => v !== '' && v != null && url.searchParams.set(k, v))
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json()
}

export const inr = (n) =>
  n == null ? '' : '₹' + Number(n).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
