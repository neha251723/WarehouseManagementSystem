import { useCallback, useEffect, useState, FormEvent } from 'react'
import { api, tok } from './api'

type Role = 'admin' | 'auditor' | 'technician'
type Pallet = { number: string; barcode: string; item: string; quantity: number; location: string; loaded_at: string; loaded_by: string }
type Loc = { code: string; is_transfer: boolean; pallet: Pallet | null }
type Me = { username: string; role: Role }
const fmt = (s: string) => new Date(s).toLocaleString()

function usePoll<T>(path: string, ms = 4000) {
  const [data, setData] = useState<T | null>(null); const [error, setError] = useState('')
  const load = useCallback(() => api<T>(path).then(d => { setData(d); setError('') }).catch(e => setError(e.message)), [path])
  useEffect(() => { load(); const i = setInterval(load, ms); const v = () => document.visibilityState === 'visible' && load()
    document.addEventListener('visibilitychange', v); return () => { clearInterval(i); document.removeEventListener('visibilitychange', v) } }, [load, ms])
  return { data, error, reload: load }
}

export default function App() {
  const [me, setMe] = useState<Me | null>(null); const [ready, setReady] = useState(false); const [tab, setTab] = useState('map')
  useEffect(() => { const out = () => setMe(null); window.addEventListener('unauth', out)
    if (tok.get()) api<Me>('/auth/me').then(setMe).catch(() => {}).finally(() => setReady(true)); else setReady(true)
    return () => window.removeEventListener('unauth', out) }, [])
  if (!ready) return null
  if (!me) return <Login onLogin={m => { setMe(m); setTab('map') }} />
  const tabs = [['map', 'Map'], ['shuttle', 'Shuttle'], ...(me.role !== 'technician' ? [['dash', 'Dashboard']] : []), ...(me.role === 'admin' ? [['users', 'Users']] : [])]
  return <div className="app">
    <header><b>Warehouse</b><nav>{tabs.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</nav>
      <span className="who">{me.username} ({me.role}) <button onClick={async () => { await api('/auth/logout', { method: 'POST' }).catch(() => {}); tok.set(null); setMe(null) }}>Log out</button></span></header>
    <main>{tab === 'map' && <MapView me={me} />}{tab === 'shuttle' && <ShuttleView />}{tab === 'dash' && <Dashboard />}{tab === 'users' && <Users />}</main></div>
}

function Login({ onLogin }: { onLogin: (m: Me) => void }) {
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [e, setE] = useState('')
  const go = async (ev: FormEvent) => { ev.preventDefault(); try { const r = await api('/auth/login', { method: 'POST', body: { username: u, password: p } }); tok.set(r.token); onLogin({ username: r.username, role: r.role }) } catch (x: any) { setE(x.message) } }
  return <form className="card login" onSubmit={go}><h2>Warehouse login</h2><input placeholder="Username" value={u} onChange={x => setU(x.target.value)} autoFocus />
    <input placeholder="Password" type="password" value={p} onChange={x => setP(x.target.value)} />{e && <p className="err" role="alert">{e}</p>}<button className="primary">Log in</button></form>
}

function MapView({ me }: { me: Me }) {
  const { data, error, reload } = usePoll<{ locations: Loc[]; occupied: number; free: number }>('/warehouse')
  const [sel, setSel] = useState<string | null>(null); const [load, setLoad] = useState<string | null>(null); const [note, setNote] = useState<{ ok: boolean; t: string } | null>(null)
  const canOp = me.role !== 'auditor'; const cur = data?.locations.find(l => l.code === sel)
  const unload = async (c: string) => { if (!confirm(`Unload pallet from ${c}? It will leave warehouse stock.`)) return
    try { const p = await api<Pallet>(`/locations/${c}/unload`, { method: 'POST' }); setNote({ ok: true, t: `Pallet ${p.number} unloaded from ${c} to A1.` }) } catch (e: any) { setNote({ ok: false, t: e.message }) } reload() }
  if (!data) return <p>{error || 'Loading…'}</p>
  const rows = [1, 2, 3, 4, 5]
  return <div>
    <div className="bar"><span>Occupied <b>{data.occupied}</b> · Free <b>{data.free}</b> of 24</span>{canOp && <button className="primary" onClick={() => setLoad('')}>Load pallet</button>}</div>
    {error && <p className="err">Connection problem: {error} (retrying)</p>}{note && <p className={note.ok ? 'ok' : 'err'} role="status">{note.t}</p>}
    <div className="grid" role="grid" aria-label="Warehouse floor">
      <div /> {'ABCDE'.split('').map(c => <div key={c} className="axis">{c}</div>)}
      {rows.map(r => <><div key={'r' + r} className="axis">{r}</div>{'ABCDE'.split('').map(c => { const l = data.locations.find(x => x.code === c + r)!
        const cls = l.is_transfer ? 'tp' : l.pallet ? 'occ' : 'free'
        return <button key={l.code} className={`cell ${cls} ${sel === l.code ? 'sel' : ''}`} aria-label={`${l.code} ${l.is_transfer ? 'transfer point' : l.pallet ? 'occupied' : 'free'}`}
          onClick={() => l.is_transfer ? setSel(null) : l.pallet ? setSel(l.code) : canOp ? setLoad(l.code) : setSel(null)}>
          <b>{l.code}</b><small>{l.is_transfer ? '⇄ Transfer' : l.pallet ? '● Occupied' : '○ Free'}</small></button> })}</>)}
    </div>
    <div className="legend"><span className="sw free" /> Free (○) <span className="sw occ" /> Occupied (●) <span className="sw tp" /> A1 Transfer point (⇄)</div>
    {cur?.pallet && <div className="card"><h3>Pallet at {cur.code}</h3><Detail p={cur.pallet} />
      {canOp && <button className="danger" onClick={() => unload(cur.code)}>Unload</button>}<button onClick={() => setSel(null)}>Close</button></div>}
    {load !== null && <LoadDialog initial={load} onClose={() => setLoad(null)} onDone={(t, ok) => { setNote({ ok, t }); setLoad(null); reload() }} />}
  </div>
}
const Detail = ({ p }: { p: Pallet }) => <dl><dt>Pallet</dt><dd>{p.number}</dd><dt>Barcode</dt><dd>{p.barcode}</dd><dt>Item</dt><dd>{p.item}</dd><dt>Quantity</dt><dd>{p.quantity}</dd><dt>Loaded</dt><dd>{fmt(p.loaded_at)} by {p.loaded_by}</dd></dl>

function LoadDialog({ initial, onClose, onDone }: { initial: string; onClose: () => void; onDone: (t: string, ok: boolean) => void }) {
  const [f, setF] = useState({ number: '', barcode: '', item: '', quantity: '', location: initial }); const [e, setE] = useState(''); const [busy, setBusy] = useState(false)
  const set = (k: string) => (x: any) => setF({ ...f, [k]: x.target.value })
  const submit = async (ev: FormEvent) => { ev.preventDefault(); setBusy(true); setE('')
    try { const p = await api<Pallet>('/pallets/load', { method: 'POST', body: { ...f, quantity: Number(f.quantity) } }); onDone(`Pallet ${p.number} loaded to ${p.location}.`, true) } catch (x: any) { setE(x.message) } setBusy(false) }
  return <div className="modal" role="dialog" aria-modal="true"><form className="card" onSubmit={submit}><h3>Load pallet (A1 → storage)</h3>
    <label>Pallet number<input required value={f.number} onChange={set('number')} maxLength={40} /></label>
    <label>Barcode<input required value={f.barcode} onChange={set('barcode')} maxLength={64} /></label>
    <label>Item / product<input required value={f.item} onChange={set('item')} maxLength={120} /></label>
    <label>Quantity<input required type="number" min={1} max={100000} step={1} value={f.quantity} onChange={set('quantity')} /></label>
    <label>Destination<input required pattern="[A-Ea-e][1-5]" title="A–E + 1–5, not A1" value={f.location} onChange={set('location')} /></label>
    {e && <p className="err" role="alert">{e}</p>}<div className="row"><button type="button" onClick={onClose}>Cancel</button><button className="primary" disabled={busy}>{busy ? 'Loading…' : 'Load'}</button></div></form></div>
}

function ShuttleView() {
  const { data, error } = usePoll<{ identifier: string; status: string; battery: number } | null>('/shuttle', 5000)
  if (!data) return <p>{error || 'No shuttle configured.'}</p>
  return <div className="card"><h3>Shuttle</h3><dl><dt>ID</dt><dd>{data.identifier}</dd><dt>Status</dt><dd>{data.status}</dd><dt>Battery</dt><dd>{data.battery}%
    <div className="meter"><i style={{ width: data.battery + '%' }} /></div></dd></dl></div>
}

type Dash = { occupied: number; free: number; capacity: number; total_units: number; history: { date: string; occupied: number | null; free: number | null }[]; pallets: Pallet[]; recent_movements: any[] }
function Dashboard() {
  const { data: d, error } = usePoll<Dash>('/dashboard', 5000)
  if (!d) return <p>{error || 'Loading…'}</p>
  const W = 420, H = 180, bw = 40, gap = (W - 7 * bw) / 8
  return <div>
    <div className="stats"><div className="card"><small>Occupied</small><h2>{d.occupied}</h2></div><div className="card"><small>Free</small><h2>{d.free}</h2></div>
      <div className="card"><small>Utilisation</small><h2>{Math.round(100 * d.occupied / d.capacity)}%</h2></div><div className="card"><small>Units in stock</small><h2>{d.total_units}</h2></div></div>
    <div className="card"><h3>Occupancy, last 7 days</h3><p className="muted">Past days = end-of-day snapshot; today = live count.</p>
      <svg viewBox={`0 0 ${W} ${H + 24}`} className="chart" role="img" aria-label="Occupied and free storage per day">
        {d.history.map((h, i) => { const x = gap + i * (bw + gap), oh = h.occupied === null ? 0 : H * h.occupied / d.capacity
          return <g key={h.date}>{h.occupied === null ? <text x={x + bw / 2} y={H / 2} textAnchor="middle" fontSize="10">n/a</text> : <>
            <rect x={x} y={0} width={bw} height={H - oh} fill="#16a34a" /><rect x={x} y={H - oh} width={bw} height={oh} fill="#dc2626" />
            <text x={x + bw / 2} y={H - oh + 14} textAnchor="middle" fontSize="11" fill="#fff">{h.occupied}</text><text x={x + bw / 2} y={14} textAnchor="middle" fontSize="11" fill="#fff">{h.free}</text></>}
            <text x={x + bw / 2} y={H + 16} textAnchor="middle" fontSize="10" fill="currentColor">{h.date.slice(5)}</text></g> })}</svg>
      <div className="legend"><span className="sw occ" /> Occupied <span className="sw free" /> Free</div></div>
    <div className="card"><h3>Pallets in stock ({d.pallets.length})</h3><div className="scroll"><table><thead><tr><th>Loc</th><th>Pallet</th><th>Barcode</th><th>Item</th><th>Qty</th><th>Loaded</th></tr></thead>
      <tbody>{d.pallets.map(p => <tr key={p.number}><td>{p.location}</td><td>{p.number}</td><td>{p.barcode}</td><td>{p.item}</td><td>{p.quantity}</td><td>{fmt(p.loaded_at)}</td></tr>)}</tbody></table></div></div>
    <div className="card"><h3>Recent movements</h3><div className="scroll"><table><thead><tr><th>When</th><th>Action</th><th>Pallet</th><th>Item</th><th>Qty</th><th>Loc</th><th>By</th></tr></thead>
      <tbody>{d.recent_movements.map((m, i) => <tr key={i}><td>{fmt(m.at)}</td><td>{m.action}</td><td>{m.pallet_number}</td><td>{m.item}</td><td>{m.quantity}</td><td>{m.location}</td><td>{m.user}</td></tr>)}</tbody></table></div></div></div>
}

type U = { id: number; username: string; role: Role }
function Users() {
  const { data, reload, error } = usePoll<U[]>('/users', 10000); const [f, setF] = useState({ username: '', password: '', role: 'technician' }); const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)
  const run = async (fn: () => Promise<any>, ok: string) => { try { await fn(); setMsg({ ok: true, t: ok }) } catch (e: any) { setMsg({ ok: false, t: e.message }) } reload() }
  return <div><form className="card" onSubmit={ev => { ev.preventDefault(); run(() => api('/users', { method: 'POST', body: f }), 'User created.').then(() => setF({ ...f, username: '', password: '' })) }}>
    <h3>Create user</h3><div className="row"><input placeholder="Username" required value={f.username} onChange={e => setF({ ...f, username: e.target.value })} />
      <input placeholder="Password" type="password" required value={f.password} onChange={e => setF({ ...f, password: e.target.value })} />
      <select value={f.role} onChange={e => setF({ ...f, role: e.target.value })}><option value="technician">Technician</option><option value="auditor">Auditor</option></select><button className="primary">Create</button></div></form>
    {msg && <p className={msg.ok ? 'ok' : 'err'} role="status">{msg.t}</p>}{error && <p className="err">{error}</p>}
    <div className="card scroll"><table><thead><tr><th>User</th><th>Role</th><th>Actions</th></tr></thead><tbody>{data?.map(u => <tr key={u.id}><td>{u.username}</td>
      <td>{u.role === 'admin' ? 'admin' : <select value={u.role} onChange={e => run(() => api(`/users/${u.id}`, { method: 'PATCH', body: { role: e.target.value } }), 'Role updated.')}><option value="technician">technician</option><option value="auditor">auditor</option></select>}</td>
      <td>{u.role !== 'admin' && <><button onClick={() => { const p = prompt(`New password for ${u.username}:`); if (p) run(() => api(`/users/${u.id}`, { method: 'PATCH', body: { password: p } }), 'Password reset; user signed out.') }}>Reset password</button>
        <button className="danger" onClick={() => confirm(`Remove access for ${u.username}?`) && run(() => api(`/users/${u.id}`, { method: 'DELETE' }), 'Access removed.')}>Remove</button></>}</td></tr>)}</tbody></table></div></div>
}
