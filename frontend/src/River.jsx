import { useEffect, useRef } from 'react'

/* The hero picture: 700 real, model-scored test payments flowing through the gate.
   Position after the gate is the model's decision; size is the amount. */
export default function River({ data, onPass }) {
  const ref = useRef(null)
  useEffect(() => {
    if (!data) return
    const cv = ref.current, g = cv.getContext('2d'), still = matchMedia('(prefers-reduced-motion: reduce)').matches
    let W, H, id = 0, back, seen = true, hot = null, last = -1e9
    const rnd = i => { const x = Math.sin(i * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x) }
    const pts = data.tx.map(([amt, s], i) => ({ s, amt, lane: rnd(i) * 2 - 1, off: rnd(i + 9e3), v: .75 + rnd(i + 5e3) * .5, r: 1 + Math.min(4.2, Math.log10(1 + amt) * 1.15),
      k: s >= data.limits.block ? 2 : s >= data.limits.verify ? 1 : 0 }))
    const COL = ['159,220,220', '255,240,214', '255,112,84']
    const gate = () => .5
    const mid = x => H * (W < 900 ? .68 : .64) + Math.sin(x * 5.2 + .6) * H * .07 - x * H * .05
    const end = [-.1, .15, .36]
    const y = (p, x) => {
      const wide = H * (W < 900 ? .1 : .17) * (1 - .75 * Math.min(1, x / gate())), G = gate()
      if (x <= G) return mid(x) + p.lane * wide
      const t = (x - G) / (1 - G), e = t * t * (3 - 2 * t), sc = W < 900 ? .34 : .62
      return mid(G) + p.lane * H * (.05 + e * [.13, .05, .03][p.k] * sc) + e * end[p.k] * H * sc
    }
    const paintBack = () => {
      back = document.createElement('canvas'); back.width = cv.width; back.height = cv.height
      const b = back.getContext('2d'); b.scale(cv.width / W, cv.height / H)
      let q = b.createLinearGradient(0, 0, W, H); q.addColorStop(0, '#071e26'); q.addColorStop(.55, '#0d3f4a'); q.addColorStop(1, '#0a2c36'); b.fillStyle = q; b.fillRect(0, 0, W, H)
      q = b.createRadialGradient(W * gate(), mid(gate()), 0, W * gate(), mid(gate()), W * .5); q.addColorStop(0, 'rgba(120,214,214,.34)'); q.addColorStop(1, 'rgba(120,214,214,0)'); b.fillStyle = q; b.fillRect(0, 0, W, H)
      // current lines: the three channels
      for (let i = 0; i < 74; i++) {
        const k = i < 50 ? 0 : i < 64 ? 1 : 2, p = { k, lane: rnd(i + 77) * 2 - 1 }
        b.beginPath(); for (let x = 0; x <= 1.001; x += .01) b.lineTo(x * W, y(p, x))
        b.strokeStyle = `rgba(${COL[k]},${k ? .17 : .13})`; b.lineWidth = .6 + rnd(i) * 1.5; b.stroke()
      }
      const gx = W * gate(), gy = mid(gate()), h = H * (W < 900 ? .075 : .13)
      b.lineWidth = 1.5; for (const [d, a] of [[0, .9], [9, .35], [20, .15]]) { b.strokeStyle = `rgba(214,244,242,${a})`; b.beginPath(); b.ellipse(gx, gy, h * .3 + d, h + d, 0, 0, 7); b.stroke() }
    }
    const draw = t => {
      g.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0); g.drawImage(back, 0, 0, W, H)
      for (const p of pts) {
        const x = (p.off + t * .000022 * p.v) % 1
        // now and then, follow one payment through the gate and report its decision
        if (p.x < gate() && x >= gate() && x < gate() + .05 && t - last > (p.k ? 1500 : 3200)) { hot = p; last = t; onPass(p) }
        p.x = x; if (p === hot && x > .97) hot = null
        const past = x > gate(), yy = y(p, x)
        const a = Math.min(1, x * 12, (1 - x) * 12) * (past ? .95 : .6), c = past ? COL[p.k] : COL[0]
        if (past && p.k) { g.fillStyle = `rgba(${c},${a * .2})`; g.beginPath(); g.arc(x * W, yy, p.r * (p.k === 2 ? 4.4 : 2.6), 0, 7); g.fill() }
        g.fillStyle = `rgba(${c},${a})`; g.beginPath(); g.arc(x * W, yy, p.r * (past && p.k === 2 ? 1.5 : 1), 0, 7); g.fill()
        if (p === hot) { g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.beginPath(); g.arc(x * W, yy, p.r + 8, 0, 7); g.stroke() }
      }
    }
    const loop = t => { draw(t); id = seen && !still ? requestAnimationFrame(loop) : 0 }
    const ro = new ResizeObserver(() => { const d = Math.min(1.5, devicePixelRatio || 1); W = cv.clientWidth; H = cv.clientHeight; if (!W) return; cv.width = W * d; cv.height = H * d; paintBack(); draw(performance.now()) })
    const io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen && !id && !still && W) id = requestAnimationFrame(loop) })
    onPass(pts.find(p => p.k === 2))
    ro.observe(cv); io.observe(cv)
    return () => { cancelAnimationFrame(id); id = 1; seen = false; ro.disconnect(); io.disconnect() }
  }, [data])
  return <canvas ref={ref} className="river" role="img" aria-label="Payments flowing through the model and splitting into approve, OTP and block" />
}
