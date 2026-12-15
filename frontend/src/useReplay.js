import { useEffect, useReducer, useState } from 'react'

export const API = import.meta.env.DEV ? '/api' : ''

export async function read(path, options) {
  const response = await fetch(API + path, options)
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`)
  }
  return response.json()
}

const empty = {
  replay: 'idle', replayId: null, source: '', seconds: 0, frames: 0,
  tracks: {}, events: [],
}

function reduce(state, event) {
  if (['status_update', 'camera_started', 'camera_stopped'].includes(event.event)) {
    const prior = event.replay_id && event.replay_id !== state.replayId ? empty : state
    return {
      ...prior,
      replay: event.replay_state ?? prior.replay,
      replayId: event.replay_id ?? prior.replayId,
      source: event.source_label ?? prior.source,
      frames: event.frames_processed ?? prior.frames,
      seconds: event.replay_seconds ?? prior.seconds,
    }
  }
  if (!['new_drone', 'track_update'].includes(event.event)) return state
  const prior = event.replay_id !== state.replayId ? { ...empty, source: state.source } : state
  const last = prior.tracks[event.track_id]
  const trail = [...(last?.trail ?? []), event.center].slice(-110)
  const changed = !last || last.alert_level !== event.alert_level || event.new_breaches?.length
  const entry = { ...event, key: `${event.track_id}:${event.replay_seconds}`, trail }
  return {
    ...prior, replay: 'running', replayId: event.replay_id,
    seconds: event.replay_seconds,
    tracks: { ...prior.tracks, [event.track_id]: entry },
    events: changed ? [...prior.events, entry].slice(-100) : prior.events,
  }
}

export default function useReplay() {
  const [state, dispatch] = useReducer(reduce, empty)
  const [connection, setConnection] = useState('connecting')
  const [zones, setZones] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    let socket
    let retry
    const controller = new AbortController()
    read('/zones', { signal: controller.signal })
      .then(value => { if (active) setZones(value) })
      .catch(reason => { if (active) setError(reason.message) })

    function connect() {
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      socket = new WebSocket(`${protocol}//${location.host}/ws`)
      socket.onopen = () => {
        if (!active) return
        setConnection('connected')
        read('/zones', { signal: controller.signal })
          .then(value => { if (active) { setZones(value); setError('') } })
          .catch(reason => { if (active) setError(reason.message) })
      }
      socket.onmessage = message => {
        if (active) dispatch(JSON.parse(message.data))
      }
      socket.onclose = () => {
        if (!active) return
        setConnection('disconnected')
        retry = window.setTimeout(connect, 1800)
      }
    }
    connect()
    return () => {
      active = false
      controller.abort()
      window.clearTimeout(retry)
      if (socket) {
        socket.onclose = null
        if (socket.readyState === WebSocket.CONNECTING) {
          socket.onopen = () => socket.close()
        } else {
          socket.close()
        }
      }
    }
  }, [])

  async function toggle() {
    setBusy(true)
    setError('')
    try {
      const action = state.replay === 'running' ? 'stop' : 'start'
      await read(`/camera/${action}`, { method: 'POST' })
    } catch (reason) {
      setError(reason.message)
    } finally {
      setBusy(false)
    }
  }

  return { state, zones, connection, error, busy, toggle }
}
