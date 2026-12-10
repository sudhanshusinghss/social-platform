import { useState, type FormEvent } from 'react'
import { ApiError } from '../api/client'
import { useAuth } from '../context/useAuth'

export function LoginPage() {
  const { login, register } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const switchMode = (nextMode: 'login' | 'register') => {
    setMode(nextMode)
    setError(null)
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(identifier.trim(), password)
      } else {
        await register(username.trim(), email.trim(), password)
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Authentication failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="login-split">
      <section className="login-brand-pane">
        <div className="login-wordmark">Pulse</div>

        <div className="login-brand-footer">
          <svg
            className="pulse-wave"
            viewBox="0 0 220 64"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <path
              d="M4 36H70L80 12L98 58L114 26L124 36H216"
              stroke="#F06569"
              strokeWidth="4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          <p className="login-tagline">Post, follow and like in real time.</p>
        </div>
      </section>

      <section className="login-form-pane">
        <div className="login-form-box">
          <h1 className="login-heading">
            {mode === 'login' ? 'Welcome back' : 'Create an account'}
          </h1>

          <form className="login-form" onSubmit={handleSubmit}>
            {mode === 'login' ? (
              <label className="login-field">
                <span>Username</span>
                <input
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  autoComplete="username"
                  required
                />
              </label>
            ) : (
              <>
                <label className="login-field">
                  <span>Username</span>
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    minLength={3}
                    maxLength={50}
                    pattern="[a-zA-Z0-9_]+"
                    autoComplete="username"
                    required
                  />
                </label>
                <label className="login-field">
                  <span>Email</span>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    autoComplete="email"
                    required
                  />
                </label>
              </>
            )}

            <label className="login-field">
              <span>Password</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={6}
                maxLength={72}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                required
              />
            </label>

            {error && <p className="login-error">{error}</p>}

            <button type="submit" className="login-submit" disabled={submitting}>
              {submitting
                ? 'Please wait...'
                : mode === 'login'
                  ? 'Log in'
                  : 'Create account'}
            </button>
          </form>

          <p className="login-switch">
            {mode === 'login' ? (
              <>
                New to Pulse?{' '}
                <button
                  type="button"
                  className="login-link"
                  onClick={() => switchMode('register')}
                >
                  Create an account
                </button>
              </>
            ) : (
              <>
                Already have an account?{' '}
                <button
                  type="button"
                  className="login-link"
                  onClick={() => switchMode('login')}
                >
                  Log in
                </button>
              </>
            )}
          </p>
        </div>
      </section>
    </div>
  )
}
