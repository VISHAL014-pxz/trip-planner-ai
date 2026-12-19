import axios from 'axios'
import { z } from 'zod'
import type {
  GeminiSettingsInfo,
  GeminiTestResult,
  PlanJobState,
  TripPlanResult,
  TripRequestPayload,
  TripSummary,
} from '../types'

const healthSchema = z.object({
  status: z.string(),
  database: z.string(),
  has_api_key: z.boolean().optional(),
  default_model: z.string().optional(),
})

const agentsSchema = z.object({
  agents: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      purpose: z.string(),
      status: z.enum(['Not Connected', 'Idle', 'Running', 'Completed', 'Failed']),
      implemented: z.boolean(),
      current_task: z.string().nullable(),
      duration_ms: z.number().nonnegative().nullable(),
    })
  ),
})

const apiBase = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const api = axios.create({ baseURL: apiBase, timeout: 15000 })

const GEMINI_SESSION_KEY = 'smarttrip.gemini.session.v1'

export type SessionGeminiConfig = {
  model: string
  apiKey: string
}

export function getSessionGeminiConfig(): SessionGeminiConfig {
  try {
    const raw = sessionStorage.getItem(GEMINI_SESSION_KEY)
    if (!raw) return { model: '', apiKey: '' }
    const parsed = JSON.parse(raw) as Partial<SessionGeminiConfig>
    return { model: parsed.model || '', apiKey: parsed.apiKey || '' }
  } catch {
    return { model: '', apiKey: '' }
  }
}

export function saveSessionGeminiConfig(config: SessionGeminiConfig): void {
  try {
    sessionStorage.setItem(GEMINI_SESSION_KEY, JSON.stringify(config))
  } catch {
    // Ignore sessionStorage failures
  }
}

export const fetchStatus = async (signal?: AbortSignal) => {
  const [health, agents] = await Promise.all([
    api.get<unknown>('/health', { signal }),
    api.get<unknown>('/agents/status', { signal }),
  ])
  return { health: healthSchema.parse(health.data), agents: agentsSchema.parse(agents.data).agents }
}

export const fetchGeminiSettings = async (signal?: AbortSignal): Promise<GeminiSettingsInfo> => {
  const res = await api.get<GeminiSettingsInfo>('/settings/gemini', { signal })
  return res.data
}

export const testGeminiConnection = async (model?: string, apiKey?: string): Promise<GeminiTestResult> => {
  const res = await api.post<GeminiTestResult>(
    '/settings/gemini/test',
    { model: model || undefined, api_key: apiKey || undefined },
    { timeout: 30000 }
  )
  return res.data
}

export const startPlanTrip = async (
  request: TripRequestPayload,
  model?: string,
  apiKey?: string
): Promise<{ job_id: string }> => {
  const res = await api.post<{ job_id: string }>('/trips/plan', {
    request,
    model: model || undefined,
    api_key: apiKey || undefined,
  })
  return res.data
}

export const fetchPlanJob = async (jobId: string, signal?: AbortSignal): Promise<PlanJobState> => {
  const res = await api.get<PlanJobState>(`/trips/jobs/${jobId}`, { signal })
  return res.data
}

export const fetchTrips = async (query = '', signal?: AbortSignal): Promise<TripSummary[]> => {
  const res = await api.get<{ trips: TripSummary[] }>('/trips', {
    params: query ? { q: query } : undefined,
    signal,
  })
  return res.data.trips
}

export const fetchTripById = async (tripId: number, signal?: AbortSignal): Promise<TripPlanResult> => {
  const res = await api.get<TripPlanResult>(`/trips/${tripId}`, { signal })
  return res.data
}

export const deleteTripById = async (tripId: number): Promise<void> => {
  await api.delete(`/trips/${tripId}`)
}

export const getTripExportUrl = (tripId: number, format: 'md' | 'json'): string =>
  `${apiBase}/trips/${tripId}/export?format=${format}`
