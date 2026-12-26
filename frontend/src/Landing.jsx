import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, ArrowUpRight, Ban, CheckCircle2, ChevronDown, KeyRound, Menu, X } from 'lucide-react'
import River from './River'
import { HIGH, LOW, money, num, pct, risk, useAuth, useLoad } from './lib'

export const Brand = () => <Link to="/" className="brand"><img src="/icon.svg" alt="" />FraudLens</Link>
const LINKS = [['#home', 'Home'], ['#how', 'How it works'], ['#results', 'Results'], ['#data', 'Data and limits']]
const NAMES = { xgboost_extended: 'XGBoost, 66 inputs', xgboost: 'XGBoost, 15 inputs', logistic_regression: 'Logistic Regression, 15 inputs', random_forest: 'Random Forest, 15 inputs' }
const STEPS = [
  ['A payment arrives', 'Amount, card type, email domains, device and hour come in with the request.'],
  ['Its history is added', 'The card’s earlier payments give context: how often it is used, its usual amount and the time since the last payment.'],
  ['The model scores it', 'XGBoost combines 66 inputs into one risk score from 0 to 100, and shows what made it high or low.'],
  ['The score picks the route', 'Low scores pass, middle scores need an OTP and high scores are blocked and sent to an admin.'],
]

export default function Landing() {
  const { user } = useAuth(), [stream, setStream] = useState(null), [open, setOpen] = useState(false), [now, setNow] = useState(null)
  const { data: m, error } = useLoad('/model')
  useEffect(() => { fetch('/stream.json').then(r => r.json()).then(setStream).catch(() => {}) }, [])
  const river = useMemo(() => stream && m && { ...stream, limits: m.limits }, [stream, m])
  const best = m?.models[0], [ap, ve, bl] = m?.bands || [], app = user ? '/app' : '/register'
  const stopped = m && (ve.frauds + bl.frauds) / m.test_frauds
  return <>
    <header className="nav"><div className="pill">
      <Brand />
      <nav className={open ? 'open' : ''} onClick={() => setOpen(false)}>{LINKS.map(([h, t]) => <a key={h} href={h}>{t}</a>)}</nav>
      <div className="acts">{user ? null : <Link to="/login">Log in</Link>}<Link className="btn light small" to={app}>{user ? 'Open app' : 'Get started'}<ArrowUpRight size={16} /></Link>
        <button className="burger" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</button></div>
    </div></header>

    <main>
      <section className="hero" id="home">
        {stream && m && <River data={river} onPass={setNow} />}
        <div className="wrap top">
          <h1>Every payment gets a risk score before it goes through</h1>
          <div><p>A machine learning model reads each transaction and decides whether to approve it, ask for an OTP or block it.</p>
            <div className="row"><Link className="btn light" to={app}>Check a payment<ArrowRight size={18} /></Link><a className="btn line" href="#how">See how it works</a></div></div>
        </div>
        {now && <p className={'now k' + now.k}><span>{money(now.amt)}</span><b>{risk(now.s, ['approve', 'verify', 'block'][now.k])}</b><span>{['Approved', 'OTP needed', 'Blocked'][now.k]}</span></p>}
        {m && <div className="lanes" aria-hidden="true">
          <span className="a">Approved<b>{pct(ap.transactions / m.test_rows)}</b></span><span className="v">Asked for OTP<b>{pct(ve.transactions / m.test_rows)}</b></span><span className="b">Blocked<b>{pct(bl.transactions / m.test_rows)}</b></span></div>}
        <div className="strip wrap"><span>Each dot is a real test payment. The number under the gate is its risk out of 100.</span><a href="#how">Scroll to explore<ChevronDown size={18} /></a></div>
      </section>

      <section className="paper" id="how"><div className="wrap">
        <h2>From payment to decision in four steps</h2>
        <ol className="steps">{STEPS.map(([t, d]) => <li key={t}><h3>{t}</h3><p>{d}</p></li>)}</ol>
        {m && <div className="routes">
          {[[ap, CheckCircle2, 'approve', 'Approve', `Risk below ${LOW} out of 100`, 'The payment goes through with no extra step.'],
            [ve, KeyRound, 'verify', 'Verify by OTP', `Risk ${LOW} to ${HIGH - 1}`, 'The payer must type the OTP sent to their email.'],
            [bl, Ban, 'block', 'Block', `Risk ${HIGH} or more`, 'The payment stops and an admin gets an alert.']].map(([b, I, k, t, s, d]) =>
            <article key={k} className={k}><I size={26} /><h3>{t}</h3><strong>{s}</strong><p>{d}</p><p className="fact">{b.frauds < b.transactions / 2 ? `1 in ${Math.round(b.transactions / b.frauds)} was fraud` : `${Math.round(b.frauds / b.transactions * 100)} in 100 were fraud`} in testing</p></article>)}
        </div>}
      </div></section>

      <section className="deep" id="results"><div className="wrap">
        {m ? <>
          <div className="find"><h2>{Math.round(stopped * 100)} of every 100 frauds are blocked or sent for an OTP</h2>
            <p>Measured on the newest {num(m.test_rows)} payments in the dataset, which the model never saw in training. {num(m.test_frauds)} of them were fraud.</p></div>
          <div className="split" role="img" aria-label="Where the frauds in the test data went">{[[bl, 'block', 'Blocked'], [ve, 'verify', 'Sent for OTP'], [ap, 'approve', 'Missed']].map(([b, k, t]) =>
            <div key={k} className={k} style={{ flexGrow: b.frauds }}><b>{Math.round(b.frauds / m.test_frauds * 100)}%</b>{t}<small>{num(b.frauds)} frauds</small></div>)}</div>
          <div className="two">
            <div><h3>How the models compare</h3><p>PR-AUC, which suits data where fraud is rare. Random guessing scores {(m.test_frauds / m.test_rows).toFixed(3)}.</p>
              <div className="bars">{m.models.map(x => <div key={x.model}><span>{NAMES[x.model]}</span><div><i style={{ width: x.pr_auc / .5 * 100 + '%' }} /></div><b>{x.pr_auc.toFixed(3)}</b></div>)}</div></div>
            <div><h3>The chosen model at its best F1 setting</h3>
              <dl>{[['Precision', pct(best.precision), 'of flagged payments were fraud'], ['Recall', pct(best.recall), 'of frauds were flagged'], ['ROC-AUC', best.roc_auc.toFixed(3), 'chance a fraud outscores a genuine payment'], ['Accuracy', pct(best.accuracy, 2), `but calling everything genuine gives ${pct(1 - m.test_frauds / m.test_rows, 2)}`]].map(([k, v, d]) => <div key={k}><dt>{k}</dt><dd>{v}<small>{d}</small></dd></div>)}</dl></div>
          </div></> : <p>{error || 'Loading results…'}</p>}
      </div></section>

      <section className="paper" id="data"><div className="wrap cols">
        <div><h2>Real data, stated limits</h2><p>The model is trained on the IEEE-CIS Fraud Detection dataset: 590,540 real online card payments provided by Vesta, of which 3.5% are fraud. Older payments were used for training and the newest fifth for testing.</p>
          <Link className="btn dark" to={app}>Try it on a real sample<ArrowRight size={18} /></Link></div>
        <ul>{[['It is a college project', 'It is not connected to a bank or UPI, and no money moves.'], ['Some inputs are masked', 'The dataset hides what certain columns mean. They come from the sample payment and cannot be typed in.'], ['It misses some fraud', 'About a third of the frauds in testing scored low enough to be approved.'], ['It stops some genuine payments', 'About a third of blocked payments in testing were genuine, so an admin reviews each block.']].map(([t, d]) => <li key={t}><h3>{t}</h3><p>{d}</p></li>)}</ul>
      </div></section>
    </main>
    <footer><div className="wrap"><Brand /><p>Fraud detection in digital payment systems using machine learning. College project.</p><nav>{LINKS.slice(1).map(([h, t]) => <a key={h} href={h}>{t}</a>)}<Link to="/login">Log in</Link></nav></div></footer>
  </>
}
