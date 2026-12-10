import { useEffect, useState } from 'react'
import { ApiError, api } from '../api/client'
import type { UserProfileStats, UserPublic } from '../types'

interface UserProfileModalProps {
  userId: number
  currentUserId: number | null
  onClose: () => void
  onSelectUser: (userId: number) => void
  onToggleFollow: (userId: number, currentlyFollowing: boolean) => Promise<void>
}

export function UserProfileModal({
  userId,
  currentUserId,
  onClose,
  onSelectUser,
  onToggleFollow,
}: UserProfileModalProps) {
  const [profile, setProfile] = useState<UserProfileStats | null>(null)
  const [activeTab, setActiveTab] = useState<'followers' | 'following'>('followers')
  const [followers, setFollowers] = useState<UserPublic[]>([])
  const [following, setFollowing] = useState<UserPublic[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    Promise.all([
      api.getUserProfile(userId),
      api.getFollowers(userId),
      api.getFollowing(userId),
    ])
      .then(([prof, followersList, followingList]) => {
        if (cancelled) return
        setProfile(prof)
        setFollowers(followersList)
        setFollowing(followingList)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.message : 'Failed to load profile')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [userId])

  const handleFollowClick = async () => {
    if (!profile) return
    const nextFollowing = !profile.is_following
    await onToggleFollow(profile.id, profile.is_following)
    const [updatedProfile, updatedFollowers] = await Promise.all([
      api.getUserProfile(profile.id),
      api.getFollowers(profile.id),
    ])
    setProfile({ ...updatedProfile, is_following: nextFollowing })
    setFollowers(updatedFollowers)
  }

  const listItems = activeTab === 'followers' ? followers : following

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="home-card modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="modal-top">
          <h2 className="modal-title">
            {profile ? profile.username : 'Profile'}
          </h2>
          <button type="button" className="modal-close" onClick={onClose}>
            ✕
          </button>
        </div>

        {loading ? (
          <p className="modal-muted">Loading profile…</p>
        ) : error ? (
          <p className="home-error">{error}</p>
        ) : profile ? (
          <>
            <div className="modal-stats-row">
              <div className="modal-stats">
                <span>
                  <strong>{profile.followers_count}</strong> followers
                </span>
                <span>
                  <strong>{profile.following_count}</strong> following
                </span>
              </div>

              {currentUserId !== null && currentUserId !== profile.id && (
                <button
                  type="button"
                  className={profile.is_following ? 'unfollow-pill' : 'follow-pill'}
                  onClick={() => void handleFollowClick()}
                >
                  {profile.is_following ? 'Unfollow' : 'Follow'}
                </button>
              )}
            </div>

            <div className="modal-tabs">
              <button
                type="button"
                className={`feed-tab ${activeTab === 'followers' ? 'active' : ''}`}
                onClick={() => setActiveTab('followers')}
              >
                Followers ({followers.length})
              </button>
              <button
                type="button"
                className={`feed-tab ${activeTab === 'following' ? 'active' : ''}`}
                onClick={() => setActiveTab('following')}
              >
                Following ({following.length})
              </button>
            </div>

            <div className="modal-user-list">
              {listItems.length === 0 ? (
                <p className="modal-muted">
                  {activeTab === 'followers'
                    ? 'No followers yet.'
                    : 'Not following anyone yet.'}
                </p>
              ) : (
                listItems.map((person) => (
                  <button
                    key={person.id}
                    type="button"
                    className="modal-user-item"
                    onClick={() => onSelectUser(person.id)}
                  >
                    <span>{person.username}</span>
                  </button>
                ))
              )}
            </div>
          </>
        ) : null}
      </div>
    </div>
  )
}
