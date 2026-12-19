import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { useSettings } from '../../hooks/useSettings'
import { today } from '../../types'

export function QuickPlanner() {
  const navigate = useNavigate()
  const settings = useSettings()
  const [departure, setDeparture] = useState('')
  return <div className="container quick-wrap">
    <form className="quick-planner" onSubmit={event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      const query = new URLSearchParams(
        Object.fromEntries([...data].map(([key, value]) => [key, String(value)])),
      )
      navigate(`/plan?${query}`)
    }}>
      <label><span>STARTING FROM</span><input name="origin" placeholder="Your home city" defaultValue={settings.origin} maxLength={100} aria-label="Starting location" /></label>
      <label><span>YOUR NEXT ESCAPE</span><input name="destination" placeholder="Where to?" maxLength={100} aria-label="Destination" /></label>
      <fieldset className="quick-dates">
        <legend>TRAVEL DATES</legend>
        <div className="quick-date-field"><span>From</span><input type="date" name="departure" min={today()} aria-label="Travel dates" value={departure} onChange={event => setDeparture(event.target.value)} /></div>
        <div className="quick-date-field"><span>To</span><input type="date" name="returnDate" min={departure || today()} aria-label="Return travel date" /></div>
      </fieldset>
      <label><span>TRAVELERS</span><select name="adults" aria-label="Travelers">{[1, 2, 3, 4, 5, 6].map(n => <option key={n} value={n}>{n} {n === 1 ? 'traveler' : 'travelers'}</option>)}</select></label>
      <button className="button" type="submit">Plan Trip <ArrowRight size={17} /></button>
    </form>
  </div>
}
