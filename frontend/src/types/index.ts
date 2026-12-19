import { z } from 'zod'

export const interests = ['Adventure', 'Nature', 'Beaches', 'Mountains', 'Historical places', 'Food', 'Shopping', 'Wildlife', 'Spiritual', 'Photography'] as const
export const transportOptions = ['Bus', 'Train', 'Flight', 'Car', 'No preference'] as const
export const accommodationOptions = ['Budget', 'Standard', 'Luxury', 'Hostel', 'No preference'] as const
export const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const validDate = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value
export const tripSchema = z.object({
  origin: z.string().trim().min(2, 'Enter a starting location').max(100),
  destination: z.string().trim().min(2, 'Enter a destination').max(100),
  departure: z.string().refine(validDate, 'Choose a valid departure date').refine(v => v >= today(), 'Departure cannot be in the past'),
  returnDate: z.string().refine(validDate, 'Choose a valid return date'),
  adults: z.number().int().min(1, 'At least one adult is required').max(30),
  children: z.number().int().min(0).max(30),
  budget: z.number().positive('Enter a budget greater than zero').max(100000000),
  group: z.enum(['Solo', 'Couple', 'Family', 'Friends', 'Group']),
  transport: z.enum(transportOptions),
  accommodation: z.enum(accommodationOptions),
  interests: z.array(z.enum(interests)),
  pace: z.enum(['Relaxed', 'Balanced', 'Packed']),
}).refine(v => v.returnDate >= v.departure, { path: ['returnDate'], message: 'Return must be on or after departure' })
export type Trip = z.infer<typeof tripSchema>
export type Draft = { id: string; updatedAt: string; trip: Trip }
export const settingsSchema = z.object({
  name: z.string().max(80), origin: z.string().max(100),
  currency: z.enum(['INR', 'USD', 'EUR']),
  interests: z.array(z.enum(interests)), reducedMotion: z.boolean(),
})
export type Settings = z.infer<typeof settingsSchema>
export const defaultSettings: Settings = { name: '', origin: '', currency: 'INR', interests: [], reducedMotion: false }
export const emptyTrip: Trip = { origin: '', destination: '', departure: '', returnDate: '', adults: 1, children: 0, budget: 25000, group: 'Solo', transport: 'No preference', accommodation: 'No preference', interests: [], pace: 'Balanced' }
export type Agent = { id: string; name: string; purpose: string; status: 'Not Connected' | 'Idle' | 'Running' | 'Completed' | 'Failed'; implemented: boolean; current_task: string | null; duration_ms: number | null }
export type AgentEvent = { type: 'status' | 'tool_call' | 'decision' | 'replan'; agentId: string; timestamp: string; message: string }

export type TripRequestPayload = {
  origin: string
  destination: string
  start_date: string
  num_days: number
  num_travellers: number
  total_budget_inr: number
  preferences: string[]
  transport_preference: string
  pacing: string
  extra_notes: string
}

export type Attraction = {
  name: string
  category: string
  neighborhood: string
  description: string
  recommended_duration_hours: number
  estimated_entry_cost_inr_per_person: number
  best_time_of_day: string
  latitude: number
  longitude: number
  why_recommended: string
}

export type Restaurant = {
  name: string
  cuisine: string
  neighborhood: string
  signature_dishes: string
  price_tier: string
  estimated_cost_inr_per_person: number
  latitude: number
  longitude: number
}

export type Activity = {
  name: string
  category: string
  neighborhood: string
  description: string
  duration_hours: number
  estimated_cost_inr_per_person: number
  latitude: number
  longitude: number
}

export type DestinationResearch = {
  destination_name: string
  country_or_region: string
  overview: string
  seasonal_weather_note: string
  local_language_and_currency: string
  destination_center_lat: number
  destination_center_lng: number
  famous_attractions: Attraction[]
  recommended_restaurants: Restaurant[]
  suggested_activities: Activity[]
  local_tips: string[]
  packing_suggestions: string[]
}

export type BudgetCategoryBreakdown = {
  category: string
  allocated_target_inr: number
  estimated_cost_inr: number
  notes: string
  cost_driver: string
}

export type DailyBudgetEstimate = {
  day_number: number
  transport_inr: number
  accommodation_inr: number
  food_inr: number
  activities_inr: number
  total_inr: number
}

export type BudgetPlan = {
  total_budget_inr: number
  estimated_total_inr: number
  transport_inr: number
  accommodation_inr: number
  food_inr: number
  activities_inr: number
  contingency_buffer_inr: number
  remaining_or_shortfall_inr: number
  is_within_budget: boolean
  budget_tier: string
  per_person_estimated_inr: number
  per_day_estimated_inr: number
  category_breakdown: BudgetCategoryBreakdown[]
  daily_estimates: DailyBudgetEstimate[]
  estimate_disclaimer: string
  cost_saving_tips: string[]
  budget_warnings: string[]
}

export type ItineraryStop = {
  time_slot: string
  period: string
  place_name: string
  category: string
  neighborhood: string
  description: string
  duration_hours: number
  estimated_cost_inr_per_person: number
  latitude: number
  longitude: number
  transport_note: string
}

export type DayItinerary = {
  day_number: number
  date_label: string
  theme_title: string
  area_focus: string
  stops: ItineraryStop[]
  day_estimated_spend_inr: number
  day_notes: string
}

export type ItineraryPlan = {
  trip_title: string
  summary: string
  days: DayItinerary[]
  pacing_assessment: string
}

export type RouteStop = {
  day_number: number
  stop_order: number
  place_name: string
  category: string
  neighborhood: string
  time_slot: string
  latitude: number
  longitude: number
  distance_from_prev_km: number
  estimated_transit_mins: number
  recommended_mode: string
}

export type DailyRoute = {
  day_number: number
  theme_title: string
  total_distance_km: number
  total_transit_mins: number
  recommended_local_transport: string
  ordered_stops: RouteStop[]
  route_rationale: string
}

export type RoutePlan = {
  origin_name: string
  origin_lat: number
  origin_lng: number
  destination_name: string
  destination_lat: number
  destination_lng: number
  intercity_distance_km: number
  daily_routes: DailyRoute[]
  optimization_summary: string
}

export type AgentTraceEntry = {
  pass_number: number
  agent_name: string
  status: string
  duration_ms: number
  summary: string
  details: Record<string, unknown>
  timestamp: string
}

export type TripPlanResult = {
  trip_id: number | null
  request: TripRequestPayload
  research: DestinationResearch
  budget: BudgetPlan
  itinerary: ItineraryPlan
  route: RoutePlan
  coordinator_status: string
  coordinator_summary: string
  revisions_performed: number
  agent_traces: AgentTraceEntry[]
  created_at: string
}

export type TripSummary = {
  id: number
  origin: string
  destination: string
  start_date: string
  num_days: number
  num_travellers: number
  budget_inr: number
  estimated_cost_inr: number
  transport_preference: string
  preferences: string[]
  coordinator_status: string
  revisions_count: number
  created_at: string
}

export type PlanJobState = {
  job_id: string
  status: 'running' | 'completed' | 'failed'
  current_stage: string
  message: string
  progress_pct: number
  events: { timestamp: string; stage: string; message: string }[]
  trip_id: number | null
  error: string | null
}

export type GeminiSettingsInfo = {
  default_model: string
  supported_models: string[]
  has_env_key: boolean
}

export type GeminiTestResult = {
  ok: boolean
  message: string
  resolved_model: string | null
  available_models: string[]
}
