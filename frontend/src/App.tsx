import { useState } from 'react'
import type { ActivePage } from './components/Navbar'
import { AuthProvider } from './context/AuthContext'
import { useAuth } from './context/useAuth'
import { DiscoverFriendsPage } from './pages/DiscoverFriendsPage'
import { FeedPage } from './pages/FeedPage'
import { LoginPage } from './pages/LoginPage'
import { NetworkPage } from './pages/NetworkPage'

function AppGate() {
  const { user, loading } = useAuth()
  const [activePage, setActivePage] = useState<ActivePage>('feed')

  if (loading) {
    return (
      <div className="app-loading">
        <span>Loading Pulse…</span>
      </div>
    )
  }

  if (!user) {
    return <LoginPage />
  }

  if (activePage === 'discover') {
    return <DiscoverFriendsPage onNavigate={setActivePage} />
  }

  return activePage === 'people' ? (
    <NetworkPage onNavigate={setActivePage} />
  ) : (
    <FeedPage onNavigate={setActivePage} />
  )
}

export function App() {
  return (
    <AuthProvider>
      <AppGate />
    </AuthProvider>
  )
}

export default App
