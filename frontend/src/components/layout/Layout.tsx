import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { Menu, X, Settings, ArrowUpRight } from 'lucide-react'
import { motion } from 'framer-motion'
import { Logo } from '../ui/Logo'
const links = [['/', 'Home'], ['/plan', 'Plan a Trip'], ['/trips', 'My Trips'], ['/agents', 'Agent Activity']]
export function Layout() {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="site-header"><div className="nav-wrap"><Logo /><nav className="desktop-nav" aria-label="Main navigation">{links.map(([to, label]) => <NavLink key={to} to={to} end={to === '/'}>{label}</NavLink>)}</nav><div className="nav-actions"><NavLink className="settings-link" to="/settings" aria-label="Settings"><Settings size={19} /></NavLink><Link to="/plan" className="button nav-cta">Plan Your Trip <ArrowUpRight size={16} /></Link><button className="menu-toggle" aria-label={open ? 'Close navigation' : 'Open navigation'} aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</button></div></div>
    {open && <nav className="mobile-nav" id="mobile-nav" aria-label="Mobile navigation">{[...links, ['/settings', 'Settings']].map(([to, label]) => <NavLink key={to} to={to} onClick={() => setOpen(false)}>{label}</NavLink>)}</nav>}</header>
    <main id="main"><motion.div key={location.pathname} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }}><Outlet /></motion.div></main>
    <footer className="footer"><div className="container footer-top"><div><Logo /><p>Your journey, intelligently planned.<br />Thoughtful travel starts with a little curiosity.</p></div><div><span className="eyebrow">THE NEXT CHAPTER</span><h3>Less planning.<br /><i>More possibility.</i></h3></div><nav aria-label="Footer navigation">{[...links, ['/settings', 'Settings']].map(([to, label]) => <Link key={to} to={to}>{label}</Link>)}<a href="/photo-credits.html">Photography credits</a></nav></div><div className="container footer-bottom"><span>© {new Date().getFullYear()} TripMind AI</span><span>SmartTrip AI × TripMind UI · Multi-Agent Planner</span><span>Made for the journey.</span></div></footer>
  </>
}
