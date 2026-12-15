import { useEffect, useRef } from 'react'

const COLOR = { LOW: '#64b9a7', MEDIUM: '#e9ae54', HIGH: '#ff7153' }

function mark(context, level, x, y) {
  context.beginPath()
  if (level === 'HIGH') {
    context.moveTo(x, y - 7)
    context.lineTo(x + 7, y + 6)
    context.lineTo(x - 7, y + 6)
    context.closePath()
  } else if (level === 'MEDIUM') {
    context.moveTo(x, y - 7)
    context.lineTo(x + 7, y)
    context.lineTo(x, y + 7)
    context.lineTo(x - 7, y)
    context.closePath()
  } else {
    context.arc(x, y, 5, 0, 2 * Math.PI)
  }
  context.fill()
}

function render(canvas, bounds, config, tracks, focus, sweep, angle) {
  const { width, height } = bounds
  if (width < 1 || height < 1) return
  const dpi = window.devicePixelRatio || 1
  const bufferWidth = Math.round(width * dpi)
  const bufferHeight = Math.round(height * dpi)
  if (canvas.width !== bufferWidth || canvas.height !== bufferHeight) {
    canvas.width = bufferWidth
    canvas.height = bufferHeight
  }
  const ctx = canvas.getContext('2d')
  ctx.setTransform(dpi, 0, 0, dpi, 0, 0)
  ctx.fillStyle = '#151411'
  ctx.fillRect(0, 0, width, height)
  const ox = width * .5
  const oy = height * .505
  const grid = Math.min(width, height) / 14
  const radius = grid * 5.7
  const scale = Math.min((width - 100) / config.width, (height - 68) / config.height)
  const plot = ([x, y]) => [ox + (x - config.width / 2) * scale, oy + (y - config.height / 2) * scale]

  ctx.fillStyle = '#d6c7aa0a'
  for (let index = 0; index < Math.floor(width * height / 160); index++) {
    ctx.fillRect((index * 887.371) % width, (index * 617.839) % height, 1, 1)
  }

  ctx.lineWidth = 1
  ctx.strokeStyle = '#26231e'
  ctx.beginPath()
  for (let x = ox % grid; x < width; x += grid) {
    ctx.moveTo(x, 0)
    ctx.lineTo(x, height)
  }
  for (let y = oy % grid; y < height; y += grid) {
    ctx.moveTo(0, y)
    ctx.lineTo(width, y)
  }
  ctx.stroke()

  ctx.strokeStyle = '#464032'
  for (const factor of [.25, .5, .75, 1]) {
    ctx.beginPath()
    ctx.arc(ox, oy, radius * factor, 0, 2 * Math.PI)
    ctx.stroke()
  }
  ctx.strokeStyle = '#574e3d'
  ctx.beginPath()
  ctx.moveTo(ox - radius, oy)
  ctx.lineTo(ox + radius, oy)
  ctx.moveTo(ox, oy - radius)
  ctx.lineTo(ox, oy + radius)
  ctx.stroke()

  ctx.font = '11px "JetBrains Mono", monospace'
  ctx.fillStyle = '#a69b85'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  for (let degree = 0; degree < 360; degree += 5) {
    const theta = (degree - 90) * Math.PI / 180
    const inner = radius - (degree % 30 === 0 ? 8 : 3)
    ctx.beginPath()
    ctx.moveTo(ox + inner * Math.cos(theta), oy + inner * Math.sin(theta))
    ctx.lineTo(ox + radius * Math.cos(theta), oy + radius * Math.sin(theta))
    ctx.stroke()
    if (degree % 30 === 0) {
      ctx.fillText(String(degree).padStart(3, '0'),
        ox + (radius + 15) * Math.cos(theta), oy + (radius + 15) * Math.sin(theta))
    }
  }

  for (const zone of config.zones) {
    const corners = zone.polygon.map(plot)
    const hot = [focus, ...tracks].some(track => track?.zone_id === zone.id && track.alert_level === 'HIGH')
    const polygon = new Path2D()
    corners.forEach(([x, y], i) => i ? polygon.lineTo(x, y) : polygon.moveTo(x, y))
    polygon.closePath()
    ctx.fillStyle = hot ? '#ff71531c' : '#bca07418'
    ctx.fill(polygon)
    ctx.save()
    ctx.clip(polygon)
    ctx.strokeStyle = hot ? '#ff715348' : '#bca07442'
    ctx.beginPath()
    for (let x = -height; x < width + height; x += 7) {
      ctx.moveTo(x, height)
      ctx.lineTo(x + height, 0)
    }
    ctx.stroke()
    ctx.restore()
    ctx.strokeStyle = hot ? '#ff7153' : '#c5a77a'
    ctx.stroke(polygon)
    const [x, y] = corners[0]
    ctx.fillStyle = '#ebd6ae'
    ctx.textAlign = 'right'
    ctx.fillText(zone.name.toUpperCase(), x - 9, y - 8)
  }

  if (sweep) {
    ctx.strokeStyle = '#a2bcb440'
    ctx.beginPath()
    ctx.moveTo(ox, oy)
    ctx.lineTo(ox + radius * Math.cos(angle), oy + radius * Math.sin(angle))
    ctx.stroke()
  }

  for (const track of tracks) {
    const selected = focus?.track_id === track.track_id || track.alert_level === 'HIGH'
    ctx.strokeStyle = COLOR[track.alert_level]
    ctx.globalAlpha = selected ? .85 : .37
    ctx.lineWidth = selected ? 1.5 : 1
    ctx.beginPath()
    track.trail.forEach((p, i) => {
      const [x, y] = plot(p)
      if (i) ctx.lineTo(x, y)
      else ctx.moveTo(x, y)
    })
    ctx.stroke()
    ctx.globalAlpha = selected ? 1 : .7
    const [x, y] = plot(track.center)
    ctx.fillStyle = COLOR[track.alert_level]
    mark(ctx, track.alert_level, x, y)
    ctx.globalAlpha = 1
    ctx.textAlign = x > width - 75 ? 'right' : 'left'
    ctx.fillText(`T${String(track.track_id).padStart(2, '0')}`, x + (x > width - 75 ? -11 : 11), y - 9)
  }
  if (focus) {
    const [x, y] = plot(focus.center)
    ctx.strokeStyle = COLOR[focus.alert_level]
    ctx.fillStyle = COLOR[focus.alert_level]
    ctx.beginPath()
    ctx.arc(x, y, 13, 0, 2 * Math.PI)
    ctx.stroke()
    mark(ctx, focus.alert_level, x, y)
    ctx.textAlign = 'left'
    ctx.fillText(`${focus.alert_level} +${focus.replay_seconds.toFixed(2)}s`, x + 17, y + 15)
  }
}

const blank = { width: 640, height: 512, zones: [] }

export default function Plot({ config, tracks, focus, sweep }) {
  const ref = useRef(null)

  useEffect(() => {
    const canvas = ref.current
    const media = matchMedia('(prefers-reduced-motion: reduce)')
    let animation
    let last = 0
    let bounds = canvas.getBoundingClientRect()
    const paint = time => {
      if (time - last > 36 || !last) {
        render(canvas, bounds, config || blank, tracks, focus, sweep && !media.matches, time / 2000)
        last = time
      }
      if (sweep && !media.matches) animation = requestAnimationFrame(paint)
    }
    const redraw = () => {
      cancelAnimationFrame(animation)
      last = 0
      paint(performance.now())
    }
    const observer = new ResizeObserver(() => {
      bounds = canvas.getBoundingClientRect()
      redraw()
    })
    observer.observe(canvas)
    media.addEventListener('change', redraw)
    redraw()
    return () => {
      cancelAnimationFrame(animation)
      observer.disconnect()
      media.removeEventListener('change', redraw)
    }
  }, [config, tracks, focus, sweep])

  return <canvas ref={ref} aria-label="Plan view of replay tracks and restricted zones" role="img" />
}
