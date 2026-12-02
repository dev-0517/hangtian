<script setup>
import { ref } from 'vue'

// 封面视频：公开直链，失效时按顺序自动切换。替换为你自己的素材只改这里。
const VIDEOS = [
  'https://www.nasachina.cn/wp-content/uploads/2026/10/CRS35-Holland30s1080p.mp4',
  'https://www.nasachina.cn/wp-content/uploads/2025/01/Rocket-Launch-as-Seen-from-the-Space-Station.mp4',
]
const videoIndex = ref(0)

const emit = defineEmits(['success'])
const mode = ref('login') // login | register
const username = ref('')
const password = ref('')
const remember = ref(true)
const error = ref('')
const loading = ref(false)

function nextVideo() {
  if (videoIndex.value < VIDEOS.length - 1) videoIndex.value++
}

function switchMode(next) {
  mode.value = next
  error.value = ''
}

async function request(path, body) {
  error.value = ''
  loading.value = true
  try {
    const res = await fetch(`/api/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const data = await res.json()
    if (!res.ok || !data.ok) {
      error.value = data.error || '操作失败'
      return null
    }
    return data
  } catch (e) {
    error.value = '无法连接服务器，请检查后端是否已启动'
    return null
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (mode.value === 'register') {
    const data = await request('register', { username: username.value, password: password.value })
    if (!data) return
    mode.value = 'login'
    error.value = ''
    password.value = ''
    return
  }
  const data = await request('login', { username: username.value, password: password.value })
  if (data) emit('success', { username: data.username, role: data.role, remember: remember.value })
}

async function guest() {
  const data = await request('guest', {})
  if (data) emit('success', { username: data.username, role: data.role, remember: false })
}
</script>

<template>
  <div class="login-shell">
    <video class="login-video" autoplay muted loop playsinline :key="videoIndex" @error="nextVideo">
      <source :src="VIDEOS[videoIndex]" type="video/mp4" />
    </video>
    <div class="login-shade"></div>

    <div class="login-top">
      <span class="login-mark">◎</span>
      <span>ORBITAL 航天模拟中心</span>
    </div>

    <form class="login-card" @submit.prevent="submit">
      <div class="login-title">{{ mode === 'login' ? '任务控制台登录' : '注册新账号' }}</div>
      <div class="login-sub">AEROSPACE SIMULATION · MISSION CONTROL</div>

      <div class="login-mode">
        <button type="button" :class="{ on: mode === 'login' }" @click="switchMode('login')">登录</button>
        <button type="button" :class="{ on: mode === 'register' }" @click="switchMode('register')">注册</button>
      </div>

      <label class="login-field">
        <span>账号</span>
        <input v-model="username" type="text" autocomplete="username" placeholder="输入账号" />
      </label>
      <label class="login-field">
        <span>密码</span>
        <input v-model="password" type="password" :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" placeholder="输入密码" />
      </label>

      <label v-if="mode === 'login'" class="login-remember"><input v-model="remember" type="checkbox" /> 记住登录状态</label>

      <div v-if="error" class="login-error">{{ error }}</div>

      <button class="btn login-submit" type="submit" :disabled="loading">
        {{ loading ? '请稍候...' : (mode === 'login' ? '进入控制台 →' : '注册账号') }}
      </button>

      <button class="btn ghost login-guest" type="button" :disabled="loading" @click="guest">游客直接登录 →</button>

      <div class="login-demo">注册后账号保存在 hangtian 数据库</div>
    </form>

    <div class="login-foot">公开视频素材 · 火箭发射与在轨影像</div>
  </div>
</template>
