import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import Layout from './components/Layout'
import AuthPage from './pages/AuthPage'
import Dashboard from './pages/Dashboard'
import Upload from './pages/Upload'
import DocumentViewer from './pages/DocumentViewer'
import Documents from './pages/Documents'
import Search from './pages/Search'
import Ask from './pages/Ask'
import Compare from './pages/Compare'
import Analytics from './pages/Analytics'
import Evaluation from './pages/Evaluation'
import CaseIntelligence from './pages/CaseIntelligence'
import Exports from './pages/Exports'
import Settings from './pages/Settings'
import LawSyncLogo from './components/LawSyncLogo'

function ProtectedWorkspace({ children }) {
  const { session, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="auth-boot-screen">
        <LawSyncLogo size={42} subtitle="INITIALIZING WORKSPACE" />
        <div className="auth-boot-spinner" />
      </div>
    )
  }

  if (!session.authenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  return <Layout>{children}</Layout>
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<AuthPage defaultMode="signin" />} />
          <Route path="/signup" element={<AuthPage defaultMode="signup" />} />
          <Route path="/" element={<ProtectedWorkspace><Dashboard /></ProtectedWorkspace>} />
          <Route path="/documents" element={<ProtectedWorkspace><Documents /></ProtectedWorkspace>} />
          <Route path="/documents/:id" element={<ProtectedWorkspace><DocumentViewer /></ProtectedWorkspace>} />
          <Route path="/search" element={<ProtectedWorkspace><Search /></ProtectedWorkspace>} />
          <Route path="/ask" element={<ProtectedWorkspace><Ask /></ProtectedWorkspace>} />
          <Route path="/similar" element={<ProtectedWorkspace><CaseIntelligence kind="similar" /></ProtectedWorkspace>} />
          <Route path="/issues" element={<ProtectedWorkspace><CaseIntelligence kind="issues" /></ProtectedWorkspace>} />
          <Route path="/timeline" element={<ProtectedWorkspace><CaseIntelligence kind="timeline" /></ProtectedWorkspace>} />
          <Route path="/compare" element={<ProtectedWorkspace><Compare /></ProtectedWorkspace>} />
          <Route path="/analytics" element={<ProtectedWorkspace><Analytics /></ProtectedWorkspace>} />
          <Route path="/evaluation" element={<ProtectedWorkspace><Evaluation /></ProtectedWorkspace>} />
          <Route path="/exports" element={<ProtectedWorkspace><Exports /></ProtectedWorkspace>} />
          <Route path="/settings" element={<ProtectedWorkspace><Settings /></ProtectedWorkspace>} />
          <Route path="/upload" element={<ProtectedWorkspace><Upload /></ProtectedWorkspace>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
