import { Circle, Clock, type LucideIcon } from 'lucide-react'
import type { Agent } from '../../types'

/** Pure presentation: future SSE state updates can supply the same Agent prop. */
export function AgentCard({ agent, icon: Icon }: { agent: Agent; icon: LucideIcon }) {
  return <article className="agent-card">
    <div className="agent-top">
      <span className="agent-icon"><Icon size={21} strokeWidth={1.5} /></span>
      <span className="agent-status"><Circle size={8} /> {agent.status}</span>
    </div>
    <h3>{agent.name}</h3>
    <p>{agent.purpose}</p>
    <div className="agent-task"><span>Current task</span><strong>{agent.current_task || 'Awaiting integration'}</strong></div>
    <div className="agent-duration"><Clock size={13} /> Execution duration <span>{agent.duration_ms === null ? '—' : `${agent.duration_ms} ms`}</span></div>
  </article>
}
