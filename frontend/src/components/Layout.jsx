import { useEffect, useState } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  BookOpenCheck,
  ChartNoAxesCombined,
  ChevronDown,
  CircleHelp,
  Clock3,
  Command,
  Download,
  Files,
  GitCompareArrows,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Moon,
  Play,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Sun,
  Upload,
  X,
} from 'lucide-react'
import { api, API_DOCS_URL } from '../services/api'
import { useAuth } from '../context/AuthContext'
import LawSyncLogo from './LawSyncLogo'

const groups = [
  {
    title: 'WORKSPACE',
    items: [
      ['/', 'Dashboard', LayoutDashboard],
      ['/documents', 'Documents', Files],
      ['/search', 'Search Cases', Search],
      ['/ask', 'Ask LAWSYNC', Sparkles],
    ],
  },
  {
    title: 'CASE INTELLIGENCE',
    items: [
      ['/similar', 'Similar Cases', GitCompareArrows],
      ['/issues', 'Issues & Arguments', ListChecks],
      ['/timeline', 'Timeline', Clock3],
      ['/compare', 'Compare Cases', BookOpenCheck],
    ],
  },
  {
    title: 'OPERATIONS',
    items: [
      ['/analytics', 'Analytics', ChartNoAxesCombined],
      ['/evaluation', 'Evaluation', Activity],
      ['/exports', 'Exports', Download],
      ['/settings', 'Settings', Settings2],
    ],
  },
]

const titleByPath = {
  '/': 'Dashboard',
  '/documents': 'Documents',
  '/search': 'Research search',
  '/ask': 'Ask LAWSYNC',
  '/similar': 'Similar cases',
  '/issues': 'Issues & arguments',
  '/timeline': 'Case timeline',
  '/compare': 'Compare cases',
  '/analytics': 'Analytics',
  '/evaluation': 'Evaluation',
  '/exports': 'Exports',
  '/settings': 'Settings',
  '/upload': 'Upload document',
}

export default function Layout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [commandOpen, setCommandOpen] = useState(false)
  const [commandQuery, setCommandQuery] = useState('')
  const [globalQuery, setGlobalQuery] = useState('')
  const [profileOpen, setProfileOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [failedDocs, setFailedDocs] = useState([])
  const [health, setHealth] = useState('checking')

  const { session, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const role = session.role
  const isDemo = session.demo
  const displayName = session.user?.name || (role ? `${role[0].toUpperCase()}${role.slice(1)} user` : 'Researcher')
  const displaySub = isDemo ? 'Live Demo Mode' : session.user?.email || (role ? `${role} session` : 'Authenticated')
  const initials = (displayName || 'LS')
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || '')
    .join('') || 'LS'

  useEffect(() => {
    api.health().then(() => setHealth('online')).catch(() => setHealth('offline'))
  }, [])

  useEffect(() => {
    const handler = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCommandOpen((v) => !v)
      }
      if (e.key === 'Escape') {
        setCommandOpen(false)
        setProfileOpen(false)
        setNotificationsOpen(false)
        setMobileOpen(false)
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  useEffect(() => {
    document.documentElement.dataset.theme = localStorage.getItem('lawsync-theme') || 'dark'
  }, [])

  const search = (e) => {
    e.preventDefault()
    const q = globalQuery.trim()
    if (q) navigate(`/search?q=${encodeURIComponent(q)}`)
  }

  const go = (path) => {
    navigate(path)
    setCommandOpen(false)
    setMobileOpen(false)
    setCommandQuery('')
  }

  const handleLogout = async () => {
    await logout()
    setProfileOpen(false)
    navigate('/login', { replace: true })
  }

  const filtered = groups
    .flatMap((g) => g.items)
    .filter((item) => item[1].toLowerCase().includes(commandQuery.toLowerCase()))

  const toggleTheme = () => {
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'
    document.documentElement.dataset.theme = next
    localStorage.setItem('lawsync-theme', next)
  }

  return (
    <div className="app-shell">
      {mobileOpen && (
        <button className="drawer-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />
      )}

      <aside className={`sidebar ${mobileOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <NavLink to="/" onClick={() => setMobileOpen(false)}>
            <LawSyncLogo size={36} subtitle="LEGAL INTELLIGENCE" />
          </NavLink>
          <button
            className="icon-button mobile-close"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <button className="workspace-switch" onClick={() => go('/')}>
          <span className="workspace-avatar">LS</span>
          <span className="workspace-copy">
            <b>LAWSYNC Workspace</b>
            <small>{isDemo ? 'Live Demo Corpus' : 'Supreme Court corpus'}</small>
          </span>
          <ChevronDown size={15} />
        </button>

        <nav className="side-navigation" aria-label="Primary navigation">
          {groups.map((group) => (
            <div className="nav-group" key={group.title}>
              <div className="nav-heading">{group.title}</div>
              {group.items.map(([to, label, Icon]) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) => `nav-link${isActive ? ' nav-active' : ''}`}
                >
                  <Icon size={17} strokeWidth={1.8} />
                  <span>{label}</span>
                  {to === '/ask' && <span className="nav-new">AI</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-lower">
          <NavLink className="sidebar-upload" to="/upload" onClick={() => setMobileOpen(false)}>
            <Upload size={16} /> Upload a judgment <span>+</span>
          </NavLink>

          <div className="connection-card">
            <span className={`connection-dot ${health}`} />
            <span>
              <b>
                {health === 'online'
                  ? 'Database connected'
                  : health === 'offline'
                  ? 'API unavailable'
                  : 'Connecting'}
              </b>
              <small>PostgreSQL · pgvector</small>
            </span>
            <Activity size={15} />
          </div>

          <button className="profile-trigger" onClick={() => setProfileOpen((v) => !v)}>
            <span className={`profile-avatar ${isDemo ? 'demo' : ''}`}>{initials}</span>
            <span className="profile-info">
              <b>{displayName}</b>
              <small>{displaySub}</small>
            </span>
            <ChevronDown size={15} />
          </button>

          {profileOpen && (
            <div className="profile-popover">
              <div className="popover-title">
                <b>{displayName}</b>
                <small>{isDemo ? 'Exploring live demo workspace' : `Signed in · ${role}`}</small>
              </div>
              <button className="popover-action" onClick={handleLogout}>
                <LogOut size={15} /> {isDemo ? 'Exit Demo & Sign In' : 'Sign out'}
              </button>
            </div>
          )}
        </div>
      </aside>

      <main className="main-shell">
        {isDemo && (
          <div className="demo-banner" role="status">
            <div className="demo-banner-copy">
              <span className="demo-badge"><Play size={11} fill="currentColor" /> LIVE DEMO</span>
              <span>Exploring LAWSYNC with live sample corpus data. No sign-up required.</span>
            </div>
            <button className="demo-banner-cta" onClick={handleLogout}>
              Sign in / Create account
            </button>
          </div>
        )}

        <header className="topbar">
          <div className="topbar-leading">
            <button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMobileOpen(true)}>
              <Menu size={20} />
            </button>
            <div className="breadcrumb">
              <span>LAWSYNC</span>
              <span className="breadcrumb-separator">/</span>
              <b>{titleByPath[location.pathname] || 'Document view'}</b>
            </div>
          </div>

          <form className="global-search" onSubmit={search}>
            <Search size={17} />
            <input
              aria-label="Search documents and cases"
              placeholder="Search documents, cases, provisions…"
              value={globalQuery}
              onChange={(e) => setGlobalQuery(e.target.value)}
            />
            <button type="button" className="shortcut" onClick={() => setCommandOpen(true)}>
              <Command size={11} /> K
            </button>
          </form>

          <div className="topbar-actions">
            <button
              className="icon-button theme-toggle"
              aria-label="Toggle color theme"
              title="Toggle theme"
              onClick={toggleTheme}
            >
              <Sun className="theme-sun" size={17} />
              <Moon className="theme-moon" size={17} />
            </button>

            <div className="popover-anchor">
              <button
                className="icon-button notification-button"
                aria-label={`Notifications${failedDocs.length ? `, ${failedDocs.length} failed documents` : ''}`}
                onClick={() =>
                  setNotificationsOpen((open) => {
                    const next = !open
                    if (next) {
                      api.listDocuments({ page_size: 100, status: 'failed' }).then(setFailedDocs).catch(() => {})
                    }
                    return next
                  })
                }
              >
                <Bell size={17} />
                {failedDocs.length > 0 && <i>{failedDocs.length}</i>}
              </button>
              {notificationsOpen && (
                <div className="notification-popover">
                  <div className="popover-title">
                    <b>Processing alerts</b>
                    <small>{failedDocs.length} failed documents</small>
                  </div>
                  {failedDocs.length ? (
                    failedDocs.slice(0, 5).map((doc) => (
                      <button className="notification-item" key={doc.id} onClick={() => go(`/documents/${doc.id}`)}>
                        <span className="status-mark" />
                        <span>
                          <b>{doc.title || doc.filename}</b>
                          <small>{doc.error_message || 'Processing failed'}</small>
                        </span>
                      </button>
                    ))
                  ) : (
                    <div className="popover-empty">No failed processing jobs.</div>
                  )}
                </div>
              )}
            </div>

            <button className="avatar-button" aria-label="Open profile" onClick={() => setProfileOpen((v) => !v)}>
              {initials}
            </button>

            <NavLink className="topbar-upload" to="/upload">
              <Upload size={15} />
              <span>Upload</span>
            </NavLink>
          </div>
        </header>

        <div className="page-stage">
          {children}
          <footer className="app-footer">
            <span>LAWSYNC · AI Legal Intelligence Platform</span>
            <span>
              <ShieldCheck size={13} /> Document-grounded research · Not legal advice
            </span>
            <a href={API_DOCS_URL} target="_blank" rel="noreferrer">
              <CircleHelp size={13} /> API reference
            </a>
          </footer>
        </div>
      </main>

      {commandOpen && (
        <div
          className="command-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setCommandOpen(false)
          }}
        >
          <section className="command-dialog" role="dialog" aria-modal="true" aria-label="Quick navigation">
            <div className="command-input-wrap">
              <Search size={18} />
              <input
                autoFocus
                value={commandQuery}
                onChange={(e) => setCommandQuery(e.target.value)}
                placeholder="Search pages and actions…"
              />
              <kbd>ESC</kbd>
            </div>
            <div className="command-list">
              {filtered.map(([to, label, Icon]) => (
                <button key={to} onClick={() => go(to)}>
                  <Icon size={17} />
                  <span>{label}</span>
                  <span className="command-open">Open</span>
                </button>
              ))}
              {!filtered.length && <div className="popover-empty">No matching pages.</div>}
            </div>
            <div className="command-hint">
              <span><kbd>↵</kbd> Open destination</span>
              <span><kbd>⌘ K</kbd> Toggle quick search</span>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
