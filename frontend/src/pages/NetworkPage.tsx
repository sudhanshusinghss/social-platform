import { useCallback, useEffect, useState } from 'react'
import { ApiError, api } from '../api/client'
import { connectRealtime } from '../api/realtime'
import { Navbar, type ActivePage } from '../components/Navbar'
import { useAuth } from '../context/useAuth'
import type { RealtimeEvent, UserPublic } from '../types'

interface NetworkPageProps {
  onNavigate: (page: ActivePage) => void
}

export function NetworkPage({ onNavigate }: NetworkPageProps) {
  const { user } = useAuth()
  const [followers, setFollowers] = useState<UserPublic[]>([])
  const [following, setFollowing] = useState<UserPublic[]>([])
  const [loading, setLoading] = useState(true)
  const [busyUserId, setBusyUserId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadConnections = useCallback(async (userId: number) => {
    try {
      const [followersList, followingList] = await Promise.all([
        api.getFollowers(userId),
        api.getFollowing(userId),
      ])
      setFollowers(followersList)
      setFollowing(followingList)
      setError(null)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load connections')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!user) return
    let cancelled = false

    Promise.all([api.getFollowers(user.id), api.getFollowing(user.id)])
      .then(([followersList, followingList]) => {
        if (cancelled) return
        setFollowers(followersList)
        setFollowing(followingList)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.message : 'Failed to load connections')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [user])

  useEffect(() => {
    if (!user) return
    const handleEvent = (event: RealtimeEvent) => {
      if (
        event.type === 'follow_updated' &&
        (event.follower_id === user.id || event.following_id === user.id)
      ) {
        void loadConnections(user.id)
      }
    }
    return connectRealtime({
      onEvent: handleEvent,
      onStatusChange: () => {},
    })
  }, [user, loadConnections])

  const handleFollow = async (person: UserPublic) => {
    if (!user) return
    setBusyUserId(person.id)
    setError(null)
    setFollowing((prev) =>
      prev.some((u) => u.id === person.id) ? prev : [person, ...prev],
    )
    try {
      await api.followUser(person.id)
      await loadConnections(user.id)
    } catch (err) {
      await loadConnections(user.id)
      setError(err instanceof ApiError ? err.message : 'Could not follow user')
    } finally {
      setBusyUserId(null)
    }
  }

  const handleUnfollow = async (targetUserId: number) => {
    if (!user) return
    setBusyUserId(targetUserId)
    setError(null)
    setFollowing((prev) => prev.filter((u) => u.id !== targetUserId))
    try {
      await api.unfollowUser(targetUserId)
      await loadConnections(user.id)
    } catch (err) {
      await loadConnections(user.id)
      setError(err instanceof ApiError ? err.message : 'Could not unfollow user')
    } finally {
      setBusyUserId(null)
    }
  }

  const followingIdSet = new Set(following.map((u) => u.id))

  return (
    <div className="home-shell">
      <Navbar activePage="people" onNavigate={onNavigate} />

      <main className="network-container">
        <div className="network-header">
          <div>
            <h1 className="network-title">Followers &amp; Following</h1>
            <p className="network-subtitle">
              View everyone following you and everyone you follow.
            </p>
          </div>

          <button
            type="button"
            className="home-post-btn"
            onClick={() => onNavigate('discover')}
          >
            Get New Friends
          </button>
        </div>

        {error && <p className="home-error">{error}</p>}

        <div className="network-lists-grid">
          <section className="home-card list-card">
            <div className="list-card-header">
              <h2 className="list-card-title">Followers</h2>
              <span className="list-count-badge">{followers.length}</span>
            </div>

            {loading ? (
              <p className="modal-muted">Loading followers…</p>
            ) : followers.length === 0 ? (
              <p className="modal-muted">No followers yet.</p>
            ) : (
              <div className="people-list">
                {followers.map((person) => {
                  const alreadyFollowing = followingIdSet.has(person.id)
                  return (
                    <div key={person.id} className="person-row">
                      <span className="person-name">{person.username}</span>
                      {alreadyFollowing ? (
                        <button
                          type="button"
                          className="unfollow-pill"
                          disabled={busyUserId === person.id}
                          onClick={() => void handleUnfollow(person.id)}
                        >
                          {busyUserId === person.id ? 'Updating…' : 'Unfollow'}
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="follow-pill"
                          disabled={busyUserId === person.id}
                          onClick={() => void handleFollow(person)}
                        >
                          Follow back
                        </button>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </section>

          <section className="home-card list-card">
            <div className="list-card-header">
              <h2 className="list-card-title">Following</h2>
              <span className="list-count-badge">{following.length}</span>
            </div>

            {loading ? (
              <p className="modal-muted">Loading following…</p>
            ) : following.length === 0 ? (
              <p className="modal-muted">
                You aren&apos;t following anyone yet. Click &ldquo;Get New Friends&rdquo; above!
              </p>
            ) : (
              <div className="people-list">
                {following.map((person) => (
                  <div key={person.id} className="person-row">
                    <span className="person-name">{person.username}</span>
                    <button
                      type="button"
                      className="unfollow-pill"
                      disabled={busyUserId === person.id}
                      onClick={() => void handleUnfollow(person.id)}
                    >
                      {busyUserId === person.id ? 'Updating…' : 'Unfollow'}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  )
}
