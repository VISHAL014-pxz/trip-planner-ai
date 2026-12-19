import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getDrafts, saveDraft, deleteDraft, getSettings, saveSettings, clearData } from './storage'
import { defaultSettings, emptyTrip } from '../types'
let data: Map<string, string>
beforeEach(() => {
  data = new Map()
  vi.stubGlobal('localStorage', { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => data.set(k, v), removeItem: (k: string) => data.delete(k) })
  vi.stubGlobal('window', { dispatchEvent: vi.fn() })
})
describe('versioned local storage', () => {
  it('creates, reads, updates, and deletes drafts without duplicates', () => {
    const draft = { id: 'one', updatedAt: '2026-12-19', trip: emptyTrip }
    saveDraft(draft)
    expect(getDrafts()).toHaveLength(1)
    saveDraft({ ...draft, trip: { ...emptyTrip, destination: 'Munnar' } })
    expect(getDrafts()).toHaveLength(1)
    expect(getDrafts()[0].trip.destination).toBe('Munnar')
    deleteDraft('one')
    expect(getDrafts()).toEqual([])
  })
  it('persists settings and clears only TripMind keys', () => {
    localStorage.setItem('unrelated', 'keep')
    saveSettings({ ...defaultSettings, origin: 'Chennai', reducedMotion: true })
    expect(getSettings().origin).toBe('Chennai')
    clearData()
    expect(getSettings()).toEqual(defaultSettings)
    expect(localStorage.getItem('unrelated')).toBe('keep')
  })
  it('does not silently overwrite malformed data', () => {
    localStorage.setItem('tripmind.drafts.v1', '{broken')
    expect(() => getDrafts()).toThrow('Saved data could not be read')
  })
  it('reports storage quota errors', () => {
    vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => { throw new Error('QuotaExceededError') } })
    expect(() => saveDraft({ id: 'one', updatedAt: '', trip: emptyTrip })).toThrow('Unable to save')
  })
})
