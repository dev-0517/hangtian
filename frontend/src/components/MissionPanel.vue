<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { api } from '../api'

const props = defineProps({ mission: { type: Object, default: null } })
const m = computed(() => props.mission || { tasks: [], log: [], progress: 0 })
const command = ref('')
const terminal = ref(null)
const local = ref([])
const quick = ['HELP', 'STATUS', 'LAUNCH', 'ABORT', 'TASK ADD 轨道复核', 'CLEAR']

async function send(text = command.value) {
  if (!text.trim()) return
  command.value = ''
  try {
    await api('mission/command', { command: text })
  } catch (e) {
    local.value.push({ time: '--:--:--', level: 'WARN', text: `指令下发失败: ${e.message}` })
  }
}

watch(() => m.value.log?.length, () => {
  nextTick(() => { if (terminal.value) terminal.value.scrollTop = terminal.value.scrollHeight })
})
</script>

<template>
  <div class="grid mission-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">任务清单</span><span class="panel-tag">{{ m.done || 0 }} / {{ m.total || 0 }}</span></div>
        <div class="panel-body">
          <div class="stat-label">总体进度 {{ m.progress || 0 }}%</div>
          <div class="bar"><div class="bar-fill green" :style="{ width: (m.progress || 0) + '%' }"></div></div>
          <div style="height:14px"></div>
          <div v-for="task in m.tasks || []" :key="task.id" class="task">
            <div class="task-top">
              <span class="task-name">#{{ task.id }} {{ task.name }}</span>
              <span class="badge" :class="task.status">{{ task.status }}</span>
            </div>
            <div class="bar"><div class="bar-fill" :class="{ green: task.status === 'DONE' }" :style="{ width: task.progress + '%' }"></div></div>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">指令终端</span><span class="panel-tag">COMMAND CONSOLE</span></div>
        <div class="panel-body">
          <div ref="terminal" class="terminal">
            <div v-for="(line, i) in [...(m.log || []), ...local]" :key="i" class="line" :class="line.level">
              <span class="t">{{ line.time }}</span>
              <span class="lv">[{{ line.level }}]</span>
              <span class="msg">{{ line.text }}</span>
            </div>
          </div>
          <div class="quick">
            <button v-for="q in quick" :key="q" @click="send(q)">{{ q }}</button>
          </div>
          <div class="cmd-row">
            <input v-model="command" placeholder="输入指令，如 TASK START 3" @keyup.enter="send()" />
            <button class="btn" style="width:auto" @click="send()">发送</button>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
