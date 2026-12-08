// Thin fetch wrapper. Locally the backend serves the UI (same origin) or Vite proxies /api.
// In a split deployment, VITE_API_BASE_URL points at the backend's HTTPS origin.
const BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

export const apiUrl = (path) => new URL(BASE + path, window.location.origin)

export async function api(path, params, options) {
  const url = apiUrl(path)
  if (params) Object.entries(params).forEach(([k, v]) => v !== '' && v != null && url.searchParams.set(k, v))
  const res = await fetch(url, options)
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : body.detail?.[0]?.msg
    throw new Error(detail || res.statusText)
  }
  return res.json()
}

export const inr = (n) =>
  n == null ? '' : '₹' + Number(n).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
