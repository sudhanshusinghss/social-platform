import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/client'

interface PostComposerProps {
  onCreatePost: (content: string) => Promise<void>
}

export function PostComposer({ onCreatePost }: PostComposerProps) {
  const [content, setContent] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const trimmed = content.trim()

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!trimmed) return
    setSubmitting(true)
    setError(null)
    try {
      await onCreatePost(trimmed)
      setContent('')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to publish post')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form className="home-card composer-box" onSubmit={handleSubmit}>
      <label className="composer-label" htmlFor="post-composer-input">
        What&apos;s on your mind?
      </label>
      <textarea
        id="post-composer-input"
        className="home-textarea"
        rows={3}
        maxLength={1000}
        value={content}
        onChange={(e) => setContent(e.target.value)}
      />
      {error && <p className="home-error">{error}</p>}
      <div className="composer-actions">
        <button
          type="submit"
          className="home-post-btn"
          disabled={submitting || !trimmed}
        >
          {submitting ? 'Posting...' : 'Post'}
        </button>
      </div>
    </form>
  )
}
