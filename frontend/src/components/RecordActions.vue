<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue';

const props = defineProps<{ label: string; text?: string; disabled?: boolean }>();
const menu = ref<HTMLDetailsElement | null>(null);

function close() {
  const current = menu.value;
  if (!current) return;
  const summary = current.querySelector('summary');
  const restoreFocus = current.contains(document.activeElement) && document.activeElement !== summary;
  current.open = false;
  if (restoreFocus) summary?.focus();
}
function closeOutside(event: PointerEvent) {
  if (event.target instanceof Node && !menu.value?.contains(event.target)) close();
}
function onToggle() {
  if (!menu.value?.open) return;
  if (props.disabled) { close(); return; }
  document.querySelectorAll<HTMLDetailsElement>('.record-actions[open]').forEach(other => {
    if (other !== menu.value) other.open = false;
  });
}
onMounted(() => document.addEventListener('pointerdown', closeOutside));
onUnmounted(() => document.removeEventListener('pointerdown', closeOutside));
</script>

<template>
  <details ref="menu" class="record-actions" :class="{ 'text-actions': text }" @toggle="onToggle" @keydown.esc.stop.prevent="close">
    <summary :aria-label="label" :title="label" :aria-disabled="disabled || undefined" @click="disabled && $event.preventDefault()">
      <template v-if="text">
        <span>{{ text }}</span>
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="m4 5 3 3 3-3" /></svg>
      </template>
      <svg v-else width="18" height="18" viewBox="0 0 18 18" aria-hidden="true">
        <circle cx="4" cy="9" r="1.3" fill="currentColor" />
        <circle cx="9" cy="9" r="1.3" fill="currentColor" />
        <circle cx="14" cy="9" r="1.3" fill="currentColor" />
      </svg>
    </summary>
    <div class="record-action-list" @click="close"><slot /></div>
  </details>
</template>
