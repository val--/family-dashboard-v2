import { memo } from 'react'

const FLAKES = 40

// A small fixed pseudo-random sequence: the flakes keep their places across renders (the screensaver
// renders every second) and the layout is the same on every load
function random(seed) {
  const x = Math.sin(seed * 9301 + 49297) * 233280
  return x - Math.floor(x)
}

const flakes = Array.from({ length: FLAKES }, (_, i) => ({
  left: random(i + 1) * 100, // % of the width
  size: 2 + random(i + 101) * 4, // px
  fall: 9 + random(i + 201) * 10, // seconds to cross the screen
  delay: -random(i + 301) * 19, // already spread over the screen when it appears
  sway: 8 + random(i + 401) * 22, // px of drift left and right
  swayTime: 3 + random(i + 501) * 3,
  opacity: 0.25 + random(i + 601) * 0.45,
}))

// Snow falling over the screensaver (December to mid-January, see lib/season.js): pure CSS transforms,
// light on the Pi's GPU; never in the way of a tap
function Snowfall() {
  return (
    <div className="pointer-events-none absolute inset-0 z-20 overflow-hidden" aria-hidden="true">
      {flakes.map((f, i) => (
        <div
          key={i}
          className="absolute top-0 animate-snow-fall"
          style={{ left: `${f.left}%`, animationDuration: `${f.fall}s`, animationDelay: `${f.delay}s` }}
        >
          <div className="animate-snow-sway" style={{ '--sway': `${f.sway}px`, animationDuration: `${f.swayTime}s` }}>
            <div className="rounded-full bg-white" style={{ width: f.size, height: f.size, opacity: f.opacity }} />
          </div>
        </div>
      ))}
    </div>
  )
}

export default memo(Snowfall)
