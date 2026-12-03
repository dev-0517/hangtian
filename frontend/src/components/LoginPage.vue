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
const code = ref('')
const countdown = ref(0)
const remember = ref(true)
const error = ref('')
const loading = ref(false)
let timer = null

// 是否需要验证码：注册手机号/邮箱，或登录选验证码方式
const needCode = () => (mode.value === 'register' && regKind.value !== 'account') ||
  (mode.value === 'login' && loginMethod.value === 'code')
const loginMethod = ref('password') // password | code

const isEmail = (v) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)
const isPhone = (v) => /^1[3-9]\d{9}$/.test(v)
const targetValid = () => isPhone(username.value) || isEmail(username.value)

async function sendCode() {
  if (countdown.value > 0) return
  if (!targetValid()) { error.value = '请输入正确的手机号或邮箱'; return }
  error.value = ''
  const res = await fetch('/api/code/send', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ target: username.value }),
  })
  const data = await res.json()
  if (!res.ok || !data.ok) { error.value = data.error || '验证码发送失败'; return }
  const channel = isEmail(username.value) ? '邮箱' : '手机'
  if (data.demo_code) error.value = `演示验证码：${data.demo_code}（未配置凭证，直接显示）`
  else { error.value = `验证码已发送到${channel}，请查收`; countdown.value = 60; timer = setInterval(() => { if (--countdown.value <= 0) clearInterval(timer) }, 1000) }
}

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
  code.value = ''
  countdown.value = 0
  clearInterval(timer)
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
      identity: username.value, password: password.value, kind: regKind.value, code: code.value,
    })
    if (!data) return
    emit('success', { username: data.username, role: data.role, remember: true })
    return
  }
  const body = loginMethod.value === 'code'
    ? { identity: username.value, code: code.value, method: 'code' }
    : { identity: username.value, password: password.value }
  const data = await request('login', body)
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
      <div class="login-head">
        <div>
          <div class="login-title">{{ mode === 'login' ? '任务控制台登录（测试111）' : '注册新账号' }}</div>
          <div class="login-sub">AEROSPACE SIMULATION · MISSION CONTROL</div>
        </div>
        <button class="login-switch" type="button" @click="switchMode(mode === 'login' ? 'register' : 'login')">
          {{ mode === 'login' ? '注册账号' : '返回登录' }}
        </button>
      </div>

      <div class="login-segment">
        <template v-if="mode === 'register'">
          <button v-for="k in KINDS" :key="k.id" type="button" :class="{ on: regKind === k.id }" @click="regKind = k.id; code = ''; countdown = 0; clearInterval(timer); error = ''">{{ k.label }}</button>
        </template>
        <template v-else>
          <button type="button" :class="{ on: loginMethod === 'password' }" @click="loginMethod = 'password'; code = ''; error = ''">密码登录</button>
          <button type="button" :class="{ on: loginMethod === 'code' }" @click="loginMethod = 'code'; error = ''">验证码登录</button>
        </template>
      </div>

      <label class="login-field">
        <span>{{ field().name }}</span>
        <input v-model="username" :type="field().type" autocomplete="username" :placeholder="field().placeholder" />
      </label>
      <label v-if="!needCode()" class="login-field">
        <span>密码</span>
        <input v-model="password" type="password" :autocomplete="mode === 'login' ? 'current-password' : 'new-password'" placeholder="输入密码" />
      </label>

      <div v-if="needCode()" class="login-field">
        <span>验证码</span>
        <div class="btn-row">
          <input v-model="code" type="text" inputmode="numeric" maxlength="6" placeholder="6 位验证码" @keyup.enter="submit" />
          <button class="btn code-btn" type="button" :disabled="countdown > 0" @click="sendCode">{{ countdown > 0 ? countdown + 's' : '获取验证码' }}</button>
        </div>
      </div>

      <label v-if="mode === 'login'" class="login-remember"><input v-model="remember" type="checkbox" /> 记住登录状态</label>

      <div v-if="error" class="login-error">{{ error }}</div>

      <button class="btn login-submit" type="submit" :disabled="loading">
        {{ loading ? '请稍候...' : (mode === 'login' ? '进入控制台 →' : '注册账号') }}
      </button>

    </form>

    <div class="login-foot">公开视频素材 · 火箭发射与在轨影像</div>
  </div>
</template>
