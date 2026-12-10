import { useEffect, useState } from 'react'
import { ApiError, api } from '../api/client'
import { connectRealtime } from '../api/realtime'
import { Navbar, type ActivePage } from '../components/Navbar'
import { useAuth } from '../context/useAuth'
import type { RealtimeEvent, UserProfileStats } from '../types'

interface DiscoverFriendsPageProps {
  onNavigate: (page: ActivePage) => void
}

export function DiscoverFriendsPage({ onNavigate }: DiscoverFriendsPageProps) {
  const { user } = useAuth()
  const [users, setUsers] = useState<UserProfileStats[]>([])
  const [loading, setLoading] = useState(true)
  const [busyUserId, setBusyUserId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    api
      .listUsers({ excludeConnected: true })
      .then((list) => {
        if (cancelled) return
        setUsers(list)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.message : 'Failed to load new friends')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [user?.id])

  useEffect(() => {
    if (!user) return
    const handleEvent = (event: RealtimeEvent) => {
      if (
        event.type === 'follow_updated' &&
        (event.follower_id === user.id || event.following_id === user.id)
      ) {
        api
          .listUsers({ excludeConnected: true })
          .then((list) => setUsers(list))
          .catch(() => {})
      }
    }
    return connectRealtime({
      onEvent: handleEvent,
      onStatusChange: () => {},
    })
  }, [user])

  const handleFollow = async (targetUserId: number) => {
    setBusyUserId(targetUserId)
    setError(null)
    try {
      await api.followUser(targetUserId)
      setUsers((prev) => prev.filter((u) => u.id !== targetUserId))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not follow user')
    } finally {
      setBusyUserId(null)
    }
  }

  return (
    <div className="home-shell">
      <Navbar activePage="discover" onNavigate={onNavigate} />

      <main className="network-container">
        <div className="network-header">
          <div>
            <h1 className="network-title">Get New Friends</h1>
            <p className="network-subtitle">
              Users who are not in your followers or following lists yet.
            </p>
          </div>

          <button
            type="button"
            className="home-logout-btn"
            onClick={() => onNavigate('people')}
          >
            ← Back to Followers &amp; Following
          </button>
        </div>

        {error && <p className="home-error">{error}</p>}

        <section className="home-card list-card">
          <div className="list-card-header">
            <h2 className="list-card-title">People to Follow</h2>
            <span className="list-count-badge">{users.length}</span>
          </div>

          {loading ? (
            <p className="modal-muted">Loading users…</p>
          ) : users.length === 0 ? (
            <p className="modal-muted">
              No new users right now — everyone is already in your followers or following lists!
            </p>
          ) : (
            <div className="people-list">
              {users.map((person) => (
                <div key={person.id} className="person-row">
                  <div className="person-info">
                    <span className="person-name">{person.username}</span>
                    <span className="person-meta">
                      {person.followers_count} followers · {person.following_count} following
                    </span>
                  </div>
                  <button
                    type="button"
                    className="follow-pill"
                    disabled={busyUserId === person.id}
                    onClick={() => void handleFollow(person.id)}
                  >
                    {busyUserId === person.id ? 'Following…' : 'Follow'}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}
