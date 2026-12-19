import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useForm, useWatch, type FieldPath } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowLeft, ArrowRight, Check, Bookmark, Sparkles, MapPin, Leaf, Loader2 } from 'lucide-react'
import { tripSchema, emptyTrip, interests, transportOptions, accommodationOptions, today, type Trip, type PlanJobState } from '../types'
import { getDrafts, saveDraft } from '../services/storage'
import { fetchPlanJob, getSessionGeminiConfig, startPlanTrip } from '../services/api'
import { useSettings } from '../hooks/useSettings'
import { dateLabel, money } from '../utils/format'
import { PageHeading } from '../components/shared/PageHeading'

const steps = ['Destination', 'Travelers & budget', 'Your preferences', 'Review your trip']
const fieldLabels: Partial<Record<keyof Trip, string>> = {
  origin: 'Starting location',
  destination: 'Destination',
  departure: 'Departure date',
  returnDate: 'Return date',
  adults: 'Adults',
  children: 'Children',
  budget: 'Total trip budget (INR)',
}
const stepFields: FieldPath<Trip>[][] = [
  ['origin', 'destination', 'departure', 'returnDate'],
  ['adults', 'children', 'budget', 'group'],
  ['transport', 'accommodation', 'interests', 'pace'],
]

function computeNumDays(departure: string, returnDate: string): number {
  const start = Date.parse(departure)
  const end = Date.parse(returnDate)
  if (Number.isNaN(start) || Number.isNaN(end)) return 3
  const diff = Math.round((end - start) / (1000 * 60 * 60 * 24)) + 1
  return Math.max(1, Math.min(21, diff))
}

export function Planner() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const settings = useSettings()
  const [initial] = useState(() => {
    try {
      const draft = params.get('draft') ? getDrafts().find(d => d.id === params.get('draft')) : undefined
      return {
        trip: draft?.trip || {
          ...emptyTrip,
          origin: params.get('origin') || settings.origin,
          destination: params.get('destination') || '',
          departure: params.get('departure') || '',
          returnDate: params.get('returnDate') || '',
          adults: Math.min(30, Math.max(1, Number(params.get('adults')) || 1)),
          interests: settings.interests,
        },
        id: draft?.id,
        error: params.get('draft') && !draft ? 'This draft could not be found. You can start a new trip below.' : '',
      }
    } catch (error) {
      return { trip: emptyTrip, id: undefined, error: (error as Error).message }
    }
  })
  const draftId = useRef(initial.id || crypto.randomUUID())
  const [step, setStep] = useState(params.get('view') === 'true' ? 3 : 0)
  const [notice, setNotice] = useState(initial.error)
  const [jobId, setJobId] = useState<string | null>(null)
  const [jobState, setJobState] = useState<PlanJobState | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const { register, control, trigger, handleSubmit, getValues, formState: { errors } } = useForm<Trip>({
    resolver: zodResolver(tripSchema),
    defaultValues: initial.trip,
    mode: 'onTouched',
  })
  const values = useWatch({ control }) as Trip
  const fieldError = (name: keyof Trip) =>
    errors[name] ? <span id={`${name}-error`} className="field-error">{errors[name]?.message}</span> : null
  const attrs = (name: keyof Trip) => ({
    'aria-label': fieldLabels[name],
    'aria-invalid': !!errors[name],
    'aria-describedby': errors[name] ? `${name}-error` : undefined,
  })

  useEffect(() => {
    if (!jobId) return
    let active = true
    const controller = new AbortController()
    const timer = window.setInterval(async () => {
      try {
        const state = await fetchPlanJob(jobId, controller.signal)
        if (!active) return
        setJobState(state)
        if (state.status === 'completed' && state.trip_id) {
          window.clearInterval(timer)
          navigate(`/trips/${state.trip_id}`)
        } else if (state.status === 'failed') {
          window.clearInterval(timer)
          setJobId(null)
          setNotice(state.error || 'AI itinerary generation failed. Check your Gemini API key in Settings.')
        }
      } catch {
        // Keep polling unless aborted
      }
    }, 1200)
    return () => {
      active = false
      controller.abort()
      window.clearInterval(timer)
    }
  }, [jobId, navigate])

  function go(nextStep: number) {
    setStep(nextStep)
    setNotice('')
    requestAnimationFrame(() => heading.current?.focus())
  }

  async function next() {
    if (await trigger(stepFields[step], { shouldFocus: true })) go(step + 1)
  }

  function persist() {
    try {
      const trip = getValues()
      saveDraft({
        id: draftId.current,
        updatedAt: new Date().toISOString(),
        trip: {
          ...trip,
          adults: Number.isFinite(trip.adults) ? trip.adults : 1,
          children: Number.isFinite(trip.children) ? trip.children : 0,
          budget: Number.isFinite(trip.budget) ? trip.budget : 0,
        },
      })
      setNotice('Draft saved on this device. Find it anytime in My Trips.')
    } catch (error) {
      setNotice((error as Error).message)
    }
  }

  async function generateItinerary(trip: Trip) {
    setNotice('')
    const numDays = computeNumDays(trip.departure, trip.returnDate)
    const numTravellers = Math.max(1, Math.min(20, trip.adults + trip.children))
    const sessionGemini = getSessionGeminiConfig()
    try {
      const res = await startPlanTrip(
        {
          origin: trip.origin,
          destination: trip.destination,
          start_date: trip.departure,
          num_days: numDays,
          num_travellers: numTravellers,
          total_budget_inr: Math.max(100, trip.budget),
          preferences: trip.interests,
          transport_preference: trip.transport,
          pacing: trip.pace,
          extra_notes: `Travel group: ${trip.group} (${trip.adults} adults, ${trip.children} children). Preferred stay: ${trip.accommodation}.`,
        },
        sessionGemini.model,
        sessionGemini.apiKey
      )
      setJobId(res.job_id)
      setJobState({
        job_id: res.job_id,
        status: 'running',
        current_stage: 'Research Agent',
        message: 'Starting SmartTrip 5-agent planning pipeline...',
        progress_pct: 5,
        events: [],
        trip_id: null,
        error: null,
      })
    } catch (err) {
      setNotice((err as Error).message || 'Could not reach the SmartTrip backend.')
    }
  }

  const isGenerating = jobId !== null

  return (
    <div className="container page-shell">
      <PageHeading
        eyebrow="MAKE IT YOUR JOURNEY"
        title="Where shall we go?"
        description="A few thoughtful details are all it takes to begin."
      />
      <div className="planner-layout">
        <div className="planner-main">
          <ol className="progress-steps">
            {steps.map((label, i) => (
              <li
                key={label}
                className={i === step ? 'current' : i < step ? 'complete' : ''}
                aria-current={i === step ? 'step' : undefined}
              >
                <span>{i < step ? <Check size={15} /> : `0${i + 1}`}</span>
                <small>{label}</small>
              </li>
            ))}
          </ol>

          <form
            className="form-panel"
            noValidate
            onSubmit={e => {
              if (step < 3) {
                e.preventDefault()
                void next()
              } else {
                void handleSubmit(
                  data => void generateItinerary(data),
                  validationErrors => {
                    setNotice('Some details need attention. Please check the highlighted fields.')
                    setStep(Math.max(0, stepFields.findIndex(fields => fields.some(field => field in validationErrors))))
                  }
                )(e)
              }
            }}
          >
            <div className="form-step-heading">
              <span className="eyebrow">STEP 0{step + 1} OF 04</span>
              <h2 tabIndex={-1} ref={heading}>
                {[
                  'Every journey begins somewhere.',
                  'Good company. A comfortable budget.',
                  'A trip that feels like you.',
                  'Your next chapter, at a glance.',
                ][step]}
              </h2>
              <p>
                {[
                  'Choose your starting point and the place calling your name.',
                  'Tell us who’s coming along and what you’d like to spend.',
                  'The little things make the biggest difference.',
                  'Review your preferences and launch the 5-agent AI planner.',
                ][step]}
              </p>
            </div>

            {step === 0 && (
              <div className="form-grid">
                <label>
                  Starting location
                  <input {...register('origin')} {...attrs('origin')} placeholder="e.g. Bengaluru" maxLength={100} autoComplete="address-level2" />
                  {fieldError('origin')}
                </label>
                <label>
                  Destination
                  <input {...register('destination')} {...attrs('destination')} placeholder="e.g. Munnar, Kerala" maxLength={100} />
                  {fieldError('destination')}
                </label>
                <label>
                  Departure date
                  <input {...register('departure')} {...attrs('departure')} type="date" min={today()} />
                  {fieldError('departure')}
                </label>
                <label>
                  Return date
                  <input {...register('returnDate')} {...attrs('returnDate')} type="date" min={values.departure || today()} />
                  {fieldError('returnDate')}
                </label>
                <div className="form-hint full-span">
                  <Leaf size={17} />
                  <span>A day trip or a longer escape up to 21 days? Both are welcome.</span>
                </div>
              </div>
            )}

            {step === 1 && (
              <div className="form-grid">
                <label>
                  Adults
                  <input type="number" min="1" max="30" {...register('adults', { valueAsNumber: true })} {...attrs('adults')} />
                  {fieldError('adults')}
                </label>
                <label>
                  Children
                  <input type="number" min="0" max="30" {...register('children', { valueAsNumber: true })} {...attrs('children')} />
                  {fieldError('children')}
                </label>
                <label>
                  Total trip budget (INR)
                  <input type="number" min="100" max="100000000" {...register('budget', { valueAsNumber: true })} {...attrs('budget')} />
                  {fieldError('budget')}
                </label>
                <div className="budget-preview">
                  <span>ESTIMATED BUDGET PER PERSON</span>
                  <strong>{money(values.budget / Math.max(1, values.adults + values.children))}</strong>
                  <small>Based on all adults and children</small>
                </div>
                <fieldset className="full-span">
                  <legend>Who are you traveling with?</legend>
                  <div className="choice-row">
                    {['Solo', 'Couple', 'Family', 'Friends', 'Group'].map(v => (
                      <label className="choice" key={v}>
                        <input type="radio" value={v} {...register('group')} />
                        <span>{v}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              </div>
            )}

            {step === 2 && (
              <div className="preference-fields">
                <fieldset>
                  <legend>Preferred transportation</legend>
                  <div className="choice-row">
                    {transportOptions.map(v => (
                      <label className="choice" key={v}>
                        <input type="radio" value={v} {...register('transport')} />
                        <span>{v}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
                <fieldset>
                  <legend>Your kind of stay</legend>
                  <div className="choice-row">
                    {accommodationOptions.map(v => (
                      <label className="choice" key={v}>
                        <input type="radio" value={v} {...register('accommodation')} />
                        <span>{v}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
                <fieldset>
                  <legend>
                    What draws you in? <small>Select all that inspire you</small>
                  </legend>
                  <div className="choice-row">
                    {interests.map(v => (
                      <label className="choice" key={v}>
                        <input type="checkbox" value={v} {...register('interests')} />
                        <span>{v}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
                <fieldset>
                  <legend>Your travel pace</legend>
                  <div className="choice-row">
                    {['Relaxed', 'Balanced', 'Packed'].map(v => (
                      <label className="choice" key={v}>
                        <input type="radio" value={v} {...register('pace')} />
                        <span>{v}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              </div>
            )}

            {step === 3 && (
              <div className="review-sections">
                <section>
                  <div className="review-title">
                    <h3>The journey</h3>
                    <button type="button" className="text-link" onClick={() => go(0)} disabled={isGenerating}>Edit destination</button>
                  </div>
                  <dl>
                    <div><dt>Starting location</dt><dd>{values.origin || 'Not set'}</dd></div>
                    <div><dt>Destination</dt><dd>{values.destination || 'Not set'}</dd></div>
                    <div><dt>Departure</dt><dd>{dateLabel(values.departure)}</dd></div>
                    <div><dt>Return</dt><dd>{dateLabel(values.returnDate)} ({computeNumDays(values.departure, values.returnDate)} days)</dd></div>
                  </dl>
                </section>
                <section>
                  <div className="review-title">
                    <h3>The company & budget</h3>
                    <button type="button" className="text-link" onClick={() => go(1)} disabled={isGenerating}>Edit travelers</button>
                  </div>
                  <dl>
                    <div><dt>Travelers</dt><dd>{values.adults} adults, {values.children} children · {values.group}</dd></div>
                    <div><dt>Total budget</dt><dd>{money(values.budget)}</dd></div>
                    <div><dt>Per person</dt><dd>{money(values.budget / Math.max(1, values.adults + values.children))}</dd></div>
                  </dl>
                </section>
                <section>
                  <div className="review-title">
                    <h3>The personal touches</h3>
                    <button type="button" className="text-link" onClick={() => go(2)} disabled={isGenerating}>Edit preferences</button>
                  </div>
                  <dl>
                    <div><dt>Transportation</dt><dd>{values.transport}</dd></div>
                    <div><dt>Accommodation</dt><dd>{values.accommodation}</dd></div>
                    <div><dt>Pace</dt><dd>{values.pace}</dd></div>
                    <div><dt>Interests</dt><dd>{values.interests.join(', ') || 'Open to possibilities'}</dd></div>
                  </dl>
                </section>

                {jobState ? (
                  <div className="execution-panel" style={{ marginTop: '1rem' }}>
                    <div className="panel-heading">
                      <h3 style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', margin: 0 }}>
                        <Loader2 size={18} className="spin" /> {jobState.current_stage}
                      </h3>
                      <span className="badge">{jobState.progress_pct}%</span>
                    </div>
                    <progress value={jobState.progress_pct} max={100} aria-label="AI planning progress" />
                    <p style={{ margin: '0.75rem 0 0', color: 'var(--text-muted)' }}>{jobState.message}</p>
                    {jobState.events.length > 0 && (
                      <ul style={{ margin: '0.75rem 0 0', paddingLeft: '1.2rem', fontSize: '0.88rem', color: 'var(--text-muted)' }}>
                        {jobState.events.slice(-4).map((ev, idx) => (
                          <li key={idx}><strong>{ev.stage}:</strong> {ev.message}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ) : (
                  <div className="info-banner">
                    <Sparkles size={19} />
                    <span>
                      <strong>Ready for multi-agent planning.</strong> Five specialized Gemini AI agents will research, budget in INR, schedule, optimize routes, and audit your itinerary.
                    </span>
                  </div>
                )}
              </div>
            )}

            {notice && (
              <div className="notice" role="status">
                {notice}{' '}
                {notice.toLowerCase().includes('gemini') && <Link to="/settings">Check Gemini Settings</Link>}
              </div>
            )}

            <div className="form-actions">
              {step > 0 ? (
                <button type="button" className="button button-outline" onClick={() => go(step - 1)} disabled={isGenerating}>
                  <ArrowLeft size={16} /> Back
                </button>
              ) : (
                <Link className="text-link" to="/">Back to exploring</Link>
              )}
              <div>
                <button type="button" className="save-button" onClick={persist} disabled={isGenerating}>
                  <Bookmark size={16} /> Save Draft
                </button>
                <button type="submit" className="button" disabled={isGenerating}>
                  {step < 3 ? (
                    <>Next step <ArrowRight size={16} /></>
                  ) : isGenerating ? (
                    <>Planning with AI... <Loader2 size={16} className="spin" /></>
                  ) : (
                    <><Sparkles size={16} /> Generate AI Itinerary</>
                  )}
                </button>
              </div>
            </div>
          </form>
        </div>

        <aside className="planner-aside">
          <img src="/images/kodaikanal.jpg" alt="Misty lake in Kodaikanal" />
          <div>
            <span className="eyebrow">THE BEAUTY IS IN THE DETAILS</span>
            <h3>A journey that’s<br /><i>entirely yours.</i></h3>
            <p>Leave room for slow mornings, unexpected turns, and stories worth telling.</p>
            <hr />
            <span className="aside-location">
              <MapPin size={15} /> {values.destination || 'Your next favorite place'}
            </span>
            <p className="small">All prices shown are AI-generated INR estimates for planning purposes only.</p>
          </div>
        </aside>
      </div>
    </div>
  )
}
