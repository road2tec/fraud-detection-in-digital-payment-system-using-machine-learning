import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Play, Trash2 } from 'lucide-react'
import { api, money, nice, num, risk, Tag, useLoad, when } from './lib'
import { Reasons } from './Check'

export function Dashboard() {
  const { data: s, error, reload } = useLoad('/admin/stats'), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [sure, setSure] = useState(false)
  const act = async (m, say) => { setBusy(true); setMsg(''); setSure(false); try { setMsg(say(await api('/admin/batch', m))); reload() } catch (x) { setMsg(x.message) } setBusy(false) }
  const run = () => act('POST', r => `Scored ${r.scored} payments. ${num(r.left)} left.`)
  if (error) return <p className="err">{error}</p>
  if (!s) return <p>Loading…</p>
  const top = Math.max(...s.histogram, 1), A = s.actions
  return <>
    <div className="head"><div><h1>Dashboard</h1><p>{s.total ? `${num(s.total)} payments scored so far.` : 'No payments scored yet.'} {msg && <b role="status">{msg}</b>}</p></div>
      <div className="row"><button className="btn dark" disabled={busy} onClick={run}><Play size={16} />{busy ? 'Working…' : 'Score 200 test payments'}</button>
        {s.total > 0 && (sure ? <><button className="btn danger" onClick={() => act('DELETE', r => `Removed ${r.removed} batch results.`)}>Yes, clear them</button><button className="btn line" onClick={() => setSure(false)}>Keep</button></> : <button className="btn line" disabled={busy} onClick={() => setSure(true)}><Trash2 size={16} />Clear batch results</button>)}</div></div>
    {!s.total ? <div className="empty"><h2>Start with a batch</h2><p>Score 200 real payments the model has not seen. They are drawn at random, so about 3 in 100 will be fraud.</p></div> : <>
      <div className="kpis">
        <div className="lead"><b>{s.frauds ? `${s.frauds_stopped} of ${s.frauds}` : 'None yet'}</b><span>frauds caught (stopped or asked for OTP)</span></div>
        <div><b>{num(s.open_alerts)}</b><span>alerts to review</span><Link to="/app/alerts">Open alerts</Link></div>
        <div><b>{money(s.blocked_amount)}</b><span>in stopped payments</span></div>
        <div><b>{num(s.users)}</b><span>registered users</span></div>
      </div>
      <div className="panels">
        <section><h2>What the model decided</h2><p>And how many of those payments were really fraud.</p>
          {['approve', 'verify', 'block'].map(k => <div className="route" key={k}><Tag a={k} /><div className="bar"><i className={k} style={{ width: A[k].count / s.total * 100 + '%' }} /></div><b>{num(A[k].count)}</b><small>{A[k].fraud} fraud, {A[k].genuine} genuine{A[k].count - A[k].fraud - A[k].genuine ? `, ${A[k].count - A[k].fraud - A[k].genuine} edited` : ''}</small></div>)}</section>
        <section><h2>Risk scores</h2><p>How many payments got each risk, from 0 (safe) to 100 (very risky). Short bars are drawn taller than their true size so you can see them.</p>
          <div className="hist">{s.histogram.map((n, i) => { const m = (i + .5) / 20; return <div key={i} tabIndex={0} data-tip={`Risk ${i * 5} to ${i * 5 + 5}: ${n} payments`}><i className={m >= s.limits.block ? 'block' : m >= s.limits.verify ? 'verify' : 'approve'} style={{ height: Math.sqrt(n / top) * 100 + '%' }} /></div> })}</div>
          <div className="axis"><span>0</span><span>50</span><span>100</span></div></section>
      </div>
      <div className="panels" style={{ marginTop: 14 }}>
        <section><h2>Top 10 model features</h2><p>Ranked by XGBoost gain importance across 66 inputs.</p>
          {s.feature_importance?.map(f => { const topGain = s.feature_importance[0]?.gain || 1; return <div className="route" key={f.name}><span title={f.group}><b>{f.name}</b></span><div className="bar"><i className="verify" style={{ width: (f.gain / topGain) * 100 + '%' }} /></div><b>{f.gain}</b><small>{f.group}</small></div> })}
        </section>
        <section><h2>Real-time inference latency</h2><p>End-to-end XGBoost + SHAP scoring time for live payment checks.</p>
          <div className="kpis" style={{ gridTemplateColumns: '1fr 1fr', marginTop: 16 }}>
            <div className="lead"><b>{s.avg_latency_ms != null ? `${s.avg_latency_ms} ms` : '—'}</b><span>average scoring latency</span></div>
            <div><b>{s.latest_latency_ms != null ? `${s.latest_latency_ms} ms` : '—'}</b><span>latest check ({num(s.latency_samples)} live checks)</span></div>
          </div>
        </section>
      </div></>}
  </>
}

export function Alerts() {
  const [state, setState] = useState('open'), { data, error, reload } = useLoad('/admin/alerts?state=' + state), [open, setOpen] = useState(null), [why, setWhy] = useState(null), [err, setErr] = useState('')
  const show = async t => { setOpen(open === t.id ? null : t.id); setWhy(null); setErr(''); if (open !== t.id) try { setWhy(await api(`/admin/alerts/${t.id}/reasons`)) } catch (x) { setErr(x.message) } }
  const judge = async (t, verdict) => { try { await api('/admin/alerts/' + t.id, 'POST', { verdict }); setOpen(null); reload() } catch (x) { setErr(x.message) } }
  return <>
    <div className="head"><div><h1>Alerts</h1><p>The model stopped these payments. Check each one and say if it was fraud. The big number is the risk out of 100.</p></div>
      <div className="seg" role="group" aria-label="Filter alerts">{[['open', 'To review'], ['done', 'Reviewed']].map(([k, t]) => <button key={k} aria-pressed={state === k} onClick={() => { setState(k); setOpen(null) }}>{t}</button>)}</div></div>
    {error && <p className="err">{error}</p>}
    {data && !data.length && <div className="empty"><h2>{state === 'open' ? 'Nothing to review' : 'No reviews yet'}</h2><p>{state === 'open' ? 'Blocked payments will appear here, highest risk first.' : 'Alerts you decide on move to this list.'}</p></div>}
    <div className="alerts">{data?.map(t => <article key={t.id}>
      <button aria-expanded={open === t.id} onClick={() => show(t)}><b className="sc">{risk(t.score, t.action)}</b><span><b>{money(t.input.amount)}</b>{nice(t.input.card4)}, {nice(t.input.DeviceType) === 'Not given' ? 'device not given' : t.input.DeviceType}</span><span className="m">{t.source === 'batch' ? 'Test batch' : t.user_name}<small>{when(t.created)}</small></span>{t.review ? <em>{t.review.verdict === 'fraud' ? 'Confirmed fraud' : 'Marked genuine'}</em> : <em>Review</em>}</button>
      {open === t.id && <div className="body"><div><h3>Why was it stopped?</h3>{why ? <Reasons list={why} input={t.input} /> : <p>{err || 'Loading…'}</p>}</div>
        <div>{t.review ? <><h3>{t.review.verdict === 'fraud' ? 'Confirmed as fraud' : 'Marked as genuine'}</h3><p>By {t.review.by}, {when(t.review.at)}. {t.label ? <>The dataset says <b>{t.label}</b>.</> : 'This payment was edited, so there is no dataset answer.'}</p></> : <><h3>Your decision</h3><p>The dataset’s answer is shown after you decide.</p><div className="row"><button className="btn danger" onClick={() => judge(t, 'fraud')}>Confirm fraud</button><button className="btn line" onClick={() => judge(t, 'genuine')}>Mark genuine</button></div>{why && err && <p className="err">{err}</p>}</>}</div></div>}
    </article>)}</div>
  </>
}

export function History() {
  const { data, error } = useLoad('/transactions')
  return <>
    <div className="head"><div><h1>My checks</h1><p>Your last 100 payments and what happened to them.</p></div></div>
    {error && <p className="err">{error}</p>}
    {data && !data.length && <div className="empty"><h2>No checks yet</h2><p>Payments you check are saved here.</p><Link className="btn dark" to="/app">Check a payment</Link></div>}
    {data?.length > 0 && <div className="scroll"><table><thead><tr><th>Time</th><th>Amount</th><th>Risk out of 100</th><th>Model said</th><th>What happened</th><th>Real answer</th></tr></thead><tbody>{data.map(t => <tr key={t.id}><td>{when(t.created)}</td><td>{money(t.input.amount)}</td><td>{risk(t.score, t.action)}</td><td><Tag a={t.action} /></td><td>{t.status[0].toUpperCase() + t.status.slice(1)}</td><td>{t.label ? nice(t.label) : 'Not known, you changed it'}</td></tr>)}</tbody></table></div>}
  </>
}
