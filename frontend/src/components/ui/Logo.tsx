import { Link } from 'react-router-dom'
export function Logo() {
  return <Link to="/" className="logo" aria-label="TripMind AI home"><img src="/favicon.svg" width="38" height="38" alt="" /><span>TripMind<span className="logo-ai">AI</span></span></Link>
}
