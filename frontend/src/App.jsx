// Modified for the offline replay plotting interface.
import { useEffect, useMemo, useState } from 'react'
import Plot from './Plot.jsx'
import useReplay, { API, read } from './useReplay.js'

const clock = seconds => `+${seconds.toFixed(2).padStart(5, '0')} s`
const tag = id => `T${String(id).padStart(2, '0')}`

function Severity({ level }) {
  return <span className={`severity ${level.toLowerCase()}`}><i aria-hidden="true" />{level}</span>
}

function ReplayPlot({ state, zones, sweep, setSweep, focus, setFocus }) {
  const tracks = useMemo(() => Object.values(state.tracks), [state.tracks])
  const alerts = state.events.filter(event => event.alert_level !== 'LOW').slice(-12).reverse()
  const selected = focus || tracks.at(-1)
  const end = Math.max(5, Math.ceil(state.seconds / 5) * 5)
  return <>
    <div className="plot-grid">
      <section className="plot-panel" aria-label="Plotting table">
        <div className="panel-head">
          <span>PLAN VIEW <b className="panel-divider">/</b> {zones?.zones.length ?? 0} ZONE{zones?.zones.length === 1 ? '' : 'S'}</span>
          <button type="button" className="quiet-button" aria-pressed={sweep} onClick={() => setSweep(!sweep)}>
            <span className={`switch-indicator ${sweep ? 'on' : ''}`} aria-hidden="true" /> Sweep
          </button>
        </div>
        <div className="plot-surface">
          <Plot config={zones} tracks={tracks} focus={focus} sweep={sweep && state.replay === 'running'} />
          <div className="plot-corner top-left">
            <span>REPLAY POSITION</span>
            <strong>{clock(state.seconds)}</strong>
          </div>
          <div className="plot-corner bottom-left">
            <span>PLOT EXTENT</span>
            <strong>{zones ? `${zones.width} × ${zones.height} px` : '—'}</strong>
          </div>
          <div className="plot-corner bottom-right">
            <span>{selected ? `TRACK ${tag(selected.track_id)}` : 'TRACKS'}</span>
            <strong>{selected ? `${Math.round(selected.speed_px_s)} px/s` : 'Awaiting replay'}</strong>
          </div>
        </div>
        <div className="plot-legend" aria-label="Alert severity legend">
          <Severity level="LOW" /><Severity level="MEDIUM" /><Severity level="HIGH" />
          <span className="zone-legend"><i aria-hidden="true" /> Restricted zone</span>
        </div>
      </section>
      <section className="alert-ledger" aria-label="Alert queue">
        <div className="ledger-title"><h2>Alert queue</h2><span className="count">{alerts.length}</span></div>
        <div className="ledger-label"><span>Replay time</span><span>Severity</span></div>
        <div className="ledger-list">
          {alerts.length === 0 && <p className="quiet-state">No zone alerts yet.</p>}
          {alerts.map(event => <button key={event.key} type="button"
            className={`ledger-row ${event.new_breaches?.length ? 'breach' : ''}`}
            aria-pressed={focus?.key === event.key} onClick={() => setFocus(event)}>
            <div><span className="event-time">{clock(event.replay_seconds)}</span>
              <strong>{zones?.zones.find(zone => zone.id === event.zone_id)?.name || event.zone_id}</strong>
            </div>
            <div><Severity level={event.alert_level} /><span className="track-tag">{tag(event.track_id)}</span></div>
          </button>)}
        </div>
      </section>
    </div>
    <section className="timeline" aria-label="Event timeline">
      <div className="timeline-heading"><h2>Event timeline</h2><span>{state.events.length} EVENTS</span></div>
      <div className="timeline-ruler">
        {Array.from({ length: 6 }, (_, index) => (
          <div className="ruler-tick" key={index} style={{ left: `${index * 20}%` }}>
            <span>{Math.round(end * index / 5)}s</span>
          </div>
        ))}
        {state.events.map(event => <button key={event.key} type="button"
          className={`timeline-mark ${event.alert_level.toLowerCase()}`}
          style={{ left: `${Math.min(100, event.replay_seconds / end * 100)}%` }}
          aria-pressed={focus?.key === event.key} onClick={() => setFocus(event)}
          title={`${event.alert_level} · ${tag(event.track_id)} · ${clock(event.replay_seconds)}`}
          aria-label={`${event.alert_level} event for ${tag(event.track_id)} at ${clock(event.replay_seconds)}`}>
          <i aria-hidden="true" />
        </button>)}
      </div>
    </section>
  </>
}

function Incidents({ zones }) {
  const [incidents, setIncidents] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    read('/incidents', { signal: controller.signal })
      .then(setIncidents)
      .catch(reason => { if (!controller.signal.aborted) setError(reason.message) })
    return () => controller.abort()
  }, [])
  return <section className="incident-panel" aria-label="Stored incidents">
    <div className="incident-header">
      <h2>Stored incidents</h2>
      <a className="quiet-button export" href={API + '/incidents/export'} download>Export JSON <span aria-hidden="true">↓</span></a>
    </div>
    {error && <p role="alert" className="error-panel">{error}</p>}
    {!error && incidents === null && <p className="quiet-state">Loading incidents…</p>}
    {!error && incidents?.length === 0 && <p className="quiet-state">A replay will add incidents when a track approaches or enters a zone.</p>}
    {!!incidents?.length && <div className="table-wrap"><table>
      <thead><tr><th>Track</th><th>Zone</th><th>Maximum</th><th>First seen</th><th>First breach</th></tr></thead>
      <tbody>{incidents.map(row => <tr key={row.id}>
        <td className="mono">{tag(row.track_id)}</td>
        <td>{zones?.zones.find(zone => zone.id === row.zone_id)?.name || row.zone_id}</td>
        <td><Severity level={row.max_level} /></td>
        <td className="mono">{clock(row.first_seen_s)}</td>
        <td className="mono">{row.breached_at_s === null ? '—' : clock(row.breached_at_s)}</td>
      </tr>)}</tbody>
    </table></div>}
  </section>
}

const STATUS = {
  idle: 'Ready to replay', running: 'Replay running', stopped: 'Replay stopped',
  finished: 'Replay complete', error: 'Replay error',
}
const LINK = { connecting: 'Connecting', connected: 'Connected', disconnected: 'Disconnected' }

export default function App() {
  const { state, zones, connection, error, busy, toggle } = useReplay()
  const [view, setView] = useState('plot')
  const [focus, setFocus] = useState(null)
  const [sweep, setSweep] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches)
  const button = state.replay === 'running' ? 'Stop replay' : state.replay === 'finished' ? 'Replay again' : 'Start replay'
  return <div className="workspace">
    <header className="masthead">
      <div className="wordmark">
        <span className="brand-mark" aria-hidden="true"><i /></span>
        <div><strong>VESPER</strong><span>DRONE REPLAY MONITOR</span></div>
      </div>
      <nav aria-label="Views">
        <button type="button" aria-pressed={view === 'plot'} onClick={() => setView('plot')}>Plot</button>
        <button type="button" aria-pressed={view === 'incidents'} onClick={() => setView('incidents')}>Incidents</button>
      </nav>
      <div className={`connection ${connection}`} role="status"><i aria-hidden="true" />{LINK[connection]}</div>
    </header>

    <main>
      <div className="view-head">
        <div>
          <h1>{view === 'plot' ? 'Replay plot' : 'Incidents'}</h1>
          <p className="source">{state.source || 'Local video'} <span className="source-divider" aria-hidden="true">/</span> <span>{STATUS[state.replay]}</span></p>
        </div>
        <button type="button" className="primary-button" disabled={connection !== 'connected' || busy}
          onClick={() => { if (state.replay !== 'running') setFocus(null); toggle() }}>
          <i className={state.replay === 'running' ? 'stop' : 'play'} aria-hidden="true" />{busy ? 'Please wait' : button}
        </button>
      </div>
      {error && <p role="alert" className="error-panel">{error}</p>}
      {connection === 'disconnected' && <p className="error-panel">Connection lost. Reconnecting to the replay service.</p>}
      {state.replay === 'error' && !error && <p role="alert" className="error-panel">Replay could not continue. Check the local video and backend log.</p>}
      {view === 'plot' ? <ReplayPlot {...{ state, zones, focus, setFocus, sweep, setSweep }} /> : <Incidents zones={zones} />}
    </main>
  </div>
}
