import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Network, Search, Wallet, CalendarDays, Route, RefreshCw, Terminal, GitBranch, Clock, ArrowDown, Sparkles } from 'lucide-react'
import { PageHeading } from '../components/shared/PageHeading'
import { AgentCard } from '../components/shared/AgentCard'
import { fetchStatus, fetchTripById, fetchTrips } from '../services/api'
import type { Agent, TripPlanResult } from '../types'

const definitions = [
  ['research', 'Research Agent', 'Researches attractions, dining, seasonal weather, and local tips.'],
  ['budget', 'Budget Agent', 'Calculates realistic INR budgets across transport, stay, food & activities.'],
  ['itinerary', 'Itinerary Agent', 'Designs a day-wise time-slotted schedule clustered by neighborhood.'],
  ['route', 'Route Agent', 'Optimizes daily stop order with Haversine math and map routing.'],
  ['coordinator', 'AI Coordinator Agent', 'Audits budget & schedule quality and triggers regeneration if needed.'],
] as const

const icons = [Search, Wallet, CalendarDays, Route, Network]

const offlineAgents: Agent[] = definitions.map(([id, name, purpose]) => ({
  id,
  name,
  purpose,
  status: 'Not Connected',
  implemented: false,
  current_task: null,
  duration_ms: null,
}))

export function Agents() {
  const [agents, setAgents] = useState<Agent[]>(offlineAgents)
  const [connection, setConnection] = useState<'loading' | 'connected' | 'offline'>('loading')
  const [hasApiKey, setHasApiKey] = useState<boolean>(false)
  const [latestTrip, setLatestTrip] = useState<TripPlanResult | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchStatus(controller.signal)
      .then(async data => {
        setAgents(data.agents)
        setConnection(data.health.database === 'connected' ? 'connected' : 'offline')
        setHasApiKey(Boolean(data.health.has_api_key))
        try {
          const trips = await fetchTrips('', controller.signal)
          if (trips.length > 0) {
            const full = await fetchTripById(trips[0].id, controller.signal)
            if (!controller.signal.aborted) setLatestTrip(full)
          }
        } catch {
          // Ignore if no trips yet
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setAgents(offlineAgents)
          setConnection('offline')
        }
      })
    return () => controller.abort()
  }, [attempt])

  const traces = latestTrip?.agent_traces || []
  const connectedCount = agents.filter(a => a.implemented).length

  return (
    <div className="container page-shell">
      <div className="heading-with-action">
        <PageHeading
          eyebrow="INTELLIGENCE, WORKING TOGETHER"
          title="Meet your AI travel team."
          description="Five specialized Gemini agents collaborating in a self-correcting feedback loop."
        />
        <div className={`connection ${connection}`} role="status">
          <span className="status-dot" />
          {connection === 'loading'
            ? 'Checking backend…'
            : connection === 'connected'
              ? `Backend & SQLite connected · ${hasApiKey ? 'Gemini Key Ready' : 'Gemini Key Missing'}`
              : 'Backend or database unavailable'}
          <button
            aria-label="Retry backend connection"
            onClick={() => {
              setConnection('loading')
              setAttempt(v => v + 1)
            }}
            disabled={connection === 'loading'}
          >
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {!hasApiKey && connection === 'connected' && (
        <div className="info-banner">
          <Sparkles size={21} />
          <span>
            <strong>Gemini API key needed for live generation.</strong> Configure `GEMINI_API_KEY` in `.env` or set a temporary session key in <Link to="/settings">Settings</Link>.
          </span>
        </div>
      )}

      <section className="workflow-panel">
        <div className="panel-heading">
          <div>
            <span className="eyebrow">MULTI-AGENT ARCHITECTURE</span>
            <h2>Five specialists. One audited plan.</h2>
          </div>
          <span className="badge">ACTIVE PIPELINE</span>
        </div>
        <div className="workflow">
          <div className="workflow-node orchestrator">
            <Search size={18} /> 1. Research Agent <small>Attractions · Dining · Weather</small>
          </div>
          <ArrowDown className="flow-arrow" size={22} />
          <div className="workflow-workers">
            <div className="workflow-node"><Wallet size={17} /> 2. Budget Agent</div>
            <div className="workflow-node"><CalendarDays size={17} /> 3. Itinerary Agent</div>
            <div className="workflow-node"><Route size={17} /> 4. Route Agent</div>
          </div>
          <ArrowDown className="flow-arrow" size={22} />
          <div className="workflow-bottom">
            <div className="workflow-node"><Network size={17} /> 5. AI Coordinator Agent</div>
          </div>
          <span className="replan-path">
            <GitBranch size={15} /> Budget or schedule issues detected → Coordinator triggers regeneration pass
          </span>
        </div>
      </section>

      <div className="agent-section-title">
        <h2>The agent roster</h2>
        <span>{connectedCount} of {agents.length} agents connected</span>
      </div>
      <div className="agent-grid">
        {connection === 'loading'
          ? Array.from({ length: 5 }, (_, i) => (
              <div key={i} className="agent-card skeleton" aria-label="Loading agent status">
                <div /><div /><div />
              </div>
            ))
          : agents.map((agent, i) => <AgentCard key={agent.id} agent={agent} icon={icons[i] || Network} />)}
      </div>

      <section className="execution-panel">
        <div className="panel-heading">
          <h2>{latestTrip ? `Latest Run: ${latestTrip.itinerary.trip_title}` : 'Execution workspace'}</h2>
          <span className="badge">{latestTrip ? latestTrip.coordinator_status : 'IDLE'}</span>
        </div>
        <div className="execution-progress">
          <span>Overall progress</span>
          <strong>{latestTrip ? '100%' : '0%'}</strong>
        </div>
        <progress value={latestTrip ? 100 : 0} max={100} aria-label="Overall planning progress" />
        <div className="execution-stats">
          <span>
            {latestTrip
              ? `${traces.length} agent steps recorded · ${latestTrip.request.origin} → ${latestTrip.request.destination}`
              : 'No execution started yet'}
          </span>
          <span>
            Replanning counter <strong>{latestTrip?.revisions_performed ?? 0}</strong>
          </span>
        </div>

        {traces.length > 0 ? (
          <div className="log-grid">
            {traces.slice(0, 6).map((t, idx) => (
              <section className="log-empty" key={idx} style={{ textAlign: 'left', alignItems: 'flex-start' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%', alignItems: 'center' }}>
                  <strong>{t.agent_name}</strong>
                  <span className="badge">Pass {t.pass_number} · {(t.duration_ms / 1000).toFixed(1)}s</span>
                </div>
                <p style={{ margin: '0.5rem 0' }}>{t.summary}</p>
                <span>Status: {t.status}</span>
              </section>
            ))}
          </div>
        ) : (
          <div className="log-grid">
            {[
              { icon: Clock, title: 'Execution timeline', text: 'Plan a trip to see live agent timestamps and durations here.' },
              { icon: Terminal, title: 'Tool calls & Geocoding', text: 'OpenStreetMap Nominatim lookups and Haversine route calculations will appear here.' },
              { icon: GitBranch, title: 'Coordinator audit', text: 'Budget compliance checks and regeneration decisions will be logged here.' },
            ].map(l => (
              <section className="log-empty" key={l.title}>
                <l.icon size={19} />
                <h3>{l.title}</h3>
                <p>{l.text}</p>
                <span>Waiting for trip generation</span>
              </section>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
