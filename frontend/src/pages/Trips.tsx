import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, Plus, Search, Trash2, Pencil, Eye, Bookmark, Sparkles, Download } from 'lucide-react'
import { getDrafts, deleteDraft } from '../services/storage'
import { deleteTripById, fetchTrips, getTripExportUrl } from '../services/api'
import { type Draft, type TripSummary } from '../types'
import { money, dateLabel } from '../utils/format'
import { PageHeading } from '../components/shared/PageHeading'
import { EmptyState } from '../components/shared/EmptyState'

export function Trips() {
  const [initial] = useState(() => {
    try {
      return { drafts: getDrafts(), error: '' }
    } catch (e) {
      return { drafts: [] as Draft[], error: (e as Error).message }
    }
  })
  const [drafts, setDrafts] = useState(initial.drafts)
  const [savedTrips, setSavedTrips] = useState<TripSummary[]>([])
  const [loadingTrips, setLoadingTrips] = useState(true)
  const [error, setError] = useState(initial.error)
  const [filter, setFilter] = useState<'Generated' | 'Drafts'>('Generated')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('recent')

  useEffect(() => {
    const controller = new AbortController()
    fetchTrips('', controller.signal)
      .then(trips => {
        setSavedTrips(trips)
        if (trips.length === 0 && initial.drafts.length > 0) {
          setFilter('Drafts')
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setSavedTrips([])
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingTrips(false)
      })
    return () => controller.abort()
  }, [initial.drafts.length])

  function removeDraft(draft: Draft) {
    if (!window.confirm(`Delete the draft for ${draft.trip.destination || 'your untitled trip'}? This cannot be undone.`)) return
    try {
      deleteDraft(draft.id)
      setDrafts(getDrafts())
      setError('')
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function removeSavedTrip(trip: TripSummary) {
    if (!window.confirm(`Delete the saved AI itinerary for ${trip.destination}? This cannot be undone.`)) return
    try {
      await deleteTripById(trip.id)
      setSavedTrips(prev => prev.filter(t => t.id !== trip.id))
      setError('')
    } catch (e) {
      setError((e as Error).message || 'Could not delete trip.')
    }
  }

  const filteredDrafts = drafts
    .filter(d => `${d.trip.destination} ${d.trip.origin}`.toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => (sort === 'name' ? a.trip.destination.localeCompare(b.trip.destination) : b.updatedAt.localeCompare(a.updatedAt)))

  const filteredSaved = savedTrips
    .filter(t => `${t.destination} ${t.origin}`.toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => (sort === 'name' ? a.destination.localeCompare(b.destination) : b.created_at.localeCompare(a.created_at)))

  return (
    <div className="container page-shell">
      <div className="heading-with-action">
        <PageHeading
          eyebrow="YOUR PERSONAL TRAVEL COLLECTION"
          title="Journeys in the making."
          description="Revisit AI-generated itineraries from your database or pick up a saved draft."
        />
        <Link className="button" to="/plan">
          <Plus size={17} /> Create new trip
        </Link>
      </div>

      <div className="trips-toolbar">
        <div className="tab-list" role="group" aria-label="Trip status filter">
          <button className={filter === 'Generated' ? 'active' : ''} onClick={() => setFilter('Generated')} aria-pressed={filter === 'Generated'}>
            AI Itineraries <span>{savedTrips.length}</span>
          </button>
          <button className={filter === 'Drafts' ? 'active' : ''} onClick={() => setFilter('Drafts')} aria-pressed={filter === 'Drafts'}>
            Drafts <span>{drafts.length}</span>
          </button>
        </div>
        <div className="search-controls">
          <label className="search-box">
            <Search size={17} />
            <input aria-label="Search trips" placeholder="Search your journeys" value={query} onChange={e => setQuery(e.target.value)} />
          </label>
          <select aria-label="Sort trips" value={sort} onChange={e => setSort(e.target.value)}>
            <option value="recent">Recently saved</option>
            <option value="name">Destination A–Z</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="notice" role="alert">
          {error} <Link to="/settings">Open Settings</Link>
        </div>
      )}

      {filter === 'Generated' ? (
        loadingTrips ? (
          <div className="trip-grid">
            {[1, 2, 3].map(i => (
              <div key={i} className="agent-card skeleton" style={{ minHeight: '220px' }}>
                <div /><div /><div />
              </div>
            ))}
          </div>
        ) : filteredSaved.length ? (
          <div className="trip-grid">
            {filteredSaved.map(t => (
              <article className="trip-card" key={t.id}>
                <div className="trip-card-top">
                  <span className="badge"><Sparkles size={12} /> {t.coordinator_status}</span>
                  <span>{dateLabel(t.start_date)} · {t.num_days}d</span>
                </div>
                <h2>{t.destination}</h2>
                <p>
                  From {t.origin} <ArrowUpRight size={15} />
                </p>
                <dl>
                  <div><dt>Travelers</dt><dd>{t.num_travellers} people</dd></div>
                  <div><dt>Target budget</dt><dd>{money(t.budget_inr)}</dd></div>
                  <div><dt>Est. cost</dt><dd>{money(t.estimated_cost_inr)}</dd></div>
                </dl>
                <div className="trip-actions">
                  <Link className="text-link" to={`/trips/${t.id}`}>
                    <Eye size={15} /> Open Dashboard
                  </Link>
                  <a className="text-link" href={getTripExportUrl(t.id, 'md')} download>
                    <Download size={15} /> MD
                  </a>
                  <button className="delete-button" aria-label={`Delete ${t.destination}`} onClick={() => void removeSavedTrip(t)}>
                    <Trash2 size={16} />
                  </button>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title={query ? 'No AI itineraries found.' : 'No generated itineraries yet.'}
            description={query ? 'Try another destination or starting city.' : 'Plan your first trip with our 5-agent AI system to view interactive schedules, budgets, and maps.'}
            action={!query}
          />
        )
      ) : filteredDrafts.length ? (
        <div className="trip-grid">
          {filteredDrafts.map(d => (
            <article className="trip-card" key={d.id}>
              <div className="trip-card-top">
                <span className="badge"><Bookmark size={12} /> SAVED DRAFT</span>
                <span>{new Date(d.updatedAt).toLocaleDateString('en-IN')}</span>
              </div>
              <h2>{d.trip.destination || 'An untitled adventure'}</h2>
              <p>
                From {d.trip.origin || 'somewhere new'} <ArrowUpRight size={15} />
              </p>
              <dl>
                <div><dt>Departure</dt><dd>{dateLabel(d.trip.departure)}</dd></div>
                <div><dt>Travelers</dt><dd>{d.trip.adults + d.trip.children} people</dd></div>
                <div><dt>Trip budget</dt><dd>{money(d.trip.budget)}</dd></div>
              </dl>
              <div className="trip-actions">
                <Link className="text-link" to={`/plan?draft=${d.id}&view=true`}><Eye size={15} /> View</Link>
                <Link className="text-link" to={`/plan?draft=${d.id}`}><Pencil size={15} /> Edit</Link>
                <button className="delete-button" aria-label={`Delete ${d.trip.destination || 'untitled trip'}`} onClick={() => removeDraft(d)}>
                  <Trash2 size={16} />
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState
          title={query ? 'No drafts found.' : 'Every adventure starts with an idea.'}
          description={query ? 'Try another destination or starting city.' : 'Create your first trip and save a draft. Your next chapter will be waiting right here.'}
          action={!query}
        />
      )}

      <p className="local-note">
        AI itineraries are persisted in SQLite on the SmartTrip backend. Drafts stay in your browser.
      </p>
    </div>
  )
}
