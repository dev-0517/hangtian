<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({ rocket: { type: Object, default: null }, rockets: { type: Array, default: () => [] } })
const r = computed(() => props.rocket || {})
const scene = ref(null)
const chart = ref(null)
const throttle = ref(1)
const showConfig = ref(false)
const selectedRocket = ref('')

async function applyPreset(id) {
  selectedRocket.value = id
  await api('rocket/preset', { id })
}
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
  const alt = d.altitude || 0
  const maxAlt = Math.max(20, Math.ceil(((d.apogee || 0) * 1.25) / 10) * 10)

  const sky = ctx.createLinearGradient(0, 0, 0, h)
  sky.addColorStop(0, '#030711')
  sky.addColorStop(0.65, '#071426')
  sky.addColorStop(1, '#0d2440')
  ctx.fillStyle = sky
  ctx.fillRect(0, 0, w, h)

  stars.forEach((star, i) => {
    ctx.globalAlpha = 0.25 + 0.45 * Math.abs(Math.sin(Date.now() / 900 + i))
    ctx.fillStyle = '#bfe9ff'
    ctx.fillRect((star.x / 100) * w, (star.y / 100) * h, star.s, star.s)
  })
  ctx.globalAlpha = 1

  ctx.strokeStyle = 'rgba(90,180,230,0.12)'
  ctx.fillStyle = 'rgba(140,190,220,0.5)'
  ctx.font = '9px Consolas, monospace'
  ctx.lineWidth = 1
  for (let i = 0; i <= 4; i++) {
    const y = h * 0.82 - (i / 4) * h * 0.72
    ctx.beginPath()
    ctx.moveTo(42, y)
    ctx.lineTo(w - 12, y)
    ctx.stroke()
    ctx.fillText(`${Math.round((i / 4) * maxAlt)}km`, 4, y + 3)
  }

  const ground = h * 0.86
  ctx.fillStyle = '#08111c'
  ctx.fillRect(0, ground, w, h - ground)
  ctx.strokeStyle = 'rgba(60,224,255,0.35)'
  ctx.beginPath()
  ctx.moveTo(0, ground)
  ctx.lineTo(w, ground)
  ctx.stroke()

  const py = Math.max(24, ground - (alt / 1000 / maxAlt) * h * 0.72)
  const px = w * 0.52

  ctx.strokeStyle = 'rgba(60,224,255,0.22)'
  ctx.setLineDash([3, 5])
  ctx.beginPath()
  ctx.moveTo(px, ground)
  ctx.lineTo(px, py + 28)
  ctx.stroke()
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
  }

  ctx.fillStyle = '#dceef8'
  ctx.fillRect(px - 6, py - 12, 12, 34)
  ctx.beginPath()
  ctx.moveTo(px - 6, py - 12)
  ctx.lineTo(px, py - 26)
  ctx.lineTo(px + 6, py - 12)
  ctx.closePath()
  ctx.fill()
  ctx.fillStyle = '#3ce0ff'
  ctx.fillRect(px - 6, py + 12, 12, 3)
  ctx.fillStyle = '#9fc4da'
  ctx.beginPath()
  ctx.moveTo(px - 6, py + 14); ctx.lineTo(px - 13, py + 24); ctx.lineTo(px - 6, py + 24)
  ctx.moveTo(px + 6, py + 14); ctx.lineTo(px + 13, py + 24); ctx.lineTo(px + 6, py + 24)
  ctx.fill()

  ctx.fillStyle = '#3ce0ff'
  ctx.font = '11px Consolas, monospace'
  ctx.fillText(`ALT ${(alt / 1000).toFixed(2)} km`, px + 20, py - 4)
  ctx.fillStyle = 'rgba(150,190,215,0.75)'
  ctx.fillText(`T+${(d.time || 0).toFixed(1)}s`, px + 20, py + 10)
}

function drawChart() {
  const c = setup(chart.value)
  if (!c) return
  const { ctx, w, h } = c
  const data = r.value.history || []
  const pad = { l: 36, r: 36, t: 14, b: 22 }
  const iw = w - pad.l - pad.r
  const ih = h - pad.t - pad.b
  const maxT = Math.max(60, data.length ? data[data.length - 1].t : 60)
  const maxAlt = Math.max(5, ...data.map((p) => p.alt))
  const maxVel = Math.max(100, ...data.map((p) => p.vel))

  ctx.strokeStyle = 'rgba(90,180,230,0.10)'
  ctx.lineWidth = 1
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + (i / 4) * ih
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke()
  }
  ctx.fillStyle = 'rgba(140,190,220,0.5)'
  ctx.font = '9px Consolas, monospace'
  ctx.fillText(`${maxAlt.toFixed(0)}km`, 2, pad.t + 8)
  ctx.fillText('0km', 8, h - pad.b)
  ctx.fillText(`${maxVel.toFixed(0)}m/s`, w - pad.r + 4, pad.t + 8)
  ctx.fillText(`${maxT.toFixed(0)}s`, w - pad.r + 4, h - 6)

  function line(key, scale, color) {
    if (data.length < 2) return
    ctx.strokeStyle = color
    ctx.lineWidth = 1.8
    ctx.beginPath()
    data.forEach((p, i) => {
      const x = pad.l + (p.t / maxT) * iw
      const y = pad.t + ih - (p[key] / scale) * ih
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)
    })
    ctx.stroke()
  }
  line('alt', maxAlt, '#3ce0ff')
  line('vel', maxVel, '#ffab4a')

  ctx.fillStyle = '#3ce0ff'; ctx.fillText('■ 高度', pad.l + 6, 10)
  ctx.fillStyle = '#ffab4a'; ctx.fillText('■ 速度', pad.l + 58, 10)
}

function drawAll() { drawScene(); drawChart() }

watch(() => props.rocket, drawAll)
onMounted(() => { nextTick(drawAll); window.addEventListener('resize', drawAll) })
onUnmounted(() => window.removeEventListener('resize', drawAll))

const phaseWarn = computed(() => ['DESCENT', 'LANDED'].includes(r.value.phase))
</script>

<template>
  <div class="grid rocket-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">发射控制</span><span class="panel-tag">CTRL</span></div>
        <div class="panel-body">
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
            <label>推力节流 <b>{{ Math.round(throttle * 100) }}%</b></label>
            <input type="range" min="0" max="1" step="0.01" v-model.number="throttle" @change="api('rocket/throttle', { value: throttle })" />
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
          <div class="log">
            <div v-for="(e, i) in r.events || []" :key="i" class="log-line">
              <span class="t">T+{{ e.t.toFixed(1) }}</span><span>{{ e.text }}</span>
            </div>
            <div v-if="!(r.events || []).length" class="log-line">等待指令...</div>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title"> ascent trajectory</span>
          <span class="phase" :class="{ warn: phaseWarn }">{{ r.phase || 'READY' }}</span>
        </div>
        <div class="panel-body" style="padding:8px">
          <canvas ref="scene" class="scene-canvas"></canvas>
        </div>
      </section>
      <section class="panel">
        <div class="panel-head"><span class="panel-title">飞行曲线</span><span class="panel-tag">TELEMETRY</span></div>
        <div class="panel-body" style="padding:8px"><canvas ref="chart" class="chart-canvas"></canvas></div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">实时遥测</span><span class="panel-tag">LIVE</span></div>
        <div class="panel-body">
          <div class="stat-grid">
            <div class="stat wide"><div class="stat-label">Altitude 高度</div><div class="stat-value cyan">{{ (r.altitude || 0).toFixed(0) }}<span class="stat-unit">m</span></div></div>
            <div class="stat"><div class="stat-label">Velocity</div><div class="stat-value">{{ (r.velocity || 0).toFixed(0) }}<span class="stat-unit">m/s</span></div></div>
            <div class="stat"><div class="stat-label">Accel</div><div class="stat-value">{{ (r.accel || 0).toFixed(1) }}<span class="stat-unit">g</span></div></div>
            <div class="stat"><div class="stat-label">Mach</div><div class="stat-value amber">{{ (r.mach || 0).toFixed(2) }}</div></div>
            <div class="stat"><div class="stat-label">动压 Q</div><div class="stat-value">{{ (r.dynamicPressure || 0).toFixed(0) }}<span class="stat-unit">Pa</span></div></div>
          </div>
          <div style="margin-top:14px">
            <div class="stat-label">当前级燃料 · {{ r.stage || 1 }} 级</div>
            <div class="bar"><div class="bar-fill amber" :style="{ width: (r.fuelPct || 0) + '%' }"></div></div>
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
            <div class="stat"><div class="stat-label">飞行时间</div><div class="stat-value" style="font-size:16px">{{ (r.time || 0).toFixed(1) }}<span class="stat-unit">s</span></div></div>
            <div class="stat"><div class="stat-label">最高点</div><div class="stat-value" style="font-size:16px">{{ (r.apogee || 0).toFixed(1) }}<span class="stat-unit">km</span></div></div>
            <div class="stat"><div class="stat-label">最大动压</div><div class="stat-value" style="font-size:16px">{{ (r.maxQ || 0).toFixed(0) }}<span class="stat-unit">Pa</span></div></div>
            <div class="stat"><div class="stat-label">节流</div><div class="stat-value" style="font-size:16px">{{ Math.round((r.throttle || 0) * 100) }}<span class="stat-unit">%</span></div></div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
