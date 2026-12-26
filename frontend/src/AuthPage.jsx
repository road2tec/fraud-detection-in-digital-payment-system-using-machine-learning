import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ArrowRight, Eye, EyeOff } from 'lucide-react'
import { Brand } from './Landing'
import { api, useAuth } from './lib'

export default function AuthPage({ mode }) {
  const reg = mode === 'register', { user, setUser } = useAuth(), go = useNavigate()
  const [f, set] = useState({ name: '', email: '', password: '' }), [err, setErr] = useState(''), [busy, setBusy] = useState(false), [show, setShow] = useState(false)
  if (user) return <Navigate to={user.role === 'admin' ? '/app/dashboard' : '/app'} replace />
  const on = k => e => set({ ...f, [k]: e.target.value })
  const submit = async e => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { const u = await api(reg ? '/register' : '/login', 'POST', reg ? f : { email: f.email, password: f.password }); setUser(u); go(u.role === 'admin' ? '/app/dashboard' : '/app') }
    catch (x) { setErr(x.message); setBusy(false) }
  }
  return <main className="auth">
    <aside><Brand /><div><h1>{reg ? 'See what the model sees' : 'Welcome back'}</h1><p>Pick a real payment, change its amount, device or email, and watch the risk score respond.</p></div>
      <svg viewBox="0 0 500 220" preserveAspectRatio="none" aria-hidden="true">{[0, 1, 2, 3, 4, 5].map(i => <path key={i} d={`M0 ${60 + i * 16}C140 ${10 + i * 20} 220 ${170 - i * 6} 310 ${110 + i * 3}S430 ${40 + i * 9} 500 ${30 + i * 12}`} />)}<path className="hot" d="M0 120C140 70 220 150 310 122S430 180 500 200" /></svg></aside>
    <form onSubmit={submit}>
      <h2>{reg ? 'Create your account' : 'Log in'}</h2>
      {reg && <label>Name<input id="name" required minLength={2} maxLength={60} autoComplete="name" value={f.name} onChange={on('name')} /></label>}
      <label>Email<input id="email" type="email" required autoComplete="email" value={f.email} onChange={on('email')} /></label>
      <label>Password<span className="pw"><input id="password" type={show ? 'text' : 'password'} required minLength={reg ? 8 : 1} maxLength={72} autoComplete={reg ? 'new-password' : 'current-password'} value={f.password} onChange={on('password')} />
        <button type="button" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow(!show)}>{show ? <EyeOff size={19} /> : <Eye size={19} />}</button></span>{reg && <small>At least 8 characters</small>}</label>
      {err && <p className="err" role="alert">{err}</p>}
      <button className="btn dark" disabled={busy}>{busy ? 'Please wait…' : reg ? 'Create account' : 'Log in'}<ArrowRight size={18} /></button>
      <p>{reg ? <>Already registered? <Link to="/login">Log in</Link></> : <>New here? <Link to="/register">Create an account</Link></>}</p>
    </form>
  </main>
}
