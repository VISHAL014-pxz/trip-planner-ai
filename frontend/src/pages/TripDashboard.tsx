import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import {
  ArrowLeft,
  CalendarDays,
  CheckCircle2,
  Compass,
  Download,
  MapPin,
  Network,
  Printer,
  Route as RouteIcon,
  Sparkles,
  Utensils,
  Wallet,
  AlertTriangle,
} from 'lucide-react'
import { fetchTripById, getTripExportUrl } from '../services/api'
import type { RouteStop, TripPlanResult } from '../types'
import { dateLabel, money } from '../utils/format'
import { PageHeading } from '../components/shared/PageHeading'

type Tab = 'overview' | 'itinerary' | 'budget' | 'map' | 'agents'

const DAY_COLORS = ['#174D3B', '#C49A5A', '#2E8B68', '#0D3026', '#8B5E34', '#3B6E5C']

function isValidCoord(lat: unknown, lng: unknown): lat is number {
  return (
    typeof lat === 'number' &&
    typeof lng === 'number' &&
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= -90 &&
    lat <= 90 &&
    lng >= -180 &&
    lng <= 180 &&
    !(lat === 0 && lng === 0)
  )
}

function RouteMap({ plan, selectedDay }: { plan: TripPlanResult; selectedDay: number | 'all' }) {
  const containerRef = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)

  const visibleRoutes = useMemo(
    () =>
      selectedDay === 'all'
        ? plan.route.daily_routes
        : plan.route.daily_routes.filter(r => r.day_number === selectedDay),
    [plan.route.daily_routes, selectedDay]
  )

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    if (mapRef.current) {
      mapRef.current.remove()
      mapRef.current = null
    }

    const hasRouteCenter = isValidCoord(plan.route.destination_lat, plan.route.destination_lng)
    const hasResearchCenter = isValidCoord(plan.research.destination_center_lat, plan.research.destination_center_lng)
    const centerLat = hasRouteCenter
      ? plan.route.destination_lat
      : hasResearchCenter
        ? plan.research.destination_center_lat
        : 20.5937
    const centerLng = hasRouteCenter
      ? plan.route.destination_lng
      : hasResearchCenter
        ? plan.research.destination_center_lng
        : 78.9629
    const map = L.map(el, { scrollWheelZoom: false }).setView([centerLat, centerLng], 12)
    mapRef.current = map

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    const bounds: [number, number][] = []

    visibleRoutes.forEach(dr => {
      const color = DAY_COLORS[(dr.day_number - 1) % DAY_COLORS.length]
      const latlngs: [number, number][] = []

      dr.ordered_stops.forEach((stop: RouteStop) => {
        if (!isValidCoord(stop.latitude, stop.longitude)) return
        const pt: [number, number] = [stop.latitude, stop.longitude]
        latlngs.push(pt)
        bounds.push(pt)

        L.circleMarker(pt, {
          radius: 8,
          color: '#FFFFFF',
          weight: 2,
          fillColor: color,
          fillOpacity: 0.95,
        })
          .bindPopup(
            `<strong>Day ${stop.day_number} · Stop ${stop.stop_order}: ${stop.place_name}</strong><br/>` +
              `${stop.time_slot} · ${stop.category}<br/>` +
              `<small>${stop.neighborhood} · ${stop.recommended_mode}</small>`
          )
          .addTo(map)
      })

      if (latlngs.length > 1) {
        L.polyline(latlngs, { color, weight: 3, opacity: 0.85, dashArray: '6 4' }).addTo(map)
      }
    })

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [36, 36], maxZoom: 14 })
    }

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [plan, visibleRoutes])

  return <div ref={containerRef} style={{ height: '420px', width: '100%', borderRadius: '18px', overflow: 'hidden', border: '1px solid var(--border)' }} />
}

export function TripDashboard() {
  const { id } = useParams<{ id: string }>()
  const tripIdParam = Number(id)
  const [plan, setPlan] = useState<TripPlanResult | null>(null)
  const [loading, setLoading] = useState(Boolean(tripIdParam))
  const [error, setError] = useState(tripIdParam ? '' : 'Invalid trip ID.')
  const [tab, setTab] = useState<Tab>('overview')
  const [mapDay, setMapDay] = useState<number | 'all'>('all')

  useEffect(() => {
    if (!tripIdParam) return
    const controller = new AbortController()
    fetchTripById(tripIdParam, controller.signal)
      .then(data => {
        setPlan(data)
        setError('')
      })
      .catch(err => {
        if (!controller.signal.aborted) {
          setError((err as Error).message || 'Could not load trip.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [tripIdParam])

  if (loading) {
    return (
      <div className="container page-shell">
        <div className="agent-card skeleton" style={{ minHeight: '280px' }}>
          <div /><div /><div />
        </div>
      </div>
    )
  }

  if (error || !plan) {
    return (
      <div className="container page-shell">
        <PageHeading eyebrow="TRIP DASHBOARD" title="Could not open this trip." description={error || 'Trip not found.'} />
        <Link className="button" to="/trips"><ArrowLeft size={16} /> Back to My Trips</Link>
      </div>
    )
  }

  const tripId = plan.trip_id ?? Number(id)
  const { request, research, budget, itinerary, route, agent_traces } = plan

  return (
    <div className="container page-shell">
      <div className="heading-with-action">
        <div>
          <Link className="text-link" to="/trips" style={{ marginBottom: '0.75rem', display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
            <ArrowLeft size={15} /> Back to My Trips
          </Link>
          <PageHeading
            eyebrow={`${request.origin} → ${research.destination_name} · ${request.num_days} DAYS · ${request.num_travellers} TRAVELERS`}
            title={itinerary.trip_title}
            description={itinerary.summary}
          />
        </div>
        <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
          <a className="button button-outline" href={getTripExportUrl(tripId, 'md')} download>
            <Download size={16} /> Markdown
          </a>
          <a className="button button-outline" href={getTripExportUrl(tripId, 'json')} download>
            <Download size={16} /> JSON
          </a>
          <button type="button" className="button" onClick={() => window.print()}>
            <Printer size={16} /> Print / PDF
          </button>
        </div>
      </div>

      <div className="trips-toolbar" style={{ marginBottom: '1.5rem' }}>
        <div className="tab-list" role="tablist" aria-label="Trip dashboard sections">
          {(
            [
              ['overview', 'Overview', Compass],
              ['itinerary', 'Itinerary', CalendarDays],
              ['budget', 'Budget (INR)', Wallet],
              ['map', 'Map & Routes', RouteIcon],
              ['agents', 'Agent Trace', Network],
            ] as const
          ).map(([key, label, Icon]) => (
            <button
              key={key}
              role="tab"
              aria-selected={tab === key}
              className={tab === key ? 'active' : ''}
              onClick={() => setTab(key)}
            >
              <Icon size={15} style={{ marginRight: '0.35rem' }} />
              {label}
            </button>
          ))}
        </div>
        <span className="badge">
          <Sparkles size={13} /> {plan.coordinator_status} · {plan.revisions_performed} revisions
        </span>
      </div>

      {tab === 'overview' && (
        <div style={{ display: 'grid', gap: '1.5rem' }}>
          <section className="form-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
              <div>
                <span className="eyebrow">DESTINATION BRIEF</span>
                <h2 style={{ margin: '0.25rem 0' }}>{research.destination_name}, {research.country_or_region}</h2>
              </div>
              <span className="badge">{dateLabel(request.start_date)} · {request.transport_preference} · {request.pacing}</span>
            </div>
            <p style={{ lineHeight: 1.7 }}>{research.overview}</p>
            <div className="review-sections" style={{ marginTop: '1.25rem' }}>
              <section>
                <dl>
                  <div><dt>Seasonal weather</dt><dd>{research.seasonal_weather_note}</dd></div>
                  <div><dt>Language & currency</dt><dd>{research.local_language_and_currency}</dd></div>
                  <div><dt>Coordinator summary</dt><dd>{plan.coordinator_summary}</dd></div>
                </dl>
              </section>
            </div>
          </section>

          <div className="trip-grid">
            <article className="trip-card">
              <div className="trip-card-top"><span className="badge"><MapPin size={12} /> TOP ATTRACTIONS</span></div>
              <h3>Places to explore</h3>
              <ul style={{ paddingLeft: '1.1rem', margin: '0.5rem 0', display: 'grid', gap: '0.5rem' }}>
                {research.famous_attractions.slice(0, 6).map((a, i) => (
                  <li key={i}>
                    <strong>{a.name}</strong> ({a.neighborhood}) — {a.best_time_of_day} · {money(a.estimated_entry_cost_inr_per_person)}/person
                  </li>
                ))}
              </ul>
            </article>

            <article className="trip-card">
              <div className="trip-card-top"><span className="badge"><Utensils size={12} /> DINING</span></div>
              <h3>Recommended restaurants</h3>
              <ul style={{ paddingLeft: '1.1rem', margin: '0.5rem 0', display: 'grid', gap: '0.5rem' }}>
                {research.recommended_restaurants.slice(0, 6).map((r, i) => (
                  <li key={i}>
                    <strong>{r.name}</strong> ({r.cuisine}, {r.price_tier}) — {money(r.estimated_cost_inr_per_person)}/person
                  </li>
                ))}
              </ul>
            </article>

            <article className="trip-card">
              <div className="trip-card-top"><span className="badge"><CheckCircle2 size={12} /> TIPS & PACKING</span></div>
              <h3>Good to know</h3>
              <ul style={{ paddingLeft: '1.1rem', margin: '0.5rem 0', display: 'grid', gap: '0.4rem' }}>
                {research.local_tips.slice(0, 4).map((tip, i) => <li key={i}>{tip}</li>)}
                {research.packing_suggestions.slice(0, 3).map((item, i) => <li key={`p-${i}`}><em>Pack:</em> {item}</li>)}
              </ul>
            </article>
          </div>
        </div>
      )}

      {tab === 'itinerary' && (
        <div style={{ display: 'grid', gap: '1.25rem' }}>
          {itinerary.days.map(day => (
            <section className="form-panel" key={day.day_number}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1rem' }}>
                <div>
                  <span className="eyebrow">{day.date_label} · {day.area_focus}</span>
                  <h2 style={{ margin: '0.2rem 0' }}>{day.theme_title}</h2>
                </div>
                <span className="badge">Est. Day Spend: {money(day.day_estimated_spend_inr)}</span>
              </div>

              <div style={{ display: 'grid', gap: '0.85rem' }}>
                {day.stops.map((stop, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: '1rem 1.15rem',
                      borderRadius: '14px',
                      background: 'var(--bg)',
                      border: '1px solid var(--border)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <strong>{stop.time_slot} · {stop.place_name}</strong>
                      <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                        {stop.category} · {stop.neighborhood} · {stop.duration_hours}h · {money(stop.estimated_cost_inr_per_person)}/person
                      </span>
                    </div>
                    <p style={{ margin: '0.45rem 0', fontSize: '0.94rem' }}>{stop.description}</p>
                    <small style={{ color: 'var(--text-muted)' }}>Transit: {stop.transport_note}</small>
                  </div>
                ))}
              </div>
              {day.day_notes && (
                <p style={{ margin: '0.85rem 0 0', fontSize: '0.9rem', color: 'var(--text-muted)' }}>
                  <em>Note:</em> {day.day_notes}
                </p>
              )}
            </section>
          ))}
        </div>
      )}

      {tab === 'budget' && (
        <div style={{ display: 'grid', gap: '1.5rem' }}>
          <div className="trip-grid">
            <article className="trip-card">
              <span className="eyebrow">TARGET BUDGET</span>
              <h2>{money(budget.total_budget_inr)}</h2>
              <p>User-specified ceiling</p>
            </article>
            <article className="trip-card">
              <span className="eyebrow">ESTIMATED TOTAL</span>
              <h2>{money(budget.estimated_total_inr)}</h2>
              <p>{budget.budget_tier} · {budget.is_within_budget ? 'Within budget' : 'Over target'}</p>
            </article>
            <article className="trip-card">
              <span className="eyebrow">PER PERSON / PER DAY</span>
              <h2>{money(budget.per_person_estimated_inr)}</h2>
              <p>{money(budget.per_day_estimated_inr)} per day</p>
            </article>
          </div>

          <section className="form-panel">
            <h2 style={{ marginTop: 0 }}>Category Breakdown</h2>
            <div style={{ display: 'grid', gap: '1rem' }}>
              {budget.category_breakdown.map(cat => {
                const maxVal = Math.max(cat.allocated_target_inr, cat.estimated_cost_inr, 1)
                const estPct = Math.min(100, Math.round((cat.estimated_cost_inr / maxVal) * 100))
                return (
                  <div key={cat.category} style={{ borderBottom: '1px solid var(--border)', paddingBottom: '0.85rem' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <strong>{cat.category}</strong>
                      <span>
                        Est. <strong>{money(cat.estimated_cost_inr)}</strong> / Target {money(cat.allocated_target_inr)}
                      </span>
                    </div>
                    <progress value={estPct} max={100} style={{ width: '100%', margin: '0.4rem 0' }} />
                    <small style={{ color: 'var(--text-muted)' }}>{cat.cost_driver} — {cat.notes}</small>
                  </div>
                )
              })}
            </div>
          </section>

          {(budget.cost_saving_tips.length > 0 || budget.budget_warnings.length > 0) && (
            <div className="trip-grid">
              {budget.cost_saving_tips.length > 0 && (
                <article className="trip-card">
                  <h3>Cost-Saving Tips</h3>
                  <ul style={{ paddingLeft: '1.1rem', display: 'grid', gap: '0.4rem' }}>
                    {budget.cost_saving_tips.map((t, i) => <li key={i}>{t}</li>)}
                  </ul>
                </article>
              )}
              {budget.budget_warnings.length > 0 && (
                <article className="trip-card">
                  <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                    <AlertTriangle size={18} /> Budget Advisories
                  </h3>
                  <ul style={{ paddingLeft: '1.1rem', display: 'grid', gap: '0.4rem' }}>
                    {budget.budget_warnings.map((w, i) => <li key={i}>{w}</li>)}
                  </ul>
                </article>
              )}
            </div>
          )}

          <p className="local-note">{budget.estimate_disclaimer}</p>
        </div>
      )}

      {tab === 'map' && (
        <div style={{ display: 'grid', gap: '1.5rem' }}>
          <section className="form-panel">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
              <div>
                <span className="eyebrow">SPATIAL ROUTE OPTIMIZATION</span>
                <h2 style={{ margin: '0.2rem 0' }}>
                  {route.origin_name} → {route.destination_name} ({route.intercity_distance_km.toFixed(0)} km)
                </h2>
              </div>
              <select
                aria-label="Filter map by day"
                value={mapDay}
                onChange={e => setMapDay(e.target.value === 'all' ? 'all' : Number(e.target.value))}
              >
                <option value="all">All Days</option>
                {route.daily_routes.map(dr => (
                  <option key={dr.day_number} value={dr.day_number}>Day {dr.day_number}: {dr.theme_title}</option>
                ))}
              </select>
            </div>
            <RouteMap plan={plan} selectedDay={mapDay} />
            <p style={{ marginTop: '1rem', color: 'var(--text-muted)' }}>{route.optimization_summary}</p>
          </section>

          {route.daily_routes
            .filter(dr => mapDay === 'all' || dr.day_number === mapDay)
            .map(dr => (
              <section className="form-panel" key={dr.day_number}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
                  <h3 style={{ margin: 0 }}>Day {dr.day_number}: {dr.theme_title}</h3>
                  <span className="badge">
                    {dr.total_distance_km.toFixed(1)} km · ~{dr.total_transit_mins} mins · {dr.recommended_local_transport}
                  </span>
                </div>
                <p style={{ color: 'var(--text-muted)', marginTop: 0 }}>{dr.route_rationale}</p>
                <div style={{ display: 'grid', gap: '0.5rem' }}>
                  {dr.ordered_stops.map(s => (
                    <div key={`${s.day_number}-${s.stop_order}`} style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', padding: '0.6rem 0.8rem', background: 'var(--bg)', borderRadius: '10px', border: '1px solid var(--border)' }}>
                      <span><strong>#{s.stop_order} {s.place_name}</strong> ({s.time_slot})</span>
                      <span style={{ fontSize: '0.86rem', color: 'var(--text-muted)' }}>
                        +{s.distance_from_prev_km.toFixed(1)} km · ~{s.estimated_transit_mins}m · {s.recommended_mode}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            ))}
        </div>
      )}

      {tab === 'agents' && (
        <section className="execution-panel">
          <div className="panel-heading">
            <h2>Multi-Agent Execution Trace</h2>
            <span className="badge">{agent_traces.length} steps · {plan.revisions_performed} revisions</span>
          </div>
          <div className="log-grid">
            {agent_traces.map((t, i) => (
              <section className="log-empty" key={i} style={{ textAlign: 'left', alignItems: 'flex-start' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', width: '100%' }}>
                  <strong>{t.agent_name}</strong>
                  <span className="badge">Pass {t.pass_number} · {(t.duration_ms / 1000).toFixed(1)}s</span>
                </div>
                <p style={{ margin: '0.5rem 0' }}>{t.summary}</p>
                <span>Status: {t.status}</span>
              </section>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
