import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  Eye,
  EyeOff,
  GitCompareArrows,
  Lock,
  Mail,
  Play,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react'
import { api } from '../services/api'
import { useAuth } from '../context/AuthContext'
import LawSyncLogo from '../components/LawSyncLogo'
import LegalConstellation3D from '../components/LegalConstellation3D'

const FEATURES = [
  {
    icon: Sparkles,
    title: 'Citation-Locked Legal RAG',
    desc: 'Every AI answer anchors directly to verified judgment pages and statutory sections.',
  },
  {
    icon: BookOpenCheck,
    title: 'Hybrid Semantic Retrieval',
    desc: 'Combines BM25 keyword precision with pgvector embeddings and cross-encoder reranking.',
  },
  {
    icon: GitCompareArrows,
    title: 'Case Comparison & Timelines',
    desc: 'Compare holdings, extract legal issues, and map dated events side by side.',
  },
]

export default function AuthPage({ defaultMode = 'signin' }) {
  const [mode, setMode] = useState(defaultMode)
  const [name, setName] = useState('')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [demoBusy, setDemoBusy] = useState(false)
  const [error, setError] = useState('')
  const [health, setHealth] = useState('checking')

  const { session, login, signup, startDemo } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const redirectTo = location.state?.from?.pathname || '/'

  useEffect(() => {
    api.health().then(() => setHealth('online')).catch(() => setHealth('offline'))
  }, [])

  useEffect(() => {
    if (session.authenticated) {
      navigate(redirectTo, { replace: true })
    }
  }, [session.authenticated, navigate, redirectTo])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'signup') {
        await signup(name.trim(), identifier.trim(), password)
      } else {
        await login(identifier.trim() || 'user', password)
      }
      navigate(redirectTo, { replace: true })
    } catch (err) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setBusy(false)
    }
  }

  const handleDemo = async () => {
    setError('')
    setDemoBusy(true)
    try {
      await startDemo()
      navigate('/', { replace: true })
    } catch (err) {
      setError(err.message || 'Unable to start live demo.')
    } finally {
      setDemoBusy(false)
    }
  }

  const switchMode = (next) => {
    setMode(next)
    setError('')
  }

  return (
    <div className="auth-shell">
      <LegalConstellation3D className="auth-canvas" intensity={1.05} />
      <div className="auth-vignette" aria-hidden="true" />

      <header className="auth-topbar">
        <LawSyncLogo size={36} subtitle="AI LEGAL INTELLIGENCE" />
        <div className="auth-topbar-right">
          <span className={`auth-health ${health}`}>
            <i />
            {health === 'online' ? 'API Online' : health === 'offline' ? 'API Offline' : 'Connecting…'}
          </span>
          <button
            type="button"
            className="auth-demo-pill"
            onClick={handleDemo}
            disabled={demoBusy || busy}
          >
            <Play size={13} fill="currentColor" />
            {demoBusy ? 'Launching…' : 'Try Live Demo'}
          </button>
        </div>
      </header>

      <main className="auth-grid">
        <section className="auth-hero">
          <span className="auth-eyebrow">
            <Sparkles size={13} /> NEXT-GENERATION LEGAL RESEARCH
          </span>
          <h1>
            Synchronized<br />
            <span className="auth-gradient-text">Legal Intelligence.</span>
          </h1>
          <p className="auth-lead">
            Ingest Supreme Court judgments, retrieve exact provisions with hybrid vector search,
            and generate citation-grounded briefs — all inside one unified workspace.
          </p>

          <div className="auth-cta-row">
            <button
              type="button"
              className="button-demo-primary"
              onClick={handleDemo}
              disabled={demoBusy || busy}
            >
              <Play size={16} fill="currentColor" />
              <span>{demoBusy ? 'Opening Live Demo…' : 'Try Live Demo'}</span>
              <ArrowRight size={16} />
            </button>
            <span className="auth-demo-caption">
              <CheckCircle2 size={14} /> Instant access · No sign-up required · Live corpus
            </span>
          </div>

          <div className="auth-feature-list">
            {FEATURES.map(({ icon: Icon, title, desc }) => (
              <div className="auth-feature-item" key={title}>
                <span className="auth-feature-icon"><Icon size={17} /></span>
                <div>
                  <b>{title}</b>
                  <small>{desc}</small>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="auth-card-wrap" aria-label="Authentication">
          <div className="auth-card">
            <div className="auth-tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'signin'}
                className={mode === 'signin' ? 'active' : ''}
                onClick={() => switchMode('signin')}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'signup'}
                className={mode === 'signup' ? 'active' : ''}
                onClick={() => switchMode('signup')}
              >
                Create Account
              </button>
            </div>

            <div className="auth-card-head">
              <h2>{mode === 'signin' ? 'Welcome back' : 'Start with LAWSYNC'}</h2>
              <p>
                {mode === 'signin'
                  ? 'Sign in with your account email or admin workspace credentials.'
                  : 'Create a free researcher account to unlock the full workspace.'}
              </p>
            </div>

            <form className="auth-form" onSubmit={handleSubmit}>
              {mode === 'signup' && (
                <label className="auth-field">
                  <span>Full name</span>
                  <div className="auth-input-wrap">
                    <User size={16} />
                    <input
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Aarav Mehta"
                      autoComplete="name"
                      required
                    />
                  </div>
                </label>
              )}

              <label className="auth-field">
                <span>{mode === 'signin' ? 'Email or username' : 'Work email'}</span>
                <div className="auth-input-wrap">
                  <Mail size={16} />
                  <input
                    type={mode === 'signup' ? 'email' : 'text'}
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={mode === 'signin' ? 'you@firm.com or admin' : 'you@firm.com'}
                    autoComplete={mode === 'signup' ? 'email' : 'username'}
                    required={mode === 'signup'}
                  />
                </div>
              </label>

              <label className="auth-field">
                <span>{mode === 'signin' ? 'Password or access key' : 'Password (min 6 chars)'}</span>
                <div className="auth-input-wrap">
                  <Lock size={16} />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                    required
                  />
                  <button
                    type="button"
                    className="auth-eye"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPassword((v) => !v)}
                  >
                    {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
              </label>

              {error && (
                <div className="auth-error" role="alert">
                  {error}
                </div>
              )}

              <button type="submit" className="auth-submit" disabled={busy || demoBusy || !password}>
                {busy
                  ? mode === 'signup'
                    ? 'Creating account…'
                    : 'Signing in…'
                  : mode === 'signup'
                  ? 'Create Account'
                  : 'Sign In'}
                <ArrowRight size={15} />
              </button>
            </form>

            <div className="auth-divider"><span>OR</span></div>

            <button
              type="button"
              className="auth-demo-secondary"
              onClick={handleDemo}
              disabled={demoBusy || busy}
            >
              <Play size={14} fill="currentColor" />
              {demoBusy ? 'Opening Live Demo…' : 'Explore Live Demo without signing in'}
            </button>

            <div className="auth-card-foot">
              <ShieldCheck size={14} />
              <span>Protected with HttpOnly signed sessions · Not legal advice</span>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}
