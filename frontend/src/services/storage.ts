import { z } from 'zod'
import { defaultSettings, settingsSchema, type Draft, type Settings } from '../types'

const keys = { drafts: 'tripmind.drafts.v1', settings: 'tripmind.settings.v1' }
// Drafts may be incomplete or have past dates; strict validation is performed before generation.
const draftTripSchema = z.object({
  origin: z.string(), destination: z.string(), departure: z.string(), returnDate: z.string(),
  adults: z.number().finite(), children: z.number().finite(), budget: z.number().finite(),
  group: z.enum(['Solo', 'Couple', 'Family', 'Friends', 'Group']),
  transport: z.enum(['Bus', 'Train', 'Flight', 'Car', 'No preference']),
  accommodation: z.enum(['Budget', 'Standard', 'Luxury', 'Hostel', 'No preference']),
  interests: settingsSchema.shape.interests, pace: z.enum(['Relaxed', 'Balanced', 'Packed']),
})
const draftsSchema = z.array(z.object({ id: z.string(), updatedAt: z.string(), trip: draftTripSchema }))
function read<T>(key: string, schema: z.ZodType<T>, fallback: T): T {
  const raw = localStorage.getItem(key)
  if (!raw) return fallback
  try { return schema.parse(JSON.parse(raw)) } catch { throw new Error('Saved data could not be read. Clear local data in Settings to reset it.') }
}
function write(key: string, value: unknown) {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { throw new Error('Unable to save. Browser storage may be full or disabled.') }
}
export const getDrafts = () => read(keys.drafts, draftsSchema, [])
export const saveDraft = (draft: Draft) => {
  const valid = draftsSchema.element.parse(draft)
  write(keys.drafts, [valid, ...getDrafts().filter(d => d.id !== draft.id)])
}
export const deleteDraft = (id: string) => write(keys.drafts, getDrafts().filter(d => d.id !== id))
export const getSettings = () => read(keys.settings, settingsSchema, defaultSettings)
export const saveSettings = (settings: Settings) => { write(keys.settings, settingsSchema.parse(settings)); window.dispatchEvent(new Event('tripmind:settings')) }
export const clearData = () => { Object.values(keys).forEach(key => localStorage.removeItem(key)); window.dispatchEvent(new Event('tripmind:settings')) }
