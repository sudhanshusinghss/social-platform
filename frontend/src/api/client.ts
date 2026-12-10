import type {
  FollowStatusResponse,
  LikeQueuedResponse,
  Post,
  PostListResponse,
  TokenResponse,
  User,
  UserProfileStats,
  UserPublic,
} from '../types'

const TOKEN_STORAGE_KEY = 'social_platform_token'
const API_BASE_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, '') ?? ''

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers = new Headers(options.headers)
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  const url = path.startsWith('http') ? path : `${API_BASE_URL}${path}`
  const response = await fetch(url, { cache: 'no-store', ...options, headers })

  if (response.status === 204) {
    return undefined as T
  }

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail =
      data && typeof data.detail === 'string'
        ? data.detail
        : Array.isArray(data?.detail) && data.detail[0]?.msg
          ? String(data.detail[0].msg)
          : `Request failed with status ${response.status}`
    throw new ApiError(response.status, detail)
  }

  return data as T
}

export const api = {
  register(payload: { username: string; email: string; password: string }): Promise<User> {
    return request<User>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  login(payload: { identifier: string; password: string }): Promise<TokenResponse> {
    return request<TokenResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  getMe(): Promise<User> {
    return request<User>('/api/v1/users/me')
  },

  listUsers(params?: {
    onlyUnfollowed?: boolean
    excludeConnected?: boolean
    limit?: number
  }): Promise<UserProfileStats[]> {
    const search = new URLSearchParams()
    if (params?.onlyUnfollowed) search.set('only_unfollowed', 'true')
    if (params?.excludeConnected) search.set('exclude_connected', 'true')
    if (params?.limit !== undefined) search.set('limit', String(params.limit))
    const qs = search.toString()
    return request<UserProfileStats[]>(`/api/v1/users${qs ? `?${qs}` : ''}`)
  },

  getUserProfile(userId: number): Promise<UserProfileStats> {
    return request<UserProfileStats>(`/api/v1/users/${userId}`)
  },

  followUser(userId: number): Promise<FollowStatusResponse> {
    return request<FollowStatusResponse>(`/api/v1/users/${userId}/follow`, {
      method: 'POST',
    })
  },

  unfollowUser(userId: number): Promise<FollowStatusResponse> {
    return request<FollowStatusResponse>(`/api/v1/users/${userId}/follow`, {
      method: 'DELETE',
    })
  },

  getFollowers(userId: number): Promise<UserPublic[]> {
    return request<UserPublic[]>(`/api/v1/users/${userId}/followers`)
  },

  getFollowing(userId: number): Promise<UserPublic[]> {
    return request<UserPublic[]>(`/api/v1/users/${userId}/following`)
  },

  listPosts(params?: {
    limit?: number
    offset?: number
    authorId?: number
    feed?: 'all' | 'following'
  }): Promise<PostListResponse> {
    const search = new URLSearchParams()
    if (params?.limit !== undefined) search.set('limit', String(params.limit))
    if (params?.offset !== undefined) search.set('offset', String(params.offset))
    if (params?.authorId !== undefined) search.set('author_id', String(params.authorId))
    if (params?.feed !== undefined) search.set('feed', params.feed)
    const qs = search.toString()
    return request<PostListResponse>(`/api/v1/posts${qs ? `?${qs}` : ''}`)
  },

  createPost(content: string): Promise<Post> {
    return request<Post>('/api/v1/posts', {
      method: 'POST',
      body: JSON.stringify({ content }),
    })
  },

  deletePost(postId: number): Promise<void> {
    return request<void>(`/api/v1/posts/${postId}`, {
      method: 'DELETE',
    })
  },

  likePost(postId: number): Promise<LikeQueuedResponse> {
    return request<LikeQueuedResponse>(`/api/v1/posts/${postId}/like`, {
      method: 'POST',
    })
  },

  unlikePost(postId: number): Promise<LikeQueuedResponse> {
    return request<LikeQueuedResponse>(`/api/v1/posts/${postId}/like`, {
      method: 'DELETE',
    })
  },
}
