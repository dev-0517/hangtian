<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api } from '../api'
import AnimatedNumber from './AnimatedNumber.vue'

const props = defineProps({ rocket: { type: Object, default: null }, rockets: { type: Array, default: () => [] } })
const r = computed(() => props.rocket || {})
const scene = ref(null)
const chart = ref(null)
const attitude = ref(null)
const logEl = ref(null)
const throttle = ref(1)
const throttleState = ref('')
const showConfig = ref(false)
const controlOpen = ref(true)
const selectedRocket = ref('')
const hover = ref(null)
const sceneZoom = ref(1)
const sceneOffset = ref(0)
const banner = ref('')
let dragStart = null
let bannerTimer = null
let throttleTimer = null

const config = reactive({
  stage1_fuel: 35000,
  stage2_fuel: 2500,
  stage1_thrust: 900000,
  time_scale: 8,
})

const stars = Array.from({ length: 70 }, (_, i) => ({
  x: (i * 137.5) % 100,
  y: (i * 61.8) % 70,
  s: i % 5 === 0 ? 1.6 : 0.8,
}))

// 低空云朵（屏幕相对位置），随高度升高淡出
const clouds = Array.from({ length: 9 }, (_, i) => ({
  x: (i * 29.7 + 8) % 100,
  y: 18 + (i * 17.3) % 48,
  s: 0.6 + (i % 3) * 0.22,
}))

// 不同型号火箭外观（body 主体 / accent 助推器与涂装）
const ROCKET_STYLES = {
  cz5: { body: '#eef3f7', accent: '#ff8a3c', nose: '#d9e6ef', boosters: 4 },
  cz5b: { body: '#f2f6f9', accent: '#3ce0ff', nose: '#d9e6ef', boosters: 0 },
  cz10b: { body: '#e8edf2', accent: '#2b3a4a', nose: '#c8d4de', boosters: 0 },
  f9: { body: '#f4f6f8', accent: '#2b3a4a', nose: '#2b3a4a', boosters: 0 },
  starship: { body: '#c9d2da', accent: '#8a97a3', nose: '#c9d2da', boosters: 0 },
  newglenn: { body: '#eef4fa', accent: '#3b82c4', nose: '#3b82c4', boosters: 0 },
}

const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
function mixColor(a, b, t) {
  const ar = a[0], ag = a[1], ab = a[2]
  return `rgb(${Math.round(ar + (b[0] - ar) * t)},${Math.round(ag + (b[1] - ag) * t)},${Math.round(ab + (b[2] - ab) * t)})`
}
// 天空颜色随高度从蓝天过渡到太空黑
function skyColors(altKm) {
  const stops = [
    [0, [86, 168, 224], [207, 232, 245]],
    [12, [70, 140, 200], [150, 200, 230]],
    [50, [20, 50, 92], [60, 110, 160]],
    [100, [3, 7, 17], [13, 36, 64]],
  ]
  let lo = stops[0], hi = stops[stops.length - 1]
  for (let i = 0; i < stops.length - 1; i++) {
    if (altKm >= stops[i][0] && altKm <= stops[i + 1][0]) { lo = stops[i]; hi = stops[i + 1]; break }
  }
  if (altKm >= 100) return [mixColor(stops[3][1], stops[3][1], 0), mixColor(stops[3][2], stops[3][2], 0)]
  const t = (altKm - lo[0]) / (hi[0] - lo[0])
  return [mixColor(lo[1], hi[1], t), mixColor(lo[2], hi[2], t)]
}

const tone = (value, warn, critical) => (value >= critical ? 'critical' : value >= warn ? 'warn' : 'ok')
const fuelTone = computed(() => {
  const v = r.value.fuelPct ?? 100
  return v < 10 ? 'critical' : v < 25 ? 'warn' : 'ok'
})
const phaseWarn = computed(() => ['DESCENT', 'LANDED', 'COAST'].includes(r.value.phase))

function eventClass(text) {
  if (/点火|分离/.test(text)) return 'cmd'
  if (/着陆|中止|异常|失败/.test(text)) return 'danger'
  if (/就绪|等待/.test(text)) return ''
  return 'info'
}

function showBanner(text) {
  banner.value = text
  clearTimeout(bannerTimer)
  bannerTimer = setTimeout(() => { banner.value = '' }, 2200)
}

function scrollLog() {
  nextTick(() => {
    if (logEl.value) logEl.value.scrollTop = logEl.value.scrollHeight
  })
}

watch(() => (r.value.events || []).length, scrollLog)
watch(() => [r.value.phase, r.value.stage], ([phase, stage], old) => {
  if (!old.length) return
  if (stage !== old[1]) showBanner(`级间分离 · ${stage} 级点火`)
  else if (phase === 'COAST') showBanner('二级燃尽 · 进入滑行段')
  else if (phase === 'DESCENT') showBanner('再入下降 · 注意姿态')
  else if (phase === 'LANDED') showBanner('飞行结束 · 已着陆')
})
watch(() => r.value.inOrbit, (now, old) => {
  if (now && !old) showBanner('突破卡门线 100km · 进入太空')
})

async function applyPreset(id) {
  selectedRocket.value = id
  await api('rocket/preset', { id })
}

function applyThrottle() {
  throttleState.value = '执行中'
  api('rocket/throttle', { value: throttle.value })
  clearTimeout(throttleTimer)
  throttleTimer = setTimeout(() => { throttleState.value = '' }, 700)
}

function setup(canvas) {
  if (!canvas) return null
  const dpr = window.devicePixelRatio || 1
  const rect = canvas.getBoundingClientRect()
  if (!rect.width) return null
  canvas.width = rect.width * dpr
  canvas.height = rect.height * dpr
  const ctx = canvas.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  return { ctx, w: rect.width, h: rect.height }
}

function drawScene() {
  const c = setup(scene.value)
  if (!c) return
  const { ctx, w, h } = c
  const d = r.value
  const altKm = (d.altitude || 0) / 1000
  const maxAlt = Math.max(20, Math.ceil(((d.apogee || 0) * 1.25) / 10) * 10)
  const ground = h * 0.86
  const top = h * 0.14
  const yOf = (km) => ground - (km / maxAlt) * (ground - top)
  const TAU = Math.PI * 2

  // 天空随高度从蓝天白云渐变为太空黑；星际可见度随高度增加
  const [skyTop, skyBottom] = skyColors(altKm)
  const sky = ctx.createLinearGradient(0, 0, 0, h)
  sky.addColorStop(0, skyTop)
  sky.addColorStop(1, skyBottom)
  ctx.fillStyle = sky
  ctx.fillRect(0, 0, w, h)

  const starAlpha = clamp((altKm - 12) / 45, 0, 1)
  if (starAlpha > 0) {
    stars.forEach((star, i) => {
      ctx.globalAlpha = starAlpha * (0.3 + 0.45 * Math.abs(Math.sin(Date.now() / 900 + i)))
      ctx.fillStyle = '#e8f6ff'
      ctx.fillRect((star.x / 100) * w, (star.y / 100) * h, star.s, star.s)
    })
    ctx.globalAlpha = 1
  }

  // 低空白云，随高度淡出
  const cloudAlpha = clamp(1 - altKm / 40, 0, 1)
  if (cloudAlpha > 0) {
    clouds.forEach((cl, i) => {
      const cx = (cl.x / 100) * w
      const cy = (cl.y / 100) * h
      const drift = (Date.now() / 40000 + i * 0.1) % 1
      const ox = cx + drift * 14 - 7
      const cw = 46 * cl.s
      const ch = 13 * cl.s
      ctx.globalAlpha = cloudAlpha * 0.5
      ctx.fillStyle = '#ffffff'
      ;[[0, 0, cw], [-cw * 0.28, 4, cw * 0.7], [cw * 0.3, 3, cw * 0.66]].forEach(([dx, dy, rw]) => {
        ctx.beginPath()
        ctx.ellipse(ox + dx, cy + dy, rw / 2, ch / 2 + Math.abs(dy) * 0.2, 0, 0, TAU)
        ctx.fill()
      })
    })
    ctx.globalAlpha = 1
  }

  ctx.lineWidth = 1
  ctx.font = '9px Consolas, monospace'
  ctx.setLineDash([2, 6])
  ctx.strokeStyle = 'rgba(90,180,230,0.045)'
  for (let i = 1; i < 10; i++) {
    const x = 42 + ((w - 54) * i) / 10
    ctx.beginPath(); ctx.moveTo(x, top); ctx.lineTo(x, ground); ctx.stroke()
  }
  ctx.setLineDash([])
  for (let i = 0; i <= 4; i++) {
    const km = (i / 4) * maxAlt
    const y = yOf(km)
    ctx.strokeStyle = 'rgba(90,180,230,0.10)'
    ctx.beginPath(); ctx.moveTo(42, y); ctx.lineTo(w - 12, y); ctx.stroke()
    ctx.fillStyle = 'rgba(140,190,220,0.55)'
    ctx.fillText(`${Math.round(km)}km`, 4, y + 3)
  }

  // 大气分层色带（左侧）+ 卡门线（100km）
  const layers = [[0, 12, '对流层', 'rgba(120,200,255,0.16)'], [12, 50, '平流层', 'rgba(90,160,230,0.10)'],
                  [50, 85, '中间层', 'rgba(70,110,190,0.09)'], [85, 100, '热层', 'rgba(60,80,160,0.08)']]
  layers.forEach(([lo, hi, , fill]) => {
    if (lo > maxAlt) return
    const y1 = yOf(Math.min(hi, maxAlt))
    const y0 = yOf(lo)
    ctx.fillStyle = fill
    ctx.fillRect(46, y1, 5, Math.max(1, y0 - y1))
  })
  if (maxAlt >= 90) {
    const ky = yOf(100)
    if (ky >= top - 4 && ky <= ground) {
      ctx.strokeStyle = 'rgba(255,171,74,0.55)'
      ctx.setLineDash([6, 4])
      ctx.beginPath(); ctx.moveTo(42, ky); ctx.lineTo(w - 12, ky); ctx.stroke()
      ctx.setLineDash([])
      ctx.fillStyle = 'rgba(255,171,74,0.9)'
      ctx.font = '9px Consolas, monospace'
      ctx.fillText('卡门线 · 100km 太空边界', 52, ky - 5)
    }
  }
  if (d.atmosphere && !d.atmosphere.in_space) {
    ctx.fillStyle = 'rgba(150,200,230,0.5)'
    ctx.font = '9px Consolas, monospace'
    ctx.fillText(`大气层 · ${d.atmosphere.name}`, 52, ground - 6)
  }

  if ((d.apogee || 0) > 0) {
    const ay = yOf(d.apogee)
    ctx.strokeStyle = 'rgba(255,171,74,0.42)'
    ctx.setLineDash([5, 4])
    ctx.beginPath(); ctx.moveTo(42, ay); ctx.lineTo(w - 12, ay); ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = 'rgba(255,171,74,0.9)'
    ctx.fillText(`APOGEE ${d.apogee.toFixed(1)} km`, 48, ay - 5)
  }

  ctx.fillStyle = '#08111c'
  ctx.fillRect(0, ground, w, h - ground)
  ctx.strokeStyle = 'rgba(60,224,255,0.35)'
  ctx.beginPath(); ctx.moveTo(0, ground); ctx.lineTo(w, ground); ctx.stroke()

  const x0 = w * 0.14
  const px = w * 0.52
  const py = yOf(altKm)
  ctx.fillStyle = 'rgba(140,190,220,0.5)'
  ctx.fillRect(x0 - 12, ground, 24, 3)
  ctx.font = '9px Consolas, monospace'
  ctx.fillText('LAUNCH', x0 - 19, ground + 14)

  const all = d.history || []
  const zoom = sceneZoom.value
  const count = Math.max(2, Math.ceil(all.length / zoom))
  const end = all.length - Math.round(sceneOffset.value * Math.max(0, all.length - count))
  const data = all.slice(Math.max(0, end - count), Math.min(all.length, end))
  const tNow = Math.max(1, data.length ? data[data.length - 1].t : 1)
  let lastX = px
  let lastY = py

  if (data.length > 1) {
    ctx.beginPath()
    data.forEach((p, i) => {
      lastX = x0 + Math.min(1, p.t / tNow) * (px - x0)
      lastY = yOf(p.alt)
      i ? ctx.lineTo(lastX, lastY) : ctx.moveTo(lastX, lastY)
    })
    ctx.strokeStyle = 'rgba(60,224,255,0.4)'
    ctx.lineWidth = 1.6
    ctx.stroke()
  }

  const atLatest = sceneOffset.value < 0.02
  if (atLatest) {
    ctx.strokeStyle = 'rgba(60,224,255,0.22)'
    ctx.setLineDash([3, 5])
    ctx.beginPath(); ctx.moveTo(px, ground); ctx.lineTo(px, py + 28); ctx.stroke()
    ctx.setLineDash([])

    if (d.running && (d.fuel || 0) > 0 && d.throttle > 0) {
      const flame = 16 + 22 * d.throttle
      const glow = ctx.createLinearGradient(0, py + 22, 0, py + 22 + flame)
      glow.addColorStop(0, 'rgba(255,230,150,0.95)')
      glow.addColorStop(0.4, 'rgba(255,150,60,0.7)')
      glow.addColorStop(1, 'rgba(255,80,40,0)')
      ctx.fillStyle = glow
      ctx.beginPath()
      ctx.moveTo(px - 5, py + 22)
      ctx.lineTo(px, py + 22 + flame)
      ctx.lineTo(px + 5, py + 22)
      ctx.closePath()
      ctx.fill()

      const t = Date.now() / 160
      const particles = Math.round(6 + 24 * d.throttle)
      for (let i = 0; i < particles; i++) {
        const life = (t + i * 0.137) % 1
        const seed = (i * 37.7) % 1
        ctx.globalAlpha = (1 - life) * 0.75
        ctx.fillStyle = i % 3 === 0 ? '#fff0b0' : '#ff8a3c'
        ctx.beginPath()
        ctx.arc(px + (seed - 0.5) * 12 * (0.4 + life), py + 22 + life * flame * 1.5, 0.8 + life * 1.5, 0, TAU)
        ctx.fill()
      }
      ctx.globalAlpha = 1
    }

    // 按型号绘制火箭（助推器 + 主体 + 整流罩）
    const style = ROCKET_STYLES[d.model] || ROCKET_STYLES.cz5
    const bw = 6
    if (style.boosters) {
      const side = style.boosters / 2
      for (let i = 1; i <= side; i++) {
        const off = 8 + (i - 1) * 6
        ;[-1, 1].forEach((dir) => {
          ctx.fillStyle = style.accent
          ctx.fillRect(px + dir * off - 2, py - 8, 4, 30)
          ctx.beginPath()
          ctx.moveTo(px + dir * off - 2, py - 8)
          ctx.lineTo(px + dir * off, py - 15)
          ctx.lineTo(px + dir * off + 2, py - 8)
          ctx.closePath(); ctx.fill()
        })
      }
    }
    ctx.fillStyle = style.body
    ctx.fillRect(px - bw / 2, py - 12, bw, 34)
    ctx.fillStyle = style.nose
    ctx.beginPath()
    ctx.moveTo(px - bw / 2, py - 12); ctx.lineTo(px, py - 26); ctx.lineTo(px + bw / 2, py - 12)
    ctx.closePath(); ctx.fill()
    ctx.fillStyle = style.accent
    ctx.fillRect(px - bw / 2, py + 8, bw, 3)
    ctx.fillStyle = '#9fc4da'
    ctx.beginPath()
    ctx.moveTo(px - bw / 2, py + 14); ctx.lineTo(px - 11, py + 24); ctx.lineTo(px - bw / 2, py + 24)
    ctx.moveTo(px + bw / 2, py + 14); ctx.lineTo(px + 11, py + 24); ctx.lineTo(px + bw / 2, py + 24)
    ctx.fill()

    // 载荷卫星：进入太空后从整流罩释放，漂浮在火箭旁
    if (d.inOrbit) {
      const sx = px + 26
      const sy = py - 14 + Math.sin(Date.now() / 700) * 3
      ctx.fillStyle = '#ffd479'
      ctx.fillRect(sx - 4, sy - 4, 8, 8)
      ctx.fillStyle = '#3ce0ff'
      ctx.fillRect(sx - 14, sy - 3, 8, 5)
      ctx.fillRect(sx + 6, sy - 3, 8, 5)
      ctx.strokeStyle = 'rgba(150,190,215,0.6)'
      ctx.lineWidth = 1
      ctx.beginPath(); ctx.moveTo(sx - 6, sy); ctx.lineTo(sx - 4, sy); ctx.moveTo(sx + 4, sy); ctx.lineTo(sx + 6, sy); ctx.stroke()
      ctx.fillStyle = 'rgba(255,212,121,0.85)'
      ctx.font = '9px Consolas, monospace'
      ctx.fillText('载荷 ' + (d.payload || '卫星'), sx - 14, sy - 10)
    }

    ctx.fillStyle = '#3ce0ff'
    ctx.font = '11px Consolas, monospace'
    ctx.fillText(`ALT ${altKm.toFixed(2)} km`, px + 20, py + 24)
    ctx.fillStyle = 'rgba(150,190,215,0.75)'
    ctx.fillText(`T+${(d.time || 0).toFixed(1)}s`, px + 20, py + 38)
  } else {
    ctx.fillStyle = '#3ce0ff'
    ctx.beginPath(); ctx.arc(lastX, lastY, 4, 0, TAU); ctx.fill()
    ctx.fillStyle = 'rgba(150,190,215,0.8)'
    ctx.font = '10px Consolas, monospace'
    ctx.fillText(`T+${(data.length ? data[data.length - 1].t : 0).toFixed(1)}s`, lastX + 8, lastY - 8)
  }

  // 分离残骸坠落：整流罩/一级箭体从分离高度自由下落
  const now = d.time || 0
  ;(d.debris || []).forEach((db, i) => {
    const dt = Math.max(0, now - db.t)
    const fallKm = Math.max(0, db.alt - 0.5 * 9.8 * dt * dt / 1000)
    if (fallKm <= 0 && db.alt > 0 && dt > 60) return
    const dx = x0 - 18 - i * 12
    const dy = yOf(fallKm)
    const spin = (dt / 8 + i) % (TAU)
    ctx.save()
    ctx.translate(dx, dy)
    ctx.rotate(spin * 0.6)
    ctx.fillStyle = db.kind === 'stage1' ? '#9fb4c4' : '#c8d6e0'
    ctx.fillRect(-2.5, -9, 5, 18)
    ctx.fillStyle = '#dce8f0'
    ctx.beginPath(); ctx.moveTo(-2.5, -9); ctx.lineTo(0, -14); ctx.lineTo(2.5, -9); ctx.closePath(); ctx.fill()
    ctx.restore()
    if (dt < 20) {
      ctx.globalAlpha = clamp(1 - dt / 20, 0, 1)
      ctx.fillStyle = 'rgba(255,171,74,0.9)'
      ctx.font = '8px Consolas, monospace'
      ctx.fillText(db.kind === 'stage1' ? '一级残骸' : '整流罩', dx - 16, dy + 18)
      ctx.globalAlpha = 1
    }
  })

  const hx = w - 130
  ctx.fillStyle = 'rgba(4,12,22,0.66)'
  ctx.fillRect(hx, 12, 118, 54)
  ctx.strokeStyle = 'rgba(60,224,255,0.22)'
  ctx.strokeRect(hx, 12, 118, 54)
  ctx.font = '10px Consolas, monospace'
  ctx.fillStyle = 'rgba(60,224,255,0.9)'
  ctx.fillText(`T+ ${(d.time || 0).toFixed(1)}s`, hx + 10, 29)
  ctx.fillStyle = '#d3e7f7'
  ctx.fillText(`ALT ${altKm.toFixed(2)} km`, hx + 10, 45)
  ctx.fillStyle = 'rgba(115,142,166,0.9)'
  ctx.fillText(`ZOOM x${zoom.toFixed(1)}`, hx + 10, 60)
}

function drawChart() {
  const c = setup(chart.value)
  if (!c) return
  const { ctx, w, h } = c
  const data = r.value.history || []
  const pad = { l: 38, r: 42, t: 16, b: 24 }
  const iw = w - pad.l - pad.r
  const ih = h - pad.t - pad.b
  const maxT = Math.max(30, data.length ? data[data.length - 1].t : 30)
  const maxAlt = Math.max(5, ...data.map((p) => p.alt))
  const maxVel = Math.max(100, ...data.map((p) => p.vel))
  const xOf = (t) => pad.l + (t / maxT) * iw
  const yOf = (v, scale) => pad.t + ih - (v / scale) * ih

  ctx.lineWidth = 1
  ctx.strokeStyle = 'rgba(90,180,230,0.08)'
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (i / 4) * ih
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke()
  }
  ctx.setLineDash([2, 6])
  ctx.strokeStyle = 'rgba(90,180,230,0.055)'
  for (let i = 1; i < 10; i++) {
    const x = pad.l + (i / 10) * iw
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ih); ctx.stroke()
  }
  ctx.setLineDash([])

  ctx.fillStyle = 'rgba(140,190,220,0.55)'
  ctx.font = '9px Consolas, monospace'
  ctx.fillText(`${maxAlt.toFixed(0)}km`, 3, pad.t + 7)
  ctx.fillText('0', 18, h - pad.b + 10)
  ctx.fillText(`${maxVel.toFixed(0)}m/s`, w - pad.r + 3, pad.t + 7)
  ctx.fillText(`${maxT.toFixed(0)}s`, w - pad.r + 3, h - 6)
  ctx.fillStyle = '#3ce0ff'; ctx.fillText('■ 高度', pad.l + 6, 10)
  ctx.fillStyle = '#ffab4a'; ctx.fillText('■ 速度', pad.l + 58, 10)

  if (data.length < 2) {
    ctx.strokeStyle = 'rgba(60,224,255,0.18)'
    ctx.setLineDash([4, 5])
    ctx.beginPath(); ctx.moveTo(pad.l, pad.t + ih); ctx.lineTo(w - pad.r, pad.t + ih); ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = 'rgba(115,142,166,0.85)'
    ctx.font = '11px Consolas, monospace'
    ctx.textAlign = 'center'
    ctx.fillText('等待发射数据', w / 2, pad.t + ih / 2)
    ctx.textAlign = 'left'
    return
  }

  function area(key, scale, fill) {
    ctx.beginPath()
    data.forEach((p, i) => {
      const x = xOf(p.t)
      const y = yOf(p[key], scale)
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.lineTo(xOf(data[data.length - 1].t), pad.t + ih)
    ctx.lineTo(pad.l, pad.t + ih)
    ctx.closePath()
    ctx.fillStyle = fill
    ctx.fill()
  }
  function line(key, scale, color) {
    ctx.beginPath()
    data.forEach((p, i) => {
      const x = xOf(p.t)
      const y = yOf(p[key], scale)
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.strokeStyle = color
    ctx.lineWidth = 1.8
    ctx.stroke()
  }
  area('alt', maxAlt, 'rgba(60,224,255,0.14)')
  area('vel', maxVel, 'rgba(255,171,74,0.07)')
  line('alt', maxAlt, '#3ce0ff')
  line('vel', maxVel, '#ffab4a')

  if (hover.value) {
    const p = hover.value
    const x = xOf(p.t)
    const ay = yOf(p.alt, maxAlt)
    const vy = yOf(p.vel, maxVel)
    ctx.strokeStyle = 'rgba(211,231,247,0.28)'
    ctx.setLineDash([3, 3])
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ih); ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = '#3ce0ff'; ctx.beginPath(); ctx.arc(x, ay, 3, 0, Math.PI * 2); ctx.fill()
    ctx.fillStyle = '#ffab4a'; ctx.beginPath(); ctx.arc(x, vy, 3, 0, Math.PI * 2); ctx.fill()
    const tx = Math.min(w - 124, Math.max(6, x + 10))
    const ty = Math.min(h - 62, Math.max(18, Math.min(ay, vy) - 32))
    ctx.fillStyle = 'rgba(4,12,22,0.94)'
    ctx.fillRect(tx, ty, 118, 56)
    ctx.strokeStyle = 'rgba(60,224,255,0.32)'
    ctx.strokeRect(tx, ty, 118, 56)
    ctx.font = '10px Consolas, monospace'
    ctx.fillStyle = 'rgba(60,224,255,0.95)'
    ctx.fillText(`T+ ${p.t.toFixed(1)}s`, tx + 8, ty + 16)
    ctx.fillStyle = '#d3e7f7'
    ctx.fillText(`ALT ${p.alt.toFixed(2)} km`, tx + 8, ty + 34)
    ctx.fillStyle = '#ffab4a'
    ctx.fillText(`VEL ${p.vel.toFixed(0)} m/s`, tx + 8, ty + 50)
  }
}

function drawAttitude() {
  const c = setup(attitude.value)
  if (!c) return
  const { ctx, w, h } = c
  const data = r.value.history || []
  const pad = { l: 30, r: 12, t: 12, b: 16 }
  const iw = w - pad.l - pad.r
  const ih = h - pad.t - pad.b
  const maxT = Math.max(30, data.length ? data[data.length - 1].t : 30)

  ctx.strokeStyle = 'rgba(90,180,230,0.10)'
  ctx.lineWidth = 1
  ctx.font = '9px Consolas, monospace'
  for (let i = 0; i <= 2; i++) {
    const y = pad.t + (i / 2) * ih
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke()
  }
  ctx.fillStyle = 'rgba(140,190,220,0.55)'
  ctx.fillText('90°', 3, pad.t + 7)
  ctx.fillText('0°', 12, h - pad.b + 8)
  ctx.fillStyle = '#3ce0ff'; ctx.fillText('■ 俯仰', pad.l + 4, 9)
  ctx.fillStyle = '#ffab4a'; ctx.fillText('■ 攻角', pad.l + 52, 9)

  if (data.length < 2) {
    ctx.fillStyle = 'rgba(115,142,166,0.85)'
    ctx.font = '10px Consolas, monospace'
    ctx.textAlign = 'center'
    ctx.fillText('等待姿态数据', w / 2, pad.t + ih / 2 + 4)
    ctx.textAlign = 'left'
    return
  }
  function line(key, scale, color) {
    ctx.beginPath()
    data.forEach((p, i) => {
      const x = pad.l + (p.t / maxT) * iw
      const y = pad.t + ih - (p[key] / scale) * ih
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.strokeStyle = color
    ctx.lineWidth = 1.6
    ctx.stroke()
  }
  line('pitch', 90, '#3ce0ff')
  line('aoa', 10, '#ffab4a')
}

function drawAll() { drawScene(); drawChart(); drawAttitude() }

function onChartMove(event) {
  const canvas = chart.value
  if (!canvas) return
  const rect = canvas.getBoundingClientRect()
  const x = event.clientX - rect.left
  const padL = 38
  const padR = 42
  const data = r.value.history || []
  if (!data.length || x < padL || x > rect.width - padR) {
    hover.value = null
    drawChart()
    return
  }
  const maxT = Math.max(30, data[data.length - 1].t)
  const t = ((x - padL) / (rect.width - padL - padR)) * maxT
  hover.value = data.reduce((a, b) => (Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a))
  drawChart()
}

function onChartLeave() { hover.value = null; drawChart() }
function onSceneWheel() {
  sceneZoom.value = Math.min(5, Math.max(1, sceneZoom.value * 1.25))
  drawScene()
}
function onSceneWheelDown() {
  sceneZoom.value = Math.min(5, Math.max(1, sceneZoom.value / 1.25))
  drawScene()
}
function onSceneDown(event) {
  dragStart = { x: event.clientX, offset: sceneOffset.value }
  scene.value?.setPointerCapture?.(event.pointerId)
}
function onSceneMove(event) {
  if (!dragStart || !scene.value) return
  const rect = scene.value.getBoundingClientRect()
  sceneOffset.value = Math.min(1, Math.max(0, dragStart.offset + ((event.clientX - dragStart.x) / rect.width) * 2))
  drawScene()
}
function onSceneUp() { dragStart = null }

watch(() => props.rocket, () => { drawAll(); scrollLog() })
onMounted(() => {
  nextTick(() => { drawAll(); scrollLog() })
  window.addEventListener('resize', drawAll)
})
onUnmounted(() => {
  window.removeEventListener('resize', drawAll)
  clearTimeout(bannerTimer)
  clearTimeout(throttleTimer)
})
</script>

<template>
  <div class="grid rocket-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title">发射控制</span>
          <div class="panel-head-actions">
            <span class="panel-tag">CTRL</span>
            <button class="panel-toggle" type="button" @click="controlOpen = !controlOpen">{{ controlOpen ? '收起' : '展开' }}</button>
          </div>
        </div>
        <div v-show="controlOpen" class="panel-body">
          <div class="field">
            <label>真实火箭预设 <b>{{ (rockets || []).length }} 款</b></label>
            <select class="select" v-model="selectedRocket" @change="applyPreset(selectedRocket)">
              <option value="" disabled>选择火箭型号...</option>
              <option v-for="rk in rockets || []" :key="rk.id" :value="rk.id">{{ rk.name }} · {{ rk.org }}</option>
            </select>
          </div>
          <button class="btn" @click="api('rocket/launch')">{{ r.running ? '暂停仿真' : (r.phase === 'LANDED' ? '重新点火' : '启动发射') }}</button>
          <div class="btn-row" style="margin-top:8px">
            <button class="btn ghost" @click="api('rocket/reset')">复位</button>
            <button class="btn danger" @click="api('mission/command', { command: 'ABORT' })">紧急中止</button>
          </div>
          <div class="field" style="margin-top:18px">
            <label>推力节流 <b>{{ Math.round(throttle * 100) }}%</b><span class="throttle-state">{{ throttleState }}</span></label>
            <input type="range" min="0" max="1" step="0.01" v-model.number="throttle" @input="throttleState = '调整中'" @change="applyThrottle" />
          </div>
          <button class="btn ghost" @click="showConfig = !showConfig">{{ showConfig ? '收起参数' : '调整火箭参数' }}</button>
          <div v-if="showConfig" style="margin-top:12px">
            <div class="field"><label>一级燃料 kg</label><input type="number" v-model.number="config.stage1_fuel" /></div>
            <div class="field"><label>二级燃料 kg</label><input type="number" v-model.number="config.stage2_fuel" /></div>
            <div class="field"><label>一级推力 N</label><input type="number" v-model.number="config.stage1_thrust" /></div>
            <div class="field"><label>时间倍率</label><input type="number" v-model.number="config.time_scale" /></div>
            <button class="btn" @click="api('rocket/reset', config)">应用并重启</button>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head"><span class="panel-title">飞行事件</span><span class="panel-tag">EVENT LOG</span></div>
        <div class="panel-body">
          <div class="log" ref="logEl">
            <div v-for="(e, i) in r.events || []" :key="i" class="log-line" :class="eventClass(e.text)">
              <span class="t">T+{{ e.t.toFixed(1) }}</span><span>{{ e.text }}</span>
            </div>
            <div v-if="!(r.events || []).length" class="log-empty">◌ 等待发射指令</div>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title">ASCENT TRAJECTORY</span>
          <span class="phase" :class="{ warn: phaseWarn }">{{ r.phase || 'READY' }}</span>
        </div>
        <div class="panel-body" style="padding:8px">
          <div class="scene-wrap">
            <canvas ref="scene" class="scene-canvas" @wheel.prevent="event => event.deltaY < 0 ? onSceneWheel() : onSceneWheelDown()" @pointerdown="onSceneDown" @pointermove="onSceneMove" @pointerup="onSceneUp" @pointerleave="onSceneUp"></canvas>
            <div v-if="banner" class="phase-banner">{{ banner }}</div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">飞行曲线</span><span class="panel-tag">TELEMETRY</span></div>
        <div class="panel-body" style="padding:8px">
          <canvas ref="chart" class="chart-canvas" @mousemove="onChartMove" @mouseleave="onChartLeave"></canvas>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">实时遥测</span><span class="panel-tag">LIVE</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat wide"><div class="stat-label">Altitude 高度</div><div class="stat-value cyan"><AnimatedNumber :value="r.altitude || 0" :digits="0" /><span class="stat-unit">m</span></div></div>
            <div class="stat"><div class="stat-label">Velocity</div><div class="stat-value" :class="tone(r.mach || 0, 0.8, 1.2)"><AnimatedNumber :value="r.velocity || 0" :digits="0" /><span class="stat-unit">m/s</span></div></div>
            <div class="stat"><div class="stat-label">Accel</div><div class="stat-value" :class="tone(r.accel || 0, 3, 5)"><AnimatedNumber :value="r.accel || 0" :digits="1" /><span class="stat-unit">g</span></div></div>
            <div class="stat"><div class="stat-label">Mach</div><div class="stat-value" :class="tone(r.mach || 0, 0.8, 1.2)"><AnimatedNumber :value="r.mach || 0" :digits="2" /></div></div>
            <div class="stat"><div class="stat-label">动压 Q</div><div class="stat-value" :class="tone(r.dynamicPressure || 0, 28000, 45000)"><AnimatedNumber :value="r.dynamicPressure || 0" :digits="0" /><span class="stat-unit">Pa</span></div></div>
          </div>
          <div style="margin-top:14px">
            <div class="stat-label">当前级燃料 · {{ r.stage || 1 }} 级</div>
            <div class="bar"><div class="bar-fill" :class="fuelTone === 'ok' ? 'green' : fuelTone === 'warn' ? 'amber' : ''" :style="{ width: (r.fuelPct || 0) + '%', background: fuelTone === 'critical' ? 'var(--red)' : '' }"></div></div>
            <div style="display:flex;justify-content:space-between;margin-top:5px;font-family:var(--mono);font-size:10px;color:var(--muted)">
              <span>{{ (r.fuel || 0).toFixed(0) }} kg</span><span>{{ (r.fuelPct || 0).toFixed(1) }}%</span>
            </div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">飞行摘要</span><span class="panel-tag">SUMMARY</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat"><div class="stat-label">飞行时间</div><div class="stat-value small"><AnimatedNumber :value="r.time || 0" :digits="1" /><span class="stat-unit">s</span></div></div>
            <div class="stat"><div class="stat-label">最高点</div><div class="stat-value small"><AnimatedNumber :value="r.apogee || 0" :digits="1" /><span class="stat-unit">km</span></div></div>
            <div class="stat"><div class="stat-label">最大动压</div><div class="stat-value small"><AnimatedNumber :value="r.maxQ || 0" :digits="0" /><span class="stat-unit">Pa</span></div></div>
            <div class="stat"><div class="stat-label">节流</div><div class="stat-value small"><AnimatedNumber :value="Math.round((r.throttle || 0) * 100)" :digits="0" /><span class="stat-unit">%</span></div></div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">姿态角</span><span class="panel-tag">ATTITUDE</span></div>
        <div class="panel-body" style="padding:8px"><canvas ref="attitude" class="attitude-canvas"></canvas></div>
      </section>
    </div>
  </div>
</template>
