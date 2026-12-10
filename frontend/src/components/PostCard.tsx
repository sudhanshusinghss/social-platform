import type { Post } from '../types'

interface PostCardProps {
  post: Post
  currentUserId: number | null
  onToggleLike: (post: Post) => void
  onToggleFollow: (authorId: number, currentlyFollowing: boolean) => void
  onDelete: (postId: number) => void
  onOpenProfile: (userId: number) => void
}

function formatTimestamp(iso: string): string {
  const date = new Date(iso)
  const diffSec = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000))
  if (diffSec < 60) return 'just now'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} min ago`
  if (diffSec < 86400) {
    const hours = Math.floor(diffSec / 3600)
    return hours === 1 ? '1 hour ago' : `${hours} hours ago`
  }
  const days = Math.floor(diffSec / 86400)
  if (days === 1) return 'Yesterday'
  return date.toLocaleDateString()
}

export function PostCard({
  post,
  currentUserId,
  onToggleLike,
  onToggleFollow,
  onDelete,
  onOpenProfile,
}: PostCardProps) {
  const isOwner = currentUserId === post.author_id

  return (
    <article className="home-card feed-post-card">
      <div className="feed-post-header">
        <div className="feed-post-meta">
          <button
            type="button"
            className="feed-author-btn"
            onClick={() => onOpenProfile(post.author_id)}
          >
            {post.author.username}
          </button>
          <span className="feed-time">{formatTimestamp(post.created_at)}</span>
        </div>

        <div className="feed-post-actions">
          {isOwner ? (
            <button
              type="button"
              className="feed-delete-btn"
              onClick={() => onDelete(post.id)}
            >
              Delete
            </button>
          ) : (
            <button
              type="button"
              className={`follow-pill ${post.author_is_following ? 'following' : ''}`}
              onClick={() =>
                onToggleFollow(post.author_id, post.author_is_following)
              }
            >
              <span className="follow-label-default">
                {post.author_is_following ? 'Following' : 'Follow'}
              </span>
              {post.author_is_following && (
                <span className="follow-label-hover">Unfollow</span>
              )}
            </button>
          )}
        </div>
      </div>

      <p className="feed-post-body">{post.content}</p>

      <div className="feed-post-footer">
        <button
          type="button"
          className={`feed-like-btn ${post.liked_by_me ? 'liked' : ''}`}
          onClick={() => onToggleLike(post)}
          aria-pressed={post.liked_by_me}
        >
          <svg
            className="feed-heart-svg"
            viewBox="0 0 24 24"
            width="16"
            height="16"
            aria-hidden="true"
          >
            <path
              d="M12 20.5s-7.5-4.8-9.6-9C.6 8 2.6 4.2 6.4 4.2c2.1 0 3.9 1.1 5.6 3.1 1.7-2 3.5-3.1 5.6-3.1 3.8 0 5.8 3.8 4 7.3-2.1 4.2-9.6 9-9.6 9z"
              fill={post.liked_by_me ? '#cb2b35' : 'none'}
              stroke={post.liked_by_me ? '#cb2b35' : '#171c36'}
              strokeWidth="2"
              strokeLinejoin="round"
            />
          </svg>
          <span>{post.like_count}</span>
        </button>
      </div>
    </article>
  )
}
