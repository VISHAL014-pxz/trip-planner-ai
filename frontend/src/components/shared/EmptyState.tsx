import { Compass } from 'lucide-react'
import { Link } from 'react-router-dom'
export function EmptyState({ title, description, action = true }: { title: string; description: string; action?: boolean }) {
  return <div className="empty-state"><div className="empty-icon"><Compass size={34} strokeWidth={1.2} /></div><h3>{title}</h3><p>{description}</p>{action && <Link className="button" to="/plan">Plan your first journey <span aria-hidden>↗</span></Link>}</div>
}
