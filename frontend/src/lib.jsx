import { createContext, useContext, useEffect, useState } from 'react'

export async function api(path, method = 'GET', body) {
  let r
  try { r = await fetch('/api' + path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body && JSON.stringify(body) }) }
  catch { throw new Error('Cannot reach the server. Check that the backend is running.') }
  const d = await r.json().catch(() => null)
  if (!r.ok) {
    const e = new Error(typeof d?.detail === 'string' ? d.detail : Array.isArray(d?.detail) ? 'Check these fields: ' + d.detail.map(x => x.loc.at(-1)).join(', ') : 'Something went wrong. Try again.')
    e.status = r.status; throw e
  }
  return d
}
export function useLoad(path) {
  const [s, set] = useState({ data: null, error: '' }), [n, bump] = useState(0)
  useEffect(() => { let on = true; api(path).then(data => on && set({ data, error: '' }), e => on && set({ data: null, error: e.message })); return () => { on = false } }, [path, n])
  return { ...s, reload: () => bump(x => x + 1) }
}
const Auth = createContext(null)
export const useAuth = () => useContext(Auth)
export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined)
  useEffect(() => { api('/me').then(setUser, () => setUser(null)) }, [])
  return <Auth.Provider value={{ user, setUser }}>{children}</Auth.Provider>
}
export const money = v => '$' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
export const pct = (v, d = 1) => (v * 100).toFixed(d) + '%'
export const num = v => Number(v).toLocaleString('en-US')
export const LOW = 14, HIGH = 63      // the model's limits (0.137 and 0.634) on the 0 to 100 scale shown to people
export const risk = (s, a) => { const r = Math.round(s * 100); return a === 'approve' ? Math.min(r, LOW - 1) : a === 'verify' ? Math.min(Math.max(r, LOW), HIGH - 1) : a === 'block' ? Math.max(r, HIGH) : r }
export const ACTION = { approve: 'Safe', verify: 'OTP needed', block: 'Stopped' }
export const nice = v => ({ missing: 'Not given', other: 'Other', ie: 'Internet Explorer', ios: 'iOS', mac: 'macOS' })[v] || (/\./.test(v) ? v : v.charAt(0).toUpperCase() + v.slice(1))
export const when = s => new Date(s).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })
export function Tag({ a, children }) { return <span className={'tag ' + a}><i />{children || ACTION[a]}</span> }
