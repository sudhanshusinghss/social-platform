export interface User {
  id: number
  username: string
  email: string
  created_at: string
}

export interface UserPublic {
  id: number
  username: string
  created_at: string
}

export interface UserProfileStats extends UserPublic {
  followers_count: number
  following_count: number
  is_following: boolean
}

export interface FollowStatusResponse {
  follower_id: number
  following_id: number
  is_following: boolean
  followers_count: number
  following_count: number
}

export interface Post {
  id: number
  author_id: number
  author: UserPublic
  content: string
  like_count: number
  liked_by_me: boolean
  author_is_following: boolean
  created_at: string
}

export interface PostListResponse {
  items: Post[]
  total: number
  limit: number
  offset: number
}

export interface TokenResponse {
  access_token: string
  token_type: string
}

export interface LikeQueuedResponse {
  status: 'queued'
  action: 'like' | 'unlike'
  post_id: number
  user_id: number
  stream_id: string
}

export interface LikeBatchItem {
  post_id: number
  user_id: number
  action: 'like' | 'unlike'
}

export type RealtimeEvent =
  | { type: 'post_created'; post: Post }
  | { type: 'post_deleted'; post_id: number }
  | {
      type: 'likes_updated'
      counts: Record<string, number>
      events: LikeBatchItem[]
    }
  | {
      type: 'follow_updated'
      follower_id: number
      following_id: number
      is_following: boolean
      followers_count: number
    }

export type ConnectionState = 'connecting' | 'connected' | 'disconnected'
