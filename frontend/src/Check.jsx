import { useEffect, useRef, useState } from 'react'
import { ArrowRight, CircleCheck, CircleHelp, OctagonX, RefreshCw, RotateCcw } from 'lucide-react'
import { api, HIGH, LOW, money, nice, pct, risk, useLoad } from './lib'

const PARTS = [
  ['The payment', [['amount', 'Amount in dollars', 'How much money is being paid'], ['hour', 'Time of payment', '24-hour clock, so 21:00 is 9 at night'], ['ProductCD', 'Type of payment', 'A code from the dataset. Its meaning is not published']]],
  ['The card', [['card4', 'Card company', 'The name printed on the card'], ['card6', 'Debit or credit', 'Debit uses bank money, credit is borrowed']]],
  ['The people', [['P_emaildomain', 'Sender’s email', 'The part after @ for the person paying'], ['R_emaildomain', 'Receiver’s email', 'The part after @ for the person getting paid']]],
  ['The device', [['DeviceType', 'Phone or computer', 'What the payment was made on'], ['os', 'System', 'Such as Windows or Android'], ['browser', 'Browser', 'The app used to open the website']]],
]
const VERDICT = {
  approve: [CircleCheck, 'Looks safe', 'This payment looks normal, so it goes through.'],
  verify: [CircleHelp, 'Not sure', 'Something looks unusual, so the payer must prove it is them with an OTP.'],
  block: [OctagonX, 'Looks like fraud', 'The risk is high, so the payment is stopped. An admin will check it.'],
}
const has = v => v && v !== 'missing'
/* Plain wording for each group of model inputs. The masked groups follow the dataset's own published description. */
const WHY = {
  'Amount': i => ['The amount', money(i.amount)],
  'Time of day': i => ['The time', String(i.hour).padStart(2, '0') + ':00'],
  'Email domains': i => ['The email addresses', `Sender: ${nice(i.P_emaildomain)}. Receiver: ${nice(i.R_emaildomain)}`],
  'This card\'s past payments': () => ['How this card was used before', 'Number of earlier payments, usual amount and the gap since the last one'],
  'Device': i => ['The device', [i.DeviceType, i.os, i.browser].filter(has).map(nice).join(', ') || 'No device details were given'],
  'Payment category': i => ['The type of payment', 'Code ' + i.ProductCD],
  'Card and billing area': i => ['The card and its area', [i.card4, i.card6].filter(has).map(nice).join(', ') || 'Card details'],
  'Linked activity counts (masked)': () => ['Things linked to this card', 'Such as how many addresses are used with it'],
  'Days since earlier events (masked)': () => ['Days since earlier activity', 'Such as days since the previous payment'],
  'Match checks (masked)': () => ['Whether the details match', 'Such as the name on the card and the address'],
  'Identity and distance (masked)': () => ['Connection and distance', 'Internet connection details and how far apart the places are'],
}
const size = e => Math.abs(e) >= 1 ? 'Big effect' : Math.abs(e) >= .35 ? 'Medium effect' : 'Small effect'
const strip = ({ id, past_payments, ...f }) => f

export function Meter({ score, action, limits }) {
  return <div className="meter"><div className="track"><i className="approve" style={{ width: pct(limits.verify, 2) }} /><i className="verify" style={{ width: pct(limits.block - limits.verify, 2) }} /><i className="block" style={{ flex: 1 }} />{action && <b style={{ left: pct(score, 2) }} />}</div>
    <div className="ends"><span>Safe</span><span style={{ left: pct(limits.verify, 2) }}>{LOW} and up: OTP</span><span style={{ left: pct(limits.block, 2) }}>{HIGH} and up: stop</span></div></div>
}
export function Reasons({ list, input }) {
  const part = (title, cls, rows) => rows.length > 0 && <div className={'why ' + cls}><h4>{title}</h4><ul>{rows.map(r => { const [t, d] = WHY[r.name]?.(input) || [r.name, '']; return <li key={r.name}><span><b>{t}</b><small>{d}</small></span><em>{size(r.effect)}</em></li> })}</ul></div>
  return <>{part('Made it look risky', 'up', list.filter(r => r.effect > 0))}{part('Made it look safe', 'down', list.filter(r => r.effect < 0))}</>
}
function answer({ label, action }) {
  if (!label) return <>You changed this payment, so there is no real answer to compare with.</>
  const fraud = label === 'fraud'
  return <><b>Real answer: {fraud ? 'this was fraud.' : 'this was a genuine payment.'}</b> {fraud ? { approve: 'The model got it wrong and let it through.', verify: 'The model was right to ask for an OTP.', block: 'The model was right to stop it.' }[action] : { approve: 'The model was right to let it through.', verify: 'The model was extra careful here.', block: 'The model got it wrong and stopped a good payment.' }[action]}</>
}
const NOT_SENT = { setup: 'The OTP email is not set up yet. Add the Gmail details in backend/.env and restart the server.', address: 'This account has a test email address that cannot receive mail. Log in with a real email address.', login: 'Gmail did not accept the email or App Password in backend/.env.', network: 'The OTP email could not be sent. Check the internet connection and try again.' }

export default function Check() {
  const { data, error, reload } = useLoad('/samples'), { data: model } = useLoad('/model')
  const [pick, setPick] = useState(null), [f, setF] = useState(null), [res, setRes] = useState(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false), [code, setCode] = useState(''), [otpErr, setOtpErr] = useState(''), [sending, setSending] = useState(false)
  const out = useRef(null)
  const choose = s => { setPick(s); setF(strip(s)); setRes(null); setErr('') }
  useEffect(() => { if (data) choose(data.samples[0]) }, [data])
  const on = k => e => { setF({ ...f, [k]: e.target.value }); setRes(null) }
  const submit = async e => {
    e.preventDefault(); setBusy(true); setErr(''); setCode(''); setOtpErr('')
    try { setRes(await api('/check', 'POST', { ...f, sample_id: pick.id, amount: Number(f.amount), hour: Number(f.hour) })); setTimeout(() => out.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 60) } catch (x) { setErr(x.message) }
    setBusy(false)
  }
  const verify = async e => {
    e.preventDefault(); setOtpErr('')
    try { const t = await api(`/transactions/${res.id}/otp`, 'POST', { code }); setRes({ ...res, status: t.status }) } catch (x) { setOtpErr(x.message) }
  }
  const again = async () => {
    setOtpErr(''); setSending(true)
    try { const d = await api(`/transactions/${res.id}/resend`, 'POST'); setRes({ ...res, ...d }); setCode('') } catch (x) { setOtpErr(x.message) }
    setSending(false)
  }
  if (error) return <p className="err">{error}</p>
  if (!data || !f || !model) return <p>Loading payments…</p>
  const dirty = Object.keys(f).some(k => String(f[k]) !== String(pick[k]))
  const field = ([k, t, hint]) => <label key={k}>{t}{k === 'amount' ? <input id="amount" type="number" min="0.01" max="50000" step="0.01" required value={f.amount} onChange={on('amount')} />
    : <select id={k} value={f[k]} onChange={on(k)}>{k === 'hour' ? [...Array(24)].map((_, h) => <option key={h} value={h}>{String(h).padStart(2, '0')}:00</option>) : data.options[k].map(o => <option key={o} value={o}>{k === 'ProductCD' ? 'Code ' + o : nice(o)}</option>)}</select>}<small>{hint}</small></label>
  const [Icon, title, text] = res ? VERDICT[res.action] : []
  return <>
    <div className="head"><div><h1>Check a payment</h1><p>Choose a payment, change any detail if you want, then press the button to see if it looks safe.</p></div><button className="btn line" onClick={reload}><RefreshCw size={17} />Show other payments</button></div>
    <h2 className="step">1. Choose a payment</h2>
    <div className="samples" role="radiogroup" aria-label="Payments to choose from">{data.samples.map(s => <button key={s.id} role="radio" aria-checked={pick.id === s.id} onClick={() => choose(s)}><b>{money(s.amount)}</b><span>{nice(s.card4)} {s.card6 === 'missing' ? '' : s.card6}</span><span>{has(s.DeviceType) ? nice(s.DeviceType) : 'Device not given'}</span></button>)}</div>
    <p className="note">These are real payments. Three of the six are fraud. Can you guess which?</p>
    <div className="work">
      <form onSubmit={submit}>
        <h2 className="step">2. See or change the details</h2>
        {PARTS.map(([t, fs]) => <fieldset key={t}><legend>{t}</legend><div className="fields">{fs.map(field)}</div></fieldset>)}
        <p className="note">This card has {pick.past_payments} earlier {pick.past_payments === 1 ? 'payment' : 'payments'}. The model also uses that history and some hidden details, which are filled in for you.</p>
        {err && <p className="err" role="alert">{err}</p>}
        <div className="row"><button className="btn dark" disabled={busy}>{busy ? 'Checking…' : 'Is this payment safe?'}<ArrowRight size={18} /></button>{dirty && <button type="button" className="btn line" onClick={() => choose(pick)}><RotateCcw size={16} />Undo changes</button>}</div>
      </form>
      <section ref={out} className={'result ' + (res?.action || '')} aria-live="polite">
        <h2 className="step">3. The result</h2>
        {!res ? <div className="idle"><p>Press “Is this payment safe?” and the answer appears here. Risk goes from 0 (safe) to 100 (very risky).</p><Meter limits={model.limits} /></div> : <>
          <div className="verdict"><Icon size={46} aria-hidden="true" /><div><strong>{title}</strong><p>{text}</p></div></div>
          <p className="big">{risk(res.score, res.action)}<small>out of 100 risk{res.latency_ms != null && ` · scored in ${res.latency_ms} ms`}</small></p><Meter score={res.score} action={res.action} limits={model.limits} />
          {res.status === 'waiting for OTP' && <form className="otp" onSubmit={verify}><p>{res.otp_sent ? <>We sent a 6-digit OTP to <b>{res.otp_email}</b>. Type it here within 5 minutes. If you cannot see it, look in Spam.</> : NOT_SENT[res.otp_problem]}</p>
            {res.otp_sent && <div className="row"><input id="otp" aria-label="6-digit OTP" inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" maxLength={6} required placeholder="6-digit OTP" value={code} onChange={e => setCode(e.target.value.replace(/\D/g, ''))} /><button className="btn light">Confirm</button></div>}
            {(res.otp_sent || ['login', 'network'].includes(res.otp_problem)) && <button type="button" className="again" disabled={sending} onClick={again}>{sending ? 'Sending…' : 'Send a new OTP'}</button>}
            {otpErr && <p className="err" role="alert">{otpErr}</p>}</form>}
          {res.status === 'approved after OTP' && <p className="status">OTP is correct. The payment goes through.</p>}
          {res.action === 'verify' && res.status === 'blocked' && <p className="status">The OTP was wrong or too late, so the payment is stopped.</p>}
          <h3>Why did it say this?</h3><Reasons list={res.reasons} input={res.input} />
          <p className="truth">{answer(res)}</p></>}
      </section>
    </div>
  </>
}
