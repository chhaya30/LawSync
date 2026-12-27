import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../services/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState({ authenticated: false, role: null, demo: false, user: null })
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      const data = await api.me()
      setSession({
        authenticated: Boolean(data?.authenticated),
        role: data?.role || null,
        demo: Boolean(data?.demo),
        user: data?.user || null,
      })
      return data
    } catch {
      const fallback = { authenticated: false, role: null, demo: false, user: null }
      setSession(fallback)
      return fallback
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  const login = useCallback(async (identifier, password) => {
    const data = await api.login(identifier, password)
    setSession({
      authenticated: true,
      role: data.role || null,
      demo: false,
      user: data.user || { name: data.username || identifier, role: data.role },
    })
    return data
  }, [])

  const signup = useCallback(async (name, email, password) => {
    const data = await api.signup(name, email, password)
    setSession({
      authenticated: true,
      role: data.role || 'evaluator',
      demo: false,
      user: data.user || { name, email, role: data.role || 'evaluator' },
    })
    return data
  }, [])

  const startDemo = useCallback(async () => {
    const data = await api.startDemo()
    setSession({
      authenticated: true,
      role: 'demo',
      demo: true,
      user: data.user || { name: 'Live Demo Guest', email: 'demo@lawsync.ai', role: 'demo' },
    })
    return data
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } catch {
      // clear local state even if network hiccups
    }
    setSession({ authenticated: false, role: null, demo: false, user: null })
  }, [])

  return (
    <AuthContext.Provider value={{ session, loading, login, signup, startDemo, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
