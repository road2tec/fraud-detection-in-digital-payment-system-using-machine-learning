import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useNavigate } from 'react-router-dom'
import { BellRing, History as Clock, LayoutDashboard, LogOut, ScanSearch } from 'lucide-react'
import '@fontsource-variable/plus-jakarta-sans'
import '@fontsource/cormorant-garamond/600.css'
import '@fontsource/cormorant-garamond/500-italic.css'
import './style.css'
import { api, AuthProvider, useAuth } from './lib'
import Landing, { Brand } from './Landing'
import AuthPage from './AuthPage'
import Check from './Check'
import { Alerts, Dashboard, History } from './Admin'

function Shell() {
  const { user, setUser } = useAuth(), go = useNavigate()
  if (user === undefined) return <p className="boot">Loading…</p>
  if (!user) return <Navigate to="/login" replace />
  const links = [['/app', ScanSearch, 'Check a payment'], ['/app/history', Clock, 'My checks'], ...(user.role === 'admin' ? [['/app/dashboard', LayoutDashboard, 'Dashboard'], ['/app/alerts', BellRing, 'Alerts']] : [])]
  const out = async () => { await api('/logout', 'POST').catch(() => {}); go('/'); setUser(null) }
  return <div className="shell"><aside><Brand /><nav>{links.map(([to, I, t]) => <NavLink key={to} to={to} end><I size={19} /><span>{t}</span></NavLink>)}</nav>
    <div className="who"><span><b>{user.name}</b><small>{user.email}</small></span><button aria-label="Log out" title="Log out" onClick={out}><LogOut size={19} /></button></div></aside><main><Outlet /></main></div>
}
const AdminOnly = () => useAuth().user.role === 'admin' ? <Outlet /> : <Navigate to="/app" replace />
const Lost = () => <main className="boot"><h1>Page not found</h1><Link className="btn dark" to="/">Go to the home page</Link></main>

createRoot(document.getElementById('root')).render(<BrowserRouter><AuthProvider><Routes>
  <Route path="/" element={<Landing />} /><Route path="/login" element={<AuthPage key="l" mode="login" />} /><Route path="/register" element={<AuthPage key="r" mode="register" />} />
  <Route path="/app" element={<Shell />}><Route index element={<Check />} /><Route path="history" element={<History />} /><Route element={<AdminOnly />}><Route path="dashboard" element={<Dashboard />} /><Route path="alerts" element={<Alerts />} /></Route></Route>
  <Route path="*" element={<Lost />} /></Routes></AuthProvider></BrowserRouter>)
