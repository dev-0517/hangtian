<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import RocketPanel from './components/RocketPanel.vue'
import SatellitePanel from './components/SatellitePanel.vue'
import MissionPanel from './components/MissionPanel.vue'
import GalaxyPanel from './components/GalaxyPanel.vue'
import LaunchArchive from './components/LaunchArchive.vue'
import LoginPage from './components/LoginPage.vue'

const tabs = [
  { key: 'rocket', label: '火箭发射', idx: '01' },
  { key: 'satellite', label: '卫星轨道', idx: '02' },
  { key: 'mission', label: '任务控制台', idx: '03' },
  { key: 'galaxy', label: '深空星图', idx: '04' },
  { key: 'archive', label: '发射纪事', idx: '05' },
]
const active = ref('rocket')
const connected = ref(false)
const user = ref(null)
try { user.value = JSON.parse(localStorage.getItem('orbital-user')) } catch (e) { user.value = null }

function onLogin(info) {
  user.value = { username: info.username, role: info.role }
  if (info.remember) localStorage.setItem('orbital-user', JSON.stringify(user.value))
  else localStorage.removeItem('orbital-user')
}
function logout() {
  user.value = null
  localStorage.removeItem('orbital-user')
}
const clock = ref('')
const state = reactive({ rocket: null, satellite: null, mission: null, galaxy: null })
const facts = reactive({ rockets: [], launches: [], satellites: [] })
const systemStatus = computed(() => {
  if (!connected.value) return { label: 'CRITICAL', cls: 'critical' }
  const phase = state.rocket?.phase
  const q = state.rocket?.maxQ || 0
  if (q > 45000) return { label: 'CRITICAL', cls: 'critical' }
  if (q > 28000 || ['COAST', 'DESCENT', 'LANDED'].includes(phase)) return { label: 'WARNING', cls: 'warn' }
  return { label: 'NOMINAL', cls: 'ok' }
})

let ws = null
let retry = null
let timer = null

function connect() {
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  ws = new WebSocket(`${protocol}://${location.host}/ws`)
  ws.onopen = () => { connected.value = true }
  ws.onmessage = (event) => {
    try { Object.assign(state, JSON.parse(event.data)) } catch (e) { console.error(e) }
  }
  ws.onclose = () => {
    connected.value = false
    retry = setTimeout(connect, 2000)
  }
  ws.onerror = () => ws.close()
}

onMounted(() => {
  connect()
  fetch('/api/facts').then((r) => r.json()).then((d) => Object.assign(facts, d)).catch(() => {})
  const tick = () => { clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false }) }
  tick()
  timer = setInterval(tick, 1000)
})
onUnmounted(() => {
  clearTimeout(retry)
  clearInterval(timer)
  ws?.close()
})
</script>

<template>
  <LoginPage v-if="!user" @success="onLogin" />

  <div v-else class="app-shell">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">◎</div>
        <div class="brand-text">
          <h1>ORBITAL 航天模拟中心</h1>
          <p>Aerospace Simulation &amp; Mission Control</p>
        </div>
      </div>
      <div class="top-status">
        <span class="system-status" :class="systemStatus.cls"><i></i>{{ systemStatus.label }}</span>
        <span><i class="dot" :class="{ on: connected }"></i>{{ connected ? '数据链已连接' : '正在重连...' }}</span>
        <span class="clock">UTC+8 {{ clock }}</span>
        <span class="user-chip">{{ user.role }} · {{ user.username }}</span>
        <button class="logout" @click="logout">退出</button>
      </div>
    </header>

    <nav class="tabs">
      <button v-for="tab in tabs" :key="tab.key" class="tab" :class="{ active: active === tab.key }" @click="active = tab.key">
        <span class="idx">{{ tab.idx }}</span>{{ tab.label }}
      </button>
    </nav>

    <RocketPanel v-if="active === 'rocket'" :rocket="state.rocket" :rockets="facts.rockets" />
    <SatellitePanel v-else-if="active === 'satellite'" :satellite="state.satellite" :satellites="facts.satellites" />
    <MissionPanel v-else-if="active === 'mission'" :mission="state.mission" />
    <GalaxyPanel v-else-if="active === 'galaxy'" :galaxy="state.galaxy" :rocket="state.rocket" />
    <LaunchArchive v-else :launches="facts.launches" :rockets="facts.rockets" />

    <div v-if="!connected" style="text-align:center;color:var(--muted);padding:30px;font-family:var(--mono)">
      等待后端数据流 ws://localhost:8000 ...
    </div>
  </div>
</template>
