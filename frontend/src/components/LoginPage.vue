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
const regKind = ref('account') // account | phone | email
const KINDS = [
  { id: 'account', name: '账号', label: '账号', placeholder: '输入账号（2-32 字符）', type: 'text' },
  { id: 'phone', name: '手机号', label: '手机号', placeholder: '输入 11 位手机号', type: 'tel' },
  { id: 'email', name: '邮箱', label: '邮箱', placeholder: '输入邮箱地址', type: 'email' },
]
const username = ref('')
const password = ref('')
const remember = ref(true)
const error = ref('')
const loading = ref(false)

function field() {
  if (mode.value === 'login') {
    return { name: '账号 / 手机号 / 邮箱', placeholder: '输入账号、手机号或邮箱', type: 'text' }
  }
  return KINDS.find(k => k.id === regKind.value)
}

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
    const data = await request('register', {
      identity: username.value, password: password.value, kind: regKind.value,
    })
    if (!data) return
    mode.value = 'login'
    error.value = ''
    password.value = ''
    return
  }
  const data = await request('login', { identity: username.value, password: password.value })
  if (data) emit('success', { username: data.username, role: data.role, remember: remember.value })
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

      <div v-if="mode === 'register'" class="login-mode">
        <button v-for="k in KINDS" :key="k.id" type="button" :class="{ on: regKind === k.id }" @click="regKind = k.id; error = ''">{{ k.label }}</button>
      </div>

      <label class="login-field">
        <span>{{ field().name }}</span>
        <input v-model="username" :type="field().type" autocomplete="username" :placeholder="field().placeholder" />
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

    </form>

    <div class="login-foot">公开视频素材 · 火箭发射与在轨影像</div>
  </div>
</template>
