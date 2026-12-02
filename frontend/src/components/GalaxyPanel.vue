<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({ galaxy: { type: Object, default: null } })
const g = computed(() => props.galaxy || { planets: [], moon: {}, selected: 2 })
const canvas = ref(null)
const speed = ref(2)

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
  const cx = w / 2
  const cy = h / 2
  const k = Math.min(w * 0.43, h * 0.88) / Math.sqrt(40)
  const pos = (p) => {
    const R = Math.sqrt(p.a) * k
    return [cx + Math.cos(p.angle) * R, cy + Math.sin(p.angle) * R * 0.5]
  }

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
    ctx.ellipse(cx, cy, R, R * 0.5, 0, 0, Math.PI * 2)
    ctx.stroke()
  })

  const sunGlow = ctx.createRadialGradient(cx, cy, 2, cx, cy, 46)
  sunGlow.addColorStop(0, 'rgba(255,230,130,0.95)')
  sunGlow.addColorStop(0.3, 'rgba(255,170,60,0.45)')
  sunGlow.addColorStop(1, 'rgba(255,140,40,0)')
  ctx.fillStyle = sunGlow
  ctx.beginPath()
  ctx.arc(cx, cy, 46, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = '#ffd979'
  ctx.beginPath()
  ctx.arc(cx, cy, 9, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = 'rgba(120,160,190,0.65)'
  ctx.font = '9px Consolas, monospace'
  ctx.fillText('SUN', cx + 13, cy + 3)

  planets.forEach((p) => {
    const [x, y] = pos(p)
    const r = 2.5 + 4 * Math.sqrt(p.radius)
    const glow = ctx.createRadialGradient(x, y, r * 0.3, x, y, r * 2.6)
    glow.addColorStop(0, `${p.color}66`)
    glow.addColorStop(1, `${p.color}00`)
    ctx.fillStyle = glow
    ctx.beginPath()
    ctx.arc(x, y, r * 2.6, 0, Math.PI * 2)
    ctx.fill()

    if (p.en === 'Saturn') {
      ctx.strokeStyle = 'rgba(227,201,143,0.75)'
      ctx.lineWidth = 2.2
      ctx.beginPath()
      ctx.ellipse(x, y, r * 2.1, r * 0.72, -0.35, 0, Math.PI * 2)
      ctx.stroke()
    }

    const sphere = ctx.createRadialGradient(x - r * 0.35, y - r * 0.35, r * 0.1, x, y, r)
    sphere.addColorStop(0, '#ffffff')
    sphere.addColorStop(0.25, p.color)
    sphere.addColorStop(1, '#0b1120')
    ctx.fillStyle = sphere
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fill()

    if (p.id === d.selected) {
      ctx.strokeStyle = '#3ce0ff'
      ctx.lineWidth = 1
      ctx.setLineDash([3, 3])
      ctx.beginPath()
      ctx.arc(x, y, r + 7, 0, Math.PI * 2)
      ctx.stroke()
      ctx.setLineDash([])
      ctx.fillStyle = '#3ce0ff'
      ctx.font = '10px Consolas, monospace'
      ctx.fillText(p.name, x + r + 11, y - 4)
      ctx.fillStyle = 'rgba(120,170,200,0.8)'
      ctx.font = '9px Consolas, monospace'
      ctx.fillText(`${p.a} AU`, x + r + 11, y + 8)
    }
  })

  if (d.moon && planets[2]) {
    const earth = planets[2]
    const moonR = Math.sqrt(earth.a) * k
    const earthX = cx + Math.cos(earth.angle) * moonR
    const earthY = cy + Math.sin(earth.angle) * moonR * 0.5
    const mx = cx + d.moon.x * k
    const my = cy + d.moon.y * k * 0.5
    ctx.strokeStyle = 'rgba(200,220,235,0.22)'
    ctx.lineWidth = 0.8
    ctx.beginPath()
    ctx.ellipse(earthX, earthY, 0.045 * k, 0.045 * k * 0.5, 0, 0, Math.PI * 2)
    ctx.stroke()
    ctx.fillStyle = '#d8e2ea'
    ctx.beginPath()
    ctx.arc(mx, my, 2.2, 0, Math.PI * 2)
    ctx.fill()
  }

  ctx.fillStyle = 'rgba(150,195,220,0.6)'
  ctx.font = '9px Consolas, monospace'
  ctx.fillText('SOLAR SYSTEM  ·  MILKY WAY', 10, 16)
  ctx.fillText(`T+${(d.time || 0).toFixed(2)} 地球年`, 10, 30)
}

watch(() => props.galaxy, draw)
onMounted(() => { nextTick(draw); window.addEventListener('resize', draw) })
onUnmounted(() => window.removeEventListener('resize', draw))

const selected = computed(() => (g.value.planets || [])[g.value.selected] || {})
const totalMoons = computed(() => (g.value.planets || []).reduce((sum, p) => sum + p.moons, 0))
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
        <div class="panel-head"><span class="panel-title">银河系 · 太阳系星图</span><span class="panel-tag">ORBITAL MAP</span></div>
        <div class="panel-body" style="padding:8px"><canvas ref="canvas" class="orbit-canvas" style="height:520px"></canvas></div>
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
            <div class="stat"><div class="stat-label">最远轨道</div><div class="stat-value" style="font-size:17px">39.5<span class="stat-unit">AU</span></div></div>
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
</style>
