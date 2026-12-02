<script setup>
import { computed, ref } from 'vue'
import { api } from '../api'

const props = defineProps({
  launches: { type: Array, default: () => [] },
  rockets: { type: Array, default: () => [] },
})

const year = ref('ALL')
const filter = ref(null) // { key, value }
const dimension = ref('year')
const selected = ref(null)

const metricDefs = [
  { key: 'total', label: '记录事件' },
  { key: 'success', label: '成功' },
  { key: 'fail', label: '失利' },
  { key: 'partial', label: '部分成功' },
  { key: 'rockets', label: '火箭型号' },
  { key: 'orgs', label: '涉及机构' },
  { key: 'span', label: '年份跨度' },
]
const selectedMetrics = ref(metricDefs.map((m) => m.key))
const visibleMetrics = computed(() => metricDefs.filter((m) => selectedMetrics.value.includes(m.key)))

const dimensionDefs = [
  { key: 'year', label: '年份', field: 'year' },
  { key: 'org', label: '机构', field: 'org' },
  { key: 'rocket', label: '火箭', field: 'rocketId' },
  { key: 'result', label: '结果', field: 'result' },
  { key: 'tag', label: '类型', field: 'tag' },
]
const dimensionLabel = computed(() => dimensionDefs.find((d) => d.key === dimension.value)?.label || '')

const years = computed(() => ['ALL', ...new Set((props.launches || []).map((l) => l.year))].sort())
const yearFiltered = computed(() => (props.launches || []).filter((l) => year.value === 'ALL' || l.year === year.value))
const filtered = computed(() => {
  if (!filter.value) return yearFiltered.value
  return yearFiltered.value.filter((l) => String(l[filter.value.key]) === filter.value.value)
})

const metricValues = computed(() => {
  const list = filtered.value
  const years = list.map((l) => l.year)
  return {
    total: list.length,
    success: list.filter((l) => l.result === '成功').length,
    fail: list.filter((l) => l.result === '失利').length,
    partial: list.filter((l) => l.result === '部分成功').length,
    rockets: new Set(list.map((l) => l.rocketId)).size,
    orgs: new Set(list.map((l) => l.org)).size,
    span: years.length ? Math.max(...years) - Math.min(...years) : 0,
  }
})

const rocketName = (id) => (props.rockets || []).find((r) => r.id === id)?.name || id
const groups = computed(() => {
  const def = dimensionDefs.find((d) => d.key === dimension.value)
  const map = {}
  yearFiltered.value.forEach((l) => {
    const raw = String(l[def.field] ?? '')
    const key = def.key === 'rocket' ? rocketName(raw) : raw
    map[key] = (map[key] || 0) + 1
  })
  const total = yearFiltered.value.length || 1
  return Object.entries(map)
    .map(([name, count]) => ({ name, count, pct: Math.round((count / total) * 100) }))
    .sort((a, b) => b.count - a.count)
})

function isGroupActive(g) {
  if (!filter.value) return false
  const def = dimensionDefs.find((d) => d.key === dimension.value)
  const raw = String(filter.value.value)
  const name = def.key === 'rocket' ? rocketName(raw) : raw
  return filter.value.key === def.field && name === g.name
}

function toggleGroup(g) {
  const def = dimensionDefs.find((d) => d.key === dimension.value)
  const rawKey = dimension.value === 'rocket'
    ? (props.rockets || []).find((r) => r.name === g.name)?.id || g.name
    : g.name
  if (filter.value?.key === def.field && filter.value?.value === rawKey) {
    filter.value = null
  } else {
    filter.value = { key: def.field, value: rawKey }
  }
}

function clearFilters() {
  year.value = 'ALL'
  filter.value = null
  selected.value = null
}

function loadRocket(launch) {
  selected.value = launch
  if (launch.rocketId) api('rocket/preset', { id: launch.rocketId })
}
const resultClass = (r) => r === '成功' ? 'ok' : (r === '失利' ? 'fail' : 'partial')
</script>

<template>
  <div class="grid mission-grid">
    <div class="col">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title">近十年重大发射</span>
          <span class="panel-tag">{{ filtered.length }} / {{ (launches || []).length }} EVENTS</span>
        </div>
        <div class="panel-body">
          <div class="quick" style="margin:0 0 8px">
            <button v-for="y in years" :key="y" :class="{ on: year === y }" @click="year = y">{{ y === 'ALL' ? '全部' : y }}</button>
          </div>
          <div v-if="filter" class="filter-bar">
            已筛选：<b>{{ filter.key === 'rocketId' ? '火箭' : ({ org: '机构', result: '结果', tag: '类型', year: '年份' }[filter.key] || filter.key) }} = {{ filter.key === 'rocketId' ? rocketName(filter.value) : filter.value }}</b>
            <button @click="filter = null">移除</button>
          </div>
          <div class="timeline">
            <div v-for="(l, i) in filtered" :key="i" class="event" :class="{ active: selected === l }" @click="loadRocket(l)">
              <div class="event-rail"><span class="event-dot" :class="resultClass(l.result)"></span></div>
              <div class="event-body">
                <div class="event-top">
                  <span class="event-date">{{ l.date }}</span>
                  <span class="event-result" :class="resultClass(l.result)">{{ l.result }}</span>
                  <span class="event-tag">{{ l.tag }}</span>
                </div>
                <div class="event-title">{{ l.rocket }} <span>→ {{ l.payload }}</span></div>
                <div class="event-desc">{{ l.desc }}</div>
                <div class="event-meta">{{ l.org }} · {{ l.site }}</div>
              </div>
            </div>
            <div v-if="!filtered.length" class="empty">当前筛选条件下没有事件</div>
          </div>
        </div>
      </section>
    </div>

    <div class="col">
      <section class="panel">
        <div class="panel-head"><span class="panel-title">真实火箭档案</span><span class="panel-tag">ROCKET FLEET</span></div>
        <div class="panel-body">
          <div class="rocket-card" v-for="rk in rockets || []" :key="rk.id">
            <div class="card-top">
              <div>
                <div class="card-name">{{ rk.name }}</div>
                <div class="card-en">{{ rk.en }} · {{ rk.org }}</div>
              </div>
              <span class="card-flag" :class="{ reuse: rk.reusable }">{{ rk.reusable ? '可回收' : '一次性' }}</span>
            </div>
            <div class="card-specs">
              <div><span>首飞</span><b>{{ rk.firstFlight }}</b></div>
              <div><span>推力</span><b>{{ rk.real.thrust }}</b></div>
              <div><span>LEO</span><b>{{ rk.real.leo }}</b></div>
              <div><span>GTO</span><b>{{ rk.real.gto }}</b></div>
            </div>
            <div class="card-note">{{ rk.note }}</div>
            <button class="btn ghost" style="margin-top:10px" @click="api('rocket/preset', { id: rk.id })">加载此型号到模拟器</button>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head"><span class="panel-title">数据统计</span><span class="panel-tag">CUSTOM ANALYTICS</span></div>
        <div class="panel-body">
          <div class="sub-label">统计维度</div>
          <div class="quick" style="margin:6px 0 12px">
            <button v-for="d in dimensionDefs" :key="d.key" :class="{ on: dimension === d.key }" @click="dimension = d.key; filter = null">{{ d.label }}</button>
          </div>

          <div class="sub-label">显示指标（点击勾选）</div>
          <div class="metric-picks">
            <label v-for="m in metricDefs" :key="m.key">
              <input type="checkbox" v-model="selectedMetrics" :value="m.key" /> {{ m.label }}
            </label>
          </div>

          <div class="stat-grid" style="margin-top:12px">
            <div class="stat" v-for="m in visibleMetrics" :key="m.key">
              <div class="stat-label">{{ m.label }}</div>
              <div class="stat-value" :class="{ green: m.key === 'success', cyan: m.key === 'total' }" style="font-size:17px">
                {{ metricValues[m.key] }}<span v-if="m.key === 'span'" class="stat-unit">年</span>
              </div>
            </div>
          </div>

          <div class="sub-label" style="margin-top:16px">按{{ dimensionLabel }}分布 · 点击分组筛选时间线</div>
          <div class="group-row" v-for="g in groups" :key="g.name" :class="{ active: isGroupActive(g) }" @click="toggleGroup(g)">
            <span class="group-name">{{ g.name }}</span>
            <span class="group-bar"><i :style="{ width: g.pct + '%' }"></i></span>
            <span class="group-count">{{ g.count }}</span>
          </div>

          <button class="btn ghost" style="margin-top:14px" @click="clearFilters">清除所有筛选</button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.quick button.on { color: var(--cyan); border-color: var(--line-strong); background: var(--cyan-soft); }
.sub-label { font-size: 10px; letter-spacing: 1.5px; color: var(--muted); text-transform: uppercase; }
.metric-picks { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 6px; }
.metric-picks label { display: flex; align-items: center; gap: 5px; font-size: 11px; color: var(--muted); cursor: pointer; }
.metric-picks input { accent-color: var(--cyan); width: 13px; height: 13px; }
.filter-bar { display: flex; align-items: center; gap: 8px; padding: 7px 9px; margin-bottom: 8px; border: 1px solid var(--line-strong); border-radius: 6px; background: var(--cyan-soft); font-size: 11px; color: var(--muted); }
.filter-bar b { color: var(--cyan); font-weight: 400; }
.filter-bar button { margin-left: auto; padding: 3px 8px; font-size: 10px; color: var(--muted); background: transparent; border: 1px solid var(--line); border-radius: 4px; cursor: pointer; }
.filter-bar button:hover { color: var(--cyan); }
.group-row { display: flex; align-items: center; gap: 10px; padding: 7px 8px; margin-bottom: 5px; border: 1px solid var(--line); border-radius: 6px; cursor: pointer; transition: all 0.15s ease; }
.group-row:hover { border-color: var(--line-strong); }
.group-row.active { border-color: var(--cyan); background: var(--cyan-soft); }
.group-name { flex: 0 0 96px; font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.group-bar { flex: 1; height: 5px; border-radius: 3px; background: rgba(255,255,255,0.06); overflow: hidden; }
.group-bar i { display: block; height: 100%; border-radius: 3px; background: var(--cyan); box-shadow: 0 0 8px currentColor; }
.group-count { flex: 0 0 24px; text-align: right; font-family: var(--mono); font-size: 11px; color: var(--cyan); }
.timeline { max-height: 560px; overflow-y: auto; padding-right: 6px; }
.empty { padding: 24px; text-align: center; color: var(--muted); font-size: 12px; }
.event { display: flex; gap: 12px; padding: 8px 10px; border: 1px solid transparent; border-radius: 8px; cursor: pointer; }
.event:hover { background: var(--panel-2); }
.event.active { border-color: var(--line-strong); background: var(--cyan-soft); }
.event-rail { display: flex; flex-direction: column; align-items: center; flex: 0 0 10px; padding-top: 5px; }
.event-rail::after { content: ''; width: 1px; flex: 1; background: var(--line); margin-top: 5px; }
.event-dot { width: 9px; height: 9px; border-radius: 50%; flex: 0 0 auto; box-shadow: 0 0 8px currentColor; }
.event-dot.ok { background: var(--green); color: var(--green); }
.event-dot.fail { background: var(--red); color: var(--red); }
.event-dot.partial { background: var(--amber); color: var(--amber); }
.event-body { flex: 1; min-width: 0; }
.event-top { display: flex; align-items: center; gap: 8px; }
.event-date { font-family: var(--mono); font-size: 11px; color: var(--cyan); }
.event-result { font-size: 9px; padding: 2px 6px; border-radius: 3px; border: 1px solid var(--line); }
.event-result.ok { color: var(--green); }
.event-result.fail { color: var(--red); }
.event-result.partial { color: var(--amber); }
.event-tag { font-size: 9px; color: var(--muted); padding: 2px 6px; border-radius: 3px; background: rgba(255,255,255,0.04); }
.event-title { font-size: 13px; margin: 5px 0 3px; }
.event-title span { color: var(--muted); font-size: 11px; }
.event-desc { font-size: 11px; color: var(--muted); line-height: 1.6; }
.event-meta { font-family: var(--mono); font-size: 9px; color: rgba(115,142,166,0.7); margin-top: 4px; }
.rocket-card { padding: 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel-2); margin-bottom: 10px; }
.card-top { display: flex; justify-content: space-between; align-items: flex-start; }
.card-name { font-size: 14px; color: var(--cyan); }
.card-en { font-size: 10px; color: var(--muted); font-family: var(--mono); margin-top: 2px; }
.card-flag { font-size: 9px; padding: 3px 8px; border-radius: 4px; border: 1px solid var(--line); color: var(--muted); }
.card-flag.reuse { color: var(--green); border-color: rgba(70,230,160,0.3); }
.card-specs { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin: 10px 0; }
.card-specs div { padding: 6px; border: 1px solid var(--line); border-radius: 5px; }
.card-specs span { display: block; font-size: 9px; color: var(--muted); }
.card-specs b { display: block; font-size: 11px; font-family: var(--mono); margin-top: 3px; font-weight: 400; }
.card-note { font-size: 11px; color: var(--muted); line-height: 1.6; }
</style>
