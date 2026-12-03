import { useEffect, useState } from 'react'
import { api } from './api'

// Fetch JSON whenever `path` or `params` change. Returns { data, error, loading }.
export function useApi(path, params) {
  const key = JSON.stringify(params || {})
  const [state, setState] = useState({ data: null, error: null, loading: true })
  useEffect(() => {
    let live = true
    setState((s) => ({ ...s, loading: true }))
    api(path, params)
      .then((data) => live && setState({ data, error: null, loading: false }))
      .catch((error) => live && setState({ data: null, error, loading: false }))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key])
  return state
}
