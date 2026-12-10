import type { ConnectionState, RealtimeEvent } from '../types'

interface ConnectOptions {
  onEvent: (event: RealtimeEvent) => void
  onStatusChange: (status: ConnectionState) => void
}

export function connectRealtime({ onEvent, onStatusChange }: ConnectOptions): () => void {
  let socket: WebSocket | null = null
  let reconnectTimer: number | null = null
  let closedByCaller = false
  let attempt = 0

  const getWsUrl = (): string => {
    const apiBase = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, '')
    if (apiBase) {
      const parsed = new URL(apiBase)
      const wsProto = parsed.protocol === 'https:' ? 'wss:' : 'ws:'
      return `${wsProto}//${parsed.host}/api/v1/ws`
    }
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    return `${protocol}//${window.location.host}/api/v1/ws`
  }

  const connect = () => {
    if (closedByCaller) return
    onStatusChange('connecting')

    socket = new WebSocket(getWsUrl())

    socket.onopen = () => {
      attempt = 0
      onStatusChange('connected')
    }

    socket.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(String(msg.data)) as RealtimeEvent
        onEvent(parsed)
      } catch {
        // Ignore malformed non-JSON messages
      }
    }

    socket.onclose = () => {
      if (closedByCaller) {
        onStatusChange('disconnected')
        return
      }
      onStatusChange('disconnected')
      const delayMs = Math.min(1000 * 2 ** attempt, 10000)
      attempt += 1
      reconnectTimer = window.setTimeout(connect, delayMs)
    }

    socket.onerror = () => {
      socket?.close()
    }
  }

  connect()

  return () => {
    closedByCaller = true
    if (reconnectTimer !== null) {
      window.clearTimeout(reconnectTimer)
    }
    socket?.close()
  }
}
