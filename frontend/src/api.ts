export const tok = { get: () => localStorage.getItem('t'), set: (v: string | null) => (v ? localStorage.setItem('t', v) : localStorage.removeItem('t')) }
const msg = (d: any): string => !d ? '' : d.detail ? d.detail : Object.entries(d).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(' ') : v}`).join('; ')
export async function api<T = any>(path: string, o: { method?: string; body?: unknown } = {}): Promise<T> {
  const t = tok.get()
  const r = await fetch('/api' + path, { method: o.method || 'GET', headers: { 'Content-Type': 'application/json', ...(t ? { Authorization: 'Token ' + t } : {}) }, body: o.body ? JSON.stringify(o.body) : undefined })
  const d = r.status === 204 ? null : await r.json().catch(() => null)
  if (r.status === 401 && t) { tok.set(null); window.dispatchEvent(new Event('unauth')) }
  if (!r.ok) throw new Error(msg(d) || r.statusText)
  return d as T
}
