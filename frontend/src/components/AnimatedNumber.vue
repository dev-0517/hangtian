<script setup>
import { onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  value: { type: Number, default: 0 },
  digits: { type: Number, default: 0 },
})

const shown = ref(props.value)
let frame = 0

watch(() => props.value, (to) => {
  const from = shown.value
  const start = performance.now()
  const duration = 420
  cancelAnimationFrame(frame)
  const step = (now) => {
    const p = Math.min(1, (now - start) / duration)
    const eased = 1 - Math.pow(1 - p, 3)
    shown.value = from + (to - from) * eased
    if (p < 1) frame = requestAnimationFrame(step)
  }
  frame = requestAnimationFrame(step)
})

onUnmounted(() => cancelAnimationFrame(frame))
</script>

<template>{{ shown.toFixed(digits) }}</template>
