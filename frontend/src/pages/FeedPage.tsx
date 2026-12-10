import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, api } from '../api/client'
import { connectRealtime } from '../api/realtime'
import { Navbar, type ActivePage } from '../components/Navbar'
import { PostCard } from '../components/PostCard'
import { PostComposer } from '../components/PostComposer'
import { UserProfileModal } from '../components/UserProfileModal'
import { useAuth } from '../context/useAuth'
import type { Post, RealtimeEvent } from '../types'

const PAGE_SIZE = 20

interface FeedPageProps {
  onNavigate: (page: ActivePage) => void
}

export function FeedPage({ onNavigate }: FeedPageProps) {
  const { user, loading: authLoading } = useAuth()
  const [posts, setPosts] = useState<Post[]>([])
  const [total, setTotal] = useState(0)
  const [feedMode, setFeedMode] = useState<'all' | 'following'>('all')
  const [loadingFeed, setLoadingFeed] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [profileModalUserId, setProfileModalUserId] = useState<number | null>(null)

  const currentUserRef = useRef(user)
  const feedModeRef = useRef(feedMode)
  useEffect(() => {
    currentUserRef.current = user
    feedModeRef.current = feedMode
  }, [user, feedMode])

  const loadMorePosts = useCallback(async () => {
    setLoadingMore(true)
    setError(null)
    try {
      const res = await api.listPosts({
        limit: PAGE_SIZE,
        offset: posts.length,
        feed: feedMode,
      })
      setTotal(res.total)
      setPosts((prev) => [...prev, ...res.items])
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load feed')
    } finally {
      setLoadingMore(false)
    }
  }, [posts.length, feedMode])

  useEffect(() => {
    if (authLoading) return
    let cancelled = false

    api
      .listPosts({ limit: PAGE_SIZE, offset: 0, feed: feedMode })
      .then((res) => {
        if (cancelled) return
        setTotal(res.total)
        setPosts(res.items)
        setError(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof ApiError ? err.message : 'Failed to load feed')
      })
      .finally(() => {
        if (!cancelled) setLoadingFeed(false)
      })

    return () => {
      cancelled = true
    }
  }, [authLoading, user?.id, feedMode])

  const handleRealtimeEvent = useCallback((event: RealtimeEvent) => {
    if (event.type === 'post_created') {
      if (feedModeRef.current === 'following') return
      setPosts((prev) => {
        if (prev.some((p) => p.id === event.post.id)) return prev
        return [event.post, ...prev]
      })
      setTotal((t) => t + 1)
      return
    }

    if (event.type === 'post_deleted') {
      setPosts((prev) => prev.filter((p) => p.id !== event.post_id))
      setTotal((t) => Math.max(0, t - 1))
      return
    }

    if (event.type === 'likes_updated') {
      const uid = currentUserRef.current?.id ?? null
      const userActionByPost = new Map<number, 'like' | 'unlike'>()
      for (const item of event.events) {
        if (uid !== null && item.user_id === uid) {
          userActionByPost.set(item.post_id, item.action)
        }
      }

      setPosts((prev) =>
        prev.map((post) => {
          const nextCount = event.counts[String(post.id)]
          const userAction = userActionByPost.get(post.id)
          if (nextCount === undefined && userAction === undefined) return post
          return {
            ...post,
            like_count: nextCount !== undefined ? nextCount : post.like_count,
            liked_by_me:
              userAction !== undefined ? userAction === 'like' : post.liked_by_me,
          }
        }),
      )
      return
    }

    if (event.type === 'follow_updated') {
      const uid = currentUserRef.current?.id ?? null
      if (uid !== null && event.follower_id === uid) {
        setPosts((prev) =>
          prev.map((post) =>
            post.author_id === event.following_id
              ? { ...post, author_is_following: event.is_following }
              : post,
          ),
        )
      }
    }
  }, [])

  useEffect(() => {
    const disconnect = connectRealtime({
      onEvent: handleRealtimeEvent,
      onStatusChange: () => {},
    })
    return disconnect
  }, [handleRealtimeEvent])

  const handleCreatePost = async (content: string) => {
    const created = await api.createPost(content)
    if (feedMode === 'all') {
      setPosts((prev) => {
        if (prev.some((p) => p.id === created.id)) return prev
        return [created, ...prev]
      })
    }
  }

  const handleDeletePost = async (postId: number) => {
    try {
      await api.deletePost(postId)
      setPosts((prev) => prev.filter((p) => p.id !== postId))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete post')
    }
  }

  const handleToggleLike = async (post: Post) => {
    if (!user) return

    const nextLiked = !post.liked_by_me
    const optimisticDelta = nextLiked ? 1 : -1

    setPosts((prev) =>
      prev.map((p) =>
        p.id === post.id
          ? {
              ...p,
              liked_by_me: nextLiked,
              like_count: Math.max(0, p.like_count + optimisticDelta),
            }
          : p,
      ),
    )

    try {
      if (nextLiked) {
        await api.likePost(post.id)
      } else {
        await api.unlikePost(post.id)
      }
    } catch (err) {
      setPosts((prev) =>
        prev.map((p) =>
          p.id === post.id
            ? {
                ...p,
                liked_by_me: post.liked_by_me,
                like_count: post.like_count,
              }
            : p,
        ),
      )
      setError(err instanceof ApiError ? err.message : 'Failed to queue like')
    }
  }

  const handleToggleFollow = async (
    authorId: number,
    currentlyFollowing: boolean,
  ) => {
    if (!user || authorId === user.id) return
    const nextFollowing = !currentlyFollowing

    setPosts((prev) =>
      prev.map((post) =>
        post.author_id === authorId
          ? { ...post, author_is_following: nextFollowing }
          : post,
      ),
    )

    try {
      if (nextFollowing) {
        await api.followUser(authorId)
      } else {
        await api.unfollowUser(authorId)
      }
      if (feedMode === 'following' && !nextFollowing) {
        setPosts((prev) => prev.filter((p) => p.author_id !== authorId))
      }
    } catch (err) {
      setPosts((prev) =>
        prev.map((post) =>
          post.author_id === authorId
            ? { ...post, author_is_following: currentlyFollowing }
            : post,
        ),
      )
      setError(err instanceof ApiError ? err.message : 'Failed to update follow')
    }
  }

  return (
    <div className="home-shell">
      <Navbar activePage="feed" onNavigate={onNavigate} />

      <main className="home-container">
        <PostComposer onCreatePost={handleCreatePost} />

        <div className="feed-tabs-row" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={feedMode === 'all'}
            className={`feed-tab ${feedMode === 'all' ? 'active' : ''}`}
            onClick={() => setFeedMode('all')}
          >
            All Posts
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={feedMode === 'following'}
            className={`feed-tab ${feedMode === 'following' ? 'active' : ''}`}
            onClick={() => setFeedMode('following')}
          >
            Following
          </button>
        </div>

        {error && <p className="home-error">{error}</p>}

        {loadingFeed ? (
          <div className="home-card home-empty">Loading posts…</div>
        ) : posts.length === 0 ? (
          <div className="home-card home-empty">
            {feedMode === 'following'
              ? 'No posts from people you follow yet.'
              : "No posts yet. Share what's on your mind!"}
          </div>
        ) : (
          <div className="home-feed-list">
            {posts.map((post) => (
              <PostCard
                key={post.id}
                post={post}
                currentUserId={user?.id ?? null}
                onToggleLike={handleToggleLike}
                onToggleFollow={(authorId, isFollowing) =>
                  void handleToggleFollow(authorId, isFollowing)
                }
                onDelete={handleDeletePost}
                onOpenProfile={(uid) => setProfileModalUserId(uid)}
              />
            ))}
          </div>
        )}

        {posts.length < total && (
          <button
            type="button"
            className="home-load-more"
            disabled={loadingMore}
            onClick={() => void loadMorePosts()}
          >
            {loadingMore ? 'Loading…' : 'Load more'}
          </button>
        )}
      </main>

      {profileModalUserId !== null && (
        <UserProfileModal
          key={profileModalUserId}
          userId={profileModalUserId}
          currentUserId={user?.id ?? null}
          onClose={() => setProfileModalUserId(null)}
          onSelectUser={(uid) => setProfileModalUserId(uid)}
          onToggleFollow={handleToggleFollow}
        />
      )}
    </div>
  )
}
