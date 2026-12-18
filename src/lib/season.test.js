import { describe, expect, it } from 'vitest'
import { snowSeason } from './season'

describe('snowSeason', () => {
  it.each([
    [new Date(2026, 10, 30), false], // November 30
    [new Date(2026, 11, 1), true], // December 1st
    [new Date(2026, 11, 31, 23, 59), true],
    [new Date(2027, 0, 1), true],
    [new Date(2027, 0, 15, 23, 0), true], // mid-January
    [new Date(2027, 0, 16), false],
    [new Date(2027, 6, 14), false],
  ])('%s: %s', (date, expected) => {
    expect(snowSeason(date)).toBe(expected)
  })
})
