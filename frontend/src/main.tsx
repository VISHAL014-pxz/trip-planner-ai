import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter, Routes, Route, Link, useLocation } from 'react-router-dom'
import { MotionConfig } from 'framer-motion'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/playfair-display/latin-400.css'
import '@fontsource/playfair-display/latin-500.css'
import '@fontsource/playfair-display/latin-400-italic.css'
import './styles/index.css'
import { Layout } from './components/layout/Layout'
import { Home } from './pages/Home'
import { Planner } from './pages/Planner'
import { Trips } from './pages/Trips'
import { TripDashboard } from './pages/TripDashboard'
import { Agents } from './pages/Agents'
import { SettingsPage } from './pages/Settings'
import { useSettings } from './hooks/useSettings'
export function App() {
  const settings = useSettings()
  const location = useLocation()
  React.useEffect(() => { window.scrollTo(0, 0) }, [location.pathname])
  React.useEffect(() => {
    document.documentElement.style.scrollBehavior = settings.reducedMotion ? 'auto' : ''
    return () => { document.documentElement.style.scrollBehavior = '' }
  }, [settings.reducedMotion])
  return <MotionConfig reducedMotion={settings.reducedMotion ? 'always' : 'user'}><div data-reduced-motion={settings.reducedMotion}><Routes><Route element={<Layout />}><Route index element={<Home />} /><Route path="plan" element={<Planner key={location.search} />} /><Route path="trips" element={<Trips />} /><Route path="trips/:id" element={<TripDashboard />} /><Route path="agents" element={<Agents />} /><Route path="settings" element={<SettingsPage />} /><Route path="*" element={<div className="container section"><h1>A little off the beaten path.</h1><p>This page doesn’t exist.</p><Link className="button" to="/">Return home</Link></div>} /></Route></Routes></div></MotionConfig>
}
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><BrowserRouter><App /></BrowserRouter></React.StrictMode>)
