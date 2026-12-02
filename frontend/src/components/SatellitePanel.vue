<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({ satellite: { type: Object, default: null }, satellites: { type: Array, default: () => [] } })
const s = computed(() => props.satellite || {})
const orbitCanvas = ref(null)
const trackCanvas = ref(null)
const selectedSatellite = ref('')

async function applyPreset(id) {
  selectedSatellite.value = id
  await api('satellite/preset', { id })
}
const config = reactive({
  perigee_alt: 400,
  eccentricity: 0.01,
  inclination: 51.6,
  raan: 30,
  time_scale: 60,
})

const norm = (v) => { const m = Math.hypot(...v) || 1; return v.map((x) => x / m) }
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const VIEW = norm([0.9, -1.1, 0.6])
const RIGHT = norm(cross(VIEW, [0, 0, 1]))
const UP = cross(RIGHT, VIEW)

function project(p, scale, cx, cy) {
  return [cx + dot(p, RIGHT) * scale, cy - dot(p, UP) * scale]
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

function drawOrbit() {
  const c = setup(orbitCanvas.value)
  if (!c) return
  const { ctx, w, h } = c
  const d = s.value
  const path = d.orbitPath || []
  const maxR = Math.max(7000, ...path.map((p) => Math.hypot(...p)))
  const scale = (Math.min(w, h) * 0.44) / maxR
  const cx = w / 2
  const cy = h / 2
  const R = 6371 * scale

  ctx.fillStyle = '#030711'
  ctx.fillRect(0, 0, w, h)
  for (let i = 0; i < 50; i++) {
    const x = ((i * 97) % 100) / 100 * w
    const y = ((i * 53) % 100) / 100 * h
    ctx.fillStyle = 'rgba(190,230,255,0.25)'
    ctx.fillRect(x, y, 1, 1)
  }

  const earth = ctx.createRadialGradient(cx - R * 0.35, cy - R * 0.35, R * 0.05, cx, cy, R)
  earth.addColorStop(0, '#1b6f9c')
  earth.addColorStop(0.55, '#0d3b5c')
  earth.addColorStop(1, '#061828')
  ctx.fillStyle = earth
  ctx.beginPath()
  ctx.arc(cx, cy, R, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = 'rgba(80,190,240,0.45)'
  ctx.lineWidth = 1
  ctx.stroke()

  ctx.strokeStyle = 'rgba(130,205,240,0.18)'
  ctx.beginPath()
  for (let i = 0; i <= 90; i++) {
    const a = (i / 90) * Math.PI * 2
    const [x, y] = project([6371 * Math.cos(a), 6371 * Math.sin(a), 0], scale, cx, cy)
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
  }
  ctx.stroke()
  for (let lon = 0; lon < 180; lon += 60) {
    ctx.beginPath()
    const L = (lon * Math.PI) / 180
    for (let i = 0; i <= 60; i++) {
      const lat = -Math.PI / 2 + (i / 60) * Math.PI
      const p = [6371 * Math.cos(lat) * Math.cos(L), 6371 * Math.cos(lat) * Math.sin(L), 6371 * Math.sin(lat)]
      const [x, y] = project(p, scale, cx, cy)
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    }
    ctx.stroke()
  }

  if (path.length > 1) {
    ctx.strokeStyle = 'rgba(60,224,255,0.75)'
    ctx.lineWidth = 1.6
    ctx.shadowColor = 'rgba(60,224,255,0.6)'
    ctx.shadowBlur = 10
    ctx.beginPath()
    path.forEach((p, i) => {
      const [x, y] = project(p, scale, cx, cy)
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.closePath()
    ctx.stroke()
    ctx.shadowBlur = 0
  }

  if (d.position) {
    const [x, y] = project(d.position, scale, cx, cy)
    ctx.fillStyle = '#ffab4a'
    ctx.shadowColor = '#ffab4a'
    ctx.shadowBlur = 14
    ctx.beginPath()
    ctx.arc(x, y, 4, 0, Math.PI * 2)
    ctx.fill()
    ctx.shadowBlur = 0
    ctx.strokeStyle = 'rgba(255,171,74,0.5)'
    ctx.beginPath()
    ctx.arc(x, y, 9, 0, Math.PI * 2)
    ctx.stroke()
    ctx.fillStyle = '#ffab4a'
    ctx.font = '10px Consolas, monospace'
    ctx.fillText('SAT-01', x + 12, y - 8)
  }

  ctx.fillStyle = 'rgba(150,195,220,0.7)'
  ctx.font = '10px Consolas, monospace'
  ctx.fillText('EARTH  R=6371km', 10, 16)
  ctx.fillText(`ORBIT  ${(d.altitude || 0).toFixed(0)} km`, 10, 30)
}

function drawTrack() {
  const c = setup(trackCanvas.value)
  if (!c) return
  const { ctx, w, h } = c
  const d = s.value
  const pad = { l: 30, r: 10, t: 10, b: 18 }
  const iw = w - pad.l - pad.r
  const ih = h - pad.t - pad.b
  const xy = (lon, lat) => [pad.l + ((lon + 180) / 360) * iw, pad.t + ((90 - lat) / 180) * ih]

  ctx.fillStyle = '#050d18'
  ctx.fillRect(0, 0, w, h)
  ctx.strokeStyle = 'rgba(90,180,230,0.12)'
  ctx.lineWidth = 1
  ctx.fillStyle = 'rgba(140,190,220,0.5)'
  ctx.font = '9px Consolas, monospace'
  for (let lon = -180; lon <= 180; lon += 60) {
    const [x] = xy(lon, 0)
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, h - pad.b); ctx.stroke()
    ctx.fillText(`${lon}°`, x - 10, h - 5)
  }
  for (let lat = -60; lat <= 60; lat += 30) {
    const [, y] = xy(0, lat)
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke()
    ctx.fillText(`${lat}°`, 2, y + 3)
  }
  ctx.strokeStyle = 'rgba(90,180,230,0.28)'
  const [eqy] = xy(0, 0)
  ctx.beginPath(); ctx.moveTo(pad.l, eqy); ctx.lineTo(w - pad.r, eqy); ctx.stroke()

  const track = d.groundTrack || []
  if (track.length > 1) {
    ctx.strokeStyle = 'rgba(60,224,255,0.8)'
    ctx.lineWidth = 1.5
    ctx.beginPath()
    track.forEach(([lon, lat], i) => {
      const [x, y] = xy(lon, lat)
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.stroke()
  }
  if (typeof d.lon === 'number') {
    const [x, y] = xy(d.lon, d.lat)
    ctx.fillStyle = '#ffab4a'
    ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill()
  }
}

function drawAll() { drawOrbit(); drawTrack() }
watch(() => props.satellite, drawAll)
onMounted(() => { nextTick(drawAll); window.addEventListener('resize', drawAll) })
onUnmounted(() => window.removeEventListener('resize', drawAll))
</script>

<template>
  <div class="grid sat-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">轨道参数</span><span class="panel-tag">ORBIT</span></div>
        <div class="panel-body">
          <div class="field">
            <label>真实航天器 <b>{{ (satellites || []).length }} 颗</b></label>
            <select class="select" v-model="selectedSatellite" @change="applyPreset(selectedSatellite)">
              <option value="" disabled>选择在轨航天器...</option>
              <option v-for="sat in satellites || []" :key="sat.id" :value="sat.id">{{ sat.name }} · {{ sat.type }}</option>
            </select>
          </div>
          <div class="field"><label>近地点高度 km <b>{{ config.perigee_alt }}</b></label><input type="range" min="200" max="2000" step="10" v-model.number="config.perigee_alt" /></div>
          <div class="field"><label>偏心率 <b>{{ config.eccentricity.toFixed(2) }}</b></label><input type="range" min="0" max="0.5" step="0.005" v-model.number="config.eccentricity" /></div>
          <div class="field"><label>轨道倾角 ° <b>{{ config.inclination }}</b></label><input type="range" min="0" max="98" step="0.1" v-model.number="config.inclination" /></div>
          <div class="field"><label>升交点赤经 ° <b>{{ config.raan }}</b></label><input type="range" min="0" max="360" step="1" v-model.number="config.raan" /></div>
          <div class="field"><label>时间倍率 <b>{{ config.time_scale }}x</b></label><input type="range" min="1" max="300" step="1" v-model.number="config.time_scale" /></div>
          <button class="btn" @click="api('satellite/config', config)">应用轨道</button>
          <div class="btn-row" style="margin-top:8px">
            <button class="btn ghost" @click="api('satellite/toggle')">{{ s.running ? '暂停' : '继续' }}</button>
            <button class="btn ghost" @click="api('satellite/config', config)">重置</button>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">星历摘要</span><span class="panel-tag">EPHEMERIS</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat"><div class="stat-label">远地点</div><div class="stat-value" style="font-size:16px">{{ (s.apogee || 0).toFixed(0) }}<span class="stat-unit">km</span></div></div>
            <div class="stat"><div class="stat-label">近地点</div><div class="stat-value" style="font-size:16px">{{ (s.perigee || 0).toFixed(0) }}<span class="stat-unit">km</span></div></div>
            <div class="stat"><div class="stat-label">轨道周期</div><div class="stat-value" style="font-size:16px">{{ ((s.period || 0) / 60).toFixed(1) }}<span class="stat-unit">min</span></div></div>
            <div class="stat"><div class="stat-label">绕行圈数</div><div class="stat-value" style="font-size:16px">{{ (s.revolutions || 0).toFixed(2) }}</div></div>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">在轨可视化</span><span class="panel-tag">3D ORTHOGRAPHIC</span></div>
        <div class="panel-body" style="padding:8px"><canvas ref="orbitCanvas" class="orbit-canvas"></canvas></div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">地面轨迹</span><span class="panel-tag">GROUND TRACK</span></div>
        <div class="panel-body" style="padding:8px"><canvas ref="trackCanvas" class="track-canvas"></canvas></div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">实时星历</span><span class="panel-tag">LIVE</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat wide"><div class="stat-label">轨道高度</div><div class="stat-value cyan">{{ (s.altitude || 0).toFixed(1) }}<span class="stat-unit">km</span></div></div>
            <div class="stat"><div class="stat-label">速度</div><div class="stat-value">{{ (s.speed || 0).toFixed(2) }}<span class="stat-unit">km/s</span></div></div>
            <div class="stat"><div class="stat-label">倾角</div><div class="stat-value">{{ (s.inclination || 0).toFixed(1) }}<span class="stat-unit">°</span></div></div>
            <div class="stat"><div class="stat-label">纬度</div><div class="stat-value amber" style="font-size:17px">{{ (s.lat || 0).toFixed(2) }}<span class="stat-unit">°</span></div></div>
            <div class="stat"><div class="stat-label">经度</div><div class="stat-value amber" style="font-size:17px">{{ (s.lon || 0).toFixed(2) }}<span class="stat-unit">°</span></div></div>
            <div class="stat"><div class="stat-label">偏心率</div><div class="stat-value" style="font-size:17px">{{ (s.eccentricity || 0).toFixed(3) }}</div></div>
            <div class="stat"><div class="stat-label">仿真时间</div><div class="stat-value" style="font-size:17px">{{ ((s.time || 0) / 60).toFixed(1) }}<span class="stat-unit">min</span></div></div>
          </div>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">星下点坐标</span><span class="panel-tag">ECI → GEO</span></div>
        <div class="panel-body">
          <div class="log">
            <div class="log-line"><span class="t">X</span><span>{{ (s.position || [0,0,0])[0].toFixed(1) }} km</span></div>
            <div class="log-line"><span class="t">Y</span><span>{{ (s.position || [0,0,0])[1].toFixed(1) }} km</span></div>
            <div class="log-line"><span class="t">Z</span><span>{{ (s.position || [0,0,0])[2].toFixed(1) }} km</span></div>
            <div class="log-line"><span class="t">LAT</span><span>{{ (s.lat || 0).toFixed(3) }}°</span></div>
            <div class="log-line"><span class="t">LON</span><span>{{ (s.lon || 0).toFixed(3) }}°</span></div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
