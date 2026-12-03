<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({
  galaxy: { type: Object, default: null },
  rocket: { type: Object, default: null },
})
const g = computed(() => props.galaxy || { planets: [], moon: {}, selected: 2, spacecraft: [] })
const r = computed(() => props.rocket || {})
const canvas = ref(null)

const zoom = ref(1)
const pan = ref({ x: 0, y: 0 })
const lockEarth = ref(false)
let dragStart = null

const stars = Array.from({ length: 260 }, (_, i) => ({
  x: (i * 137.508) % 100,
  y: (i * 73.137) % 100,
  s: i % 17 === 0 ? 1.8 : (i % 5 === 0 ? 1.2 : 0.7),
  p: i * 0.7,
}))

function setup(c) {
  if (!c) return null
  const dpr = window.devicePixelRatio || 1
  const rect = c.getBoundingClientRect()
  if (!rect.width) return null
  c.width = rect.width * dpr
  c.height = rect.height * dpr
  const ctx = c.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  return { ctx, w: rect.width, h: rect.height }
}

function draw() {
  const c = setup(canvas.value)
  if (!c) return
  const { ctx, w, h } = c
  const d = g.value
  const planets = d.planets || []
  const craft = d.spacecraft || []
  const earth = planets[2]
  const baseK = Math.min(w * 0.43, h * 0.88) / Math.sqrt(40)
  const k = baseK * zoom.value
  const cx = w / 2
  const cy = h / 2
  // 锁定地球时平移坐标，使地球居中
  const ex = lockEarth.value && earth ? earth.x : 0
  const ey = lockEarth.value && earth ? earth.y : 0
  const sx = (x) => cx + pan.value.x + (x - ex) * k
  const sy = (y) => cy + pan.value.y + (y - ey) * k * 0.5

  const bg = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.max(w, h) * 0.75)
  bg.addColorStop(0, '#0a1024')
  bg.addColorStop(0.5, '#050813')
  bg.addColorStop(1, '#02040a')
  ctx.fillStyle = bg
  ctx.fillRect(0, 0, w, h)

  ctx.save()
  ctx.translate(cx, cy)
  ctx.rotate(-0.38)
  const band = ctx.createLinearGradient(0, -h * 0.22, 0, h * 0.22)
  band.addColorStop(0, 'rgba(90,60,160,0)')
  band.addColorStop(0.4, 'rgba(110,80,190,0.10)')
  band.addColorStop(0.5, 'rgba(80,150,210,0.13)')
  band.addColorStop(0.6, 'rgba(110,80,190,0.10)')
  band.addColorStop(1, 'rgba(90,60,160,0)')
  ctx.fillStyle = band
  ctx.fillRect(-w, -h * 0.22, w * 2, h * 0.44)
  ctx.restore()

  const t = Date.now() / 1400
  stars.forEach((star) => {
    ctx.globalAlpha = 0.25 + 0.5 * Math.abs(Math.sin(t + star.p))
    ctx.fillStyle = star.s > 1.5 ? '#b9dcff' : '#8fb3d0'
    ctx.fillRect((star.x / 100) * w, (star.y / 100) * h, star.s, star.s)
  })
  ctx.globalAlpha = 1

  planets.forEach((p) => {
    const R = Math.sqrt(p.a) * k
    ctx.strokeStyle = p.id === d.selected ? 'rgba(60,224,255,0.55)' : 'rgba(110,150,190,0.13)'
    ctx.lineWidth = p.id === d.selected ? 1.4 : 0.8
    ctx.beginPath()
    ctx.ellipse(sx(0), sy(0), R, R * 0.5, 0, 0, Math.PI * 2)
    ctx.stroke()
  })

  // 太阳
  const sunX = sx(0), sunY = sy(0)
  const sunR = Math.max(2, Math.min(46, 46 * Math.sqrt(zoom.value)))
  const sunGlow = ctx.createRadialGradient(sunX, sunY, 2, sunX, sunY, sunR * 2)
  sunGlow.addColorStop(0, 'rgba(255,230,130,0.95)')
  sunGlow.addColorStop(0.3, 'rgba(255,170,60,0.45)')
  sunGlow.addColorStop(1, 'rgba(255,140,40,0)')
  ctx.fillStyle = sunGlow
  ctx.beginPath(); ctx.arc(sunX, sunY, sunR, 0, Math.PI * 2); ctx.fill()
  ctx.fillStyle = '#ffd979'
  ctx.beginPath(); ctx.arc(sunX, sunY, Math.max(2, 9 * Math.sqrt(zoom.value)), 0, Math.PI * 2); ctx.fill()
  if (zoom.value < 6) {
    ctx.fillStyle = 'rgba(120,160,190,0.65)'
    ctx.font = '9px Consolas, monospace'
    ctx.fillText('SUN', sunX + 13, sunY + 3)
  }

  planets.forEach((p) => {
    const px = sx(p.x), py = sy(p.y)
    const pr = 2.5 + 4 * Math.sqrt(p.radius) * Math.min(2.2, Math.sqrt(zoom.value))
    const glow = ctx.createRadialGradient(px, py, pr * 0.3, px, py, pr * 2.6)
    glow.addColorStop(0, `${p.color}66`)
    glow.addColorStop(1, `${p.color}00`)
    ctx.fillStyle = glow
    ctx.beginPath(); ctx.arc(px, py, pr * 2.6, 0, Math.PI * 2); ctx.fill()

    if (p.en === 'Saturn' && zoom.value > 1.5) {
      ctx.strokeStyle = 'rgba(227,201,143,0.75)'
      ctx.lineWidth = 2.2
      ctx.beginPath(); ctx.ellipse(px, py, pr * 2.1, pr * 0.72, -0.35, 0, Math.PI * 2); ctx.stroke()
    }
    const sphere = ctx.createRadialGradient(px - pr * 0.35, py - pr * 0.35, pr * 0.1, px, py, pr)
    sphere.addColorStop(0, '#ffffff')
    sphere.addColorStop(0.25, p.color)
    sphere.addColorStop(1, '#0b1120')
    ctx.fillStyle = sphere
    ctx.beginPath(); ctx.arc(px, py, pr, 0, Math.PI * 2); ctx.fill()

    if (p.id === d.selected) {
      ctx.strokeStyle = '#3ce0ff'
      ctx.lineWidth = 1
      ctx.setLineDash([3, 3])
      ctx.beginPath(); ctx.arc(px, py, pr + 7, 0, Math.PI * 2); ctx.stroke()
      ctx.setLineDash([])
      if (zoom.value < 10) {
        ctx.fillStyle = '#3ce0ff'
        ctx.font = '10px Consolas, monospace'
        ctx.fillText(p.name, px + pr + 11, py - 4)
        ctx.fillStyle = 'rgba(120,170,200,0.8)'
        ctx.font = '9px Consolas, monospace'
        ctx.fillText(`${p.a} AU`, px + pr + 11, py + 8)
      }
    }
  })

  // 月球
  if (d.moon && earth) {
    const mx = sx(d.moon.x), my = sy(d.moon.y)
    ctx.strokeStyle = 'rgba(200,220,235,0.22)'
    ctx.lineWidth = 0.8
    ctx.beginPath(); ctx.arc(sx(earth.x), sy(earth.y), Math.max(3, 0.045 * k), 0, Math.PI * 2); ctx.stroke()
    ctx.fillStyle = '#d8e2ea'
    ctx.beginPath(); ctx.arc(mx, my, Math.max(2, 2.2 * Math.min(2.5, Math.sqrt(zoom.value))), 0, Math.PI * 2); ctx.fill()
  }

  // 近地航天器：放大到一定倍数后显示，绕地球做缓慢示意运动
  if (earth && zoom.value >= 8) {
    // 近地轨道在太阳系尺度下极小，放大可视化半径以便观察航天器分布
    const craftScale = 6
    const orbitPx = (a) => a * k * craftScale
    const exPx = sx(earth.x), eyPx = sy(earth.y)
    const av = Date.now() / 26000  // 示意角速度（真实轨道周期在此时间尺度下不可见）
    craft.forEach((s, i) => {
      const angle = av * (1 + (i % 3) * 0.15) + i * 0.68
      const R = orbitPx(s.a)
      const px = exPx + Math.cos(angle) * R
      const py = eyPx + Math.sin(angle) * R * 0.5
      // 轨道环
      ctx.strokeStyle = 'rgba(120,180,220,0.18)'
      ctx.lineWidth = 0.7
      ctx.beginPath(); ctx.ellipse(exPx, eyPx, R, R * 0.5, 0, 0, Math.PI * 2); ctx.stroke()
      // 航天器图标
      const size = Math.max(2.5, 4 * Math.min(2.4, Math.sqrt(zoom.value / 8)))
      ctx.fillStyle = s.color
      if (s.kind === 'station' || s.kind === 'module') {
        ctx.fillRect(px - size / 2, py - size / 4, size, size / 2)
        ctx.fillRect(px - size, py - size / 6, size * 0.7, size / 3)
        ctx.fillRect(px + size * 0.3, py - size / 6, size * 0.7, size / 3)
      } else {
        ctx.beginPath(); ctx.arc(px, py, size / 2, 0, Math.PI * 2); ctx.fill()
      }
      if (zoom.value >= 18) {
        ctx.fillStyle = s.color
        ctx.font = '9px Consolas, monospace'
        const lx = px + size + 4
        const ly = py + 3 + (i % 3 - 1) * 9
        ctx.fillText(s.name, lx, ly)
      }
    })

    // 用户火箭：入轨后在地球附近显示
    if (r.value.inOrbit || r.value.apogee >= 100) {
      const angle = Date.now() / 18000
      const R = orbitPx(0.0078)
      const px = exPx + Math.cos(angle) * R
      const py = eyPx + Math.sin(angle) * R * 0.5
      ctx.strokeStyle = 'rgba(60,224,255,0.5)'
      ctx.lineWidth = 1
      ctx.beginPath(); ctx.ellipse(exPx, eyPx, R, R * 0.5, 0, 0, Math.PI * 2); ctx.stroke()
      ctx.fillStyle = '#3ce0ff'
      ctx.beginPath(); ctx.arc(px, py, 4.5, 0, Math.PI * 2); ctx.fill()
      ctx.fillStyle = '#eafcff'
      ctx.font = '10px Consolas, monospace'
      ctx.fillText(`🚀 ${r.value.payload || '用户载荷'} · 在轨`, px + 8, py - 6)
    }
  }

  ctx.fillStyle = 'rgba(150,195,220,0.6)'
  ctx.font = '9px Consolas, monospace'
  ctx.fillText(lockEarth.value ? '近地轨道视图 · EARTH ORBIT' : 'SOLAR SYSTEM · MILKY WAY', 10, 16)
  ctx.fillText(`T+${(d.time || 0).toFixed(2)} 地球年 · ZOOM x${zoom.value.toFixed(1)}`, 10, 30)
}

function focusEarth() {
  lockEarth.value = true
  zoom.value = 40
  pan.value = { x: 0, y: 0 }
  draw()
}
function resetView() {
  lockEarth.value = false
  zoom.value = 1
  pan.value = { x: 0, y: 0 }
  draw()
}
function onWheel(event) {
  zoom.value = Math.min(120, Math.max(0.6, zoom.value * (event.deltaY < 0 ? 1.18 : 1 / 1.18)))
  draw()
}
function onDown(event) {
  dragStart = { x: event.clientX, y: event.clientY, panX: pan.value.x, panY: pan.value.y }
  canvas.value?.setPointerCapture?.(event.pointerId)
}
function onMove(event) {
  if (!dragStart) return
  pan.value = {
    x: dragStart.panX + (event.clientX - dragStart.x),
    y: dragStart.panY + (event.clientY - dragStart.y),
  }
  draw()
}
function onUp() { dragStart = null }

watch(() => [props.galaxy, props.rocket], draw)
onMounted(() => { nextTick(draw); window.addEventListener('resize', draw) })
onUnmounted(() => window.removeEventListener('resize', draw))

const selected = computed(() => (g.value.planets || [])[g.value.selected] || {})
const totalMoons = computed(() => (g.value.planets || []).reduce((sum, p) => sum + p.moons, 0))
const craftCount = computed(() => (g.value.spacecraft || []).length)
</script>

<template>
  <div class="grid sat-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">天体目录</span><span class="panel-tag">{{ (g.planets || []).length }} BODIES</span></div>
        <div class="panel-body">
          <button
            v-for="p in g.planets || []" :key="p.id"
            class="body-item" :class="{ active: p.id === g.selected }"
            @click="api('galaxy/select', { index: p.id })"
          >
            <span class="body-dot" :style="{ background: p.color, boxShadow: `0 0 8px ${p.color}` }"></span>
            <span class="body-name">{{ p.name }} <small>{{ p.en }}</small></span>
            <span class="body-au">{{ p.a }} AU</span>
          </button>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">时间控制</span><span class="panel-tag">SIM CLOCK</span></div>
        <div class="panel-body">
          <div class="stat-label">仿真时间</div>
          <div class="stat-value cyan" style="font-size:22px">{{ (g.time || 0).toFixed(2) }}<span class="stat-unit">年</span></div>
          <div class="field" style="margin-top:14px">
            <label>时间流速 <b>{{ g.speed || 2 }}x</b></label>
            <input type="range" min="0.1" max="20" step="0.1" :value="g.speed || 2" @change="api('galaxy/config', { speed: Number($event.target.value) })" />
          </div>
          <div class="btn-row">
            <button class="btn ghost" @click="api('galaxy/config', { running: !g.running })">{{ g.running ? '暂停' : '继续' }}</button>
            <button class="btn ghost" @click="api('galaxy/config', { reset: true })">归零</button>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title">银河系 · 太阳系星图</span>
          <div class="panel-head-actions">
            <button class="panel-toggle" :class="{ on: lockEarth }" @click="lockEarth ? resetView() : focusEarth()">{{ lockEarth ? '全景' : '聚焦地球' }}</button>
            <span class="panel-tag">ORBITAL MAP</span>
          </div>
        </div>
        <div class="panel-body" style="padding:8px">
          <canvas ref="canvas" class="orbit-canvas" style="height:520px" @wheel.prevent="onWheel" @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointerleave="onUp"></canvas>
          <div class="map-hint">滚轮缩放 · 拖拽平移 · 点「聚焦地球」看空间站与在轨载荷</div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">天体档案</span><span class="panel-tag">PROFILE</span></div>
        <div class="panel-body">
          <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px">
            <span class="body-dot" :style="{ background: selected.color, boxShadow: `0 0 12px ${selected.color}`, width: '16px', height: '16px' }"></span>
            <div><div style="font-size:15px">{{ selected.name }}</div><div style="color:var(--muted);font-size:10px;font-family:var(--mono)">{{ selected.en }}</div></div>
          </div>
          <div class="stat-grid">
            <div class="stat"><div class="stat-label">分类</div><div class="stat-value" style="font-size:13px">{{ selected.type }}</div></div>
            <div class="stat"><div class="stat-label">卫星</div><div class="stat-value" style="font-size:16px">{{ selected.moons }}</div></div>
            <div class="stat"><div class="stat-label">轨道半径</div><div class="stat-value" style="font-size:16px">{{ selected.a }}<span class="stat-unit">AU</span></div></div>
            <div class="stat"><div class="stat-label">公转周期</div><div class="stat-value" style="font-size:16px">{{ selected.period }}<span class="stat-unit">年</span></div></div>
            <div class="stat"><div class="stat-label">平均温度</div><div class="stat-value amber" style="font-size:14px">{{ selected.temp }}</div></div>
            <div class="stat"><div class="stat-label">相对半径</div><div class="stat-value" style="font-size:16px">{{ selected.radius }}<span class="stat-unit">R⊕</span></div></div>
            <div class="stat wide"><div class="stat-label">距日距离</div><div class="stat-value cyan" style="font-size:15px">{{ (selected.distanceKm || 0).toLocaleString() }}<span class="stat-unit">km</span></div></div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">星系概览</span><span class="panel-tag">OVERVIEW</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat"><div class="stat-label">已录入天体</div><div class="stat-value" style="font-size:17px">{{ (g.planets || []).length }}</div></div>
            <div class="stat"><div class="stat-label">已知卫星</div><div class="stat-value" style="font-size:17px">{{ totalMoons }}</div></div>
            <div class="stat"><div class="stat-label">近地航天器</div><div class="stat-value" style="font-size:17px">{{ craftCount }}</div></div>
            <div class="stat"><div class="stat-label">恒星</div><div class="stat-value amber" style="font-size:17px">1</div></div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.body-item {
  width: 100%; display: flex; align-items: center; gap: 9px;
  padding: 8px 9px; margin-bottom: 6px; cursor: pointer;
  border: 1px solid var(--line); border-radius: 6px;
  background: var(--panel-2); color: var(--text); font-size: 12px; text-align: left;
}
.body-item:hover { border-color: var(--line-strong); }
.body-item.active { border-color: var(--line-strong); background: var(--cyan-soft); }
.body-dot { width: 10px; height: 10px; border-radius: 50%; flex: 0 0 auto; }
.body-name { flex: 1; }
.body-name small { color: var(--muted); font-family: var(--mono); font-size: 9px; margin-left: 4px; }
.body-au { font-family: var(--mono); font-size: 10px; color: var(--muted); }
.map-hint { margin-top: 6px; font-family: var(--mono); font-size: 9px; color: var(--muted); text-align: center; }
.orbit-canvas { cursor: grab; touch-action: none; }
.orbit-canvas:active { cursor: grabbing; }
</style>
