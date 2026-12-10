import { useAuth } from '../context/useAuth'

export type ActivePage = 'feed' | 'people' | 'discover'

interface NavbarProps {
  activePage: ActivePage
  onNavigate: (page: ActivePage) => void
}

export function Navbar({ activePage, onNavigate }: NavbarProps) {
  const { user, logout } = useAuth()

  return (
    <header className="home-navbar">
      <div className="home-navbar-inner">
        <div className="home-nav-left">
          <button
            type="button"
            className="home-brand-btn"
            onClick={() => onNavigate('feed')}
          >
            Pulse
          </button>

          <nav className="home-nav-links" aria-label="Main navigation">
            <button
              type="button"
              className={`nav-link-btn ${activePage === 'feed' ? 'active' : ''}`}
              onClick={() => onNavigate('feed')}
            >
              Home
            </button>
            <button
              type="button"
              className={`nav-link-btn ${
                activePage === 'people' || activePage === 'discover' ? 'active' : ''
              }`}
              onClick={() => onNavigate('people')}
            >
              Followers &amp; Following
            </button>
          </nav>
        </div>

        <div className="home-nav-right">
          {user && <span className="nav-username">{user.username}</span>}
          <button type="button" className="home-logout-btn" onClick={logout}>
            Log out
          </button>
        </div>
      </div>
    </header>
  )
}
