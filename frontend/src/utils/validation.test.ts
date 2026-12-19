import { describe, expect, it } from 'vitest'
import { emptyTrip, tripSchema } from '../types'
const valid = { ...emptyTrip, origin: 'Bengaluru', destination: 'Munnar', departure: '2099-01-01', returnDate: '2099-01-05' }
describe('trip validation', () => {
  it('accepts complete preferences and same-day trips', () => {
    expect(tripSchema.safeParse(valid).success).toBe(true)
    expect(tripSchema.safeParse({ ...valid, returnDate: valid.departure }).success).toBe(true)
  })
  it.each([{ budget: 0 }, { budget: -1 }, { adults: 0 }, { children: -1 }, { adults: 1.5 }, { adults: 31 }, { destination: ' ' }, { departure: '2000-01-01' }, { returnDate: '2098-12-31' }, { departure: '2099-02-31' }])('rejects invalid constraints: %j', change => {
    expect(tripSchema.safeParse({ ...valid, ...change }).success).toBe(false)
  })
})
