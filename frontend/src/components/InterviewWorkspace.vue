<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import type { ApiClient } from '../api';
import type { Company, InterviewSession, Job, Version } from '../types';
import { normalizeVersion } from '../types';
import InterviewPanel from './InterviewPanel.vue';
import ResumePreview from './ResumePreview.vue';

const props = defineProps<{
  active: boolean;
  company: Company | null;
  job: Job | null;
  version: Version | null;
  session: InterviewSession | null;
  generating: boolean;
  canStart: boolean;
  api: ApiClient;
  cloud: boolean;
  waitTask: <T>(id: string, parseResult: (value: unknown) => T) => Promise<T>;
  notify: (message: string, error?: boolean) => void;
  onRefresh: () => Promise<void>;
  onStart: () => Promise<void>;
}>();
const emit = defineEmits<{ (event: 'back'): void }>();
const contextOpen = ref(false);
watch(() => props.active, () => { contextOpen.value = false; });

const companyName = computed(() => props.session ? props.session.company_name || '' : props.company?.name || '');
const jobTitle = computed(() => props.session ? props.session.job_title || '目标职位' : props.job?.title || '');
const versionNumber = computed(() => props.session ? props.session.version_number : props.version?.number);
const requirements = computed(() => props.session ? props.session.job_text || '' : props.version ? props.version.job_text || '' : props.job?.job_text || '');
const previewVersion = computed<Version | null>(() => {
  if (!props.session) return props.version;
  if (!props.session.resume_content) return null;
  return normalizeVersion({
    id: props.session.version_id || props.session.id,
    number: props.session.version_number || 1,
    resume_content: props.session.resume_content,
    module_order: [],
    visual_settings: { template_id: 'template-04', page_width: 'narrow' },
    job_text: props.session.job_text,
  });
});
const previewVisual = computed(() => ({ ...previewVersion.value?.visual_settings, page_width: 'narrow' }));
</script>

<template>
  <div class="interview-page">
    <header class="interview-page-header">
      <button class="button-text" type="button" @click="emit('back')">← 返回简历工作台</button>
      <h1>模拟面试</h1>
      <button v-if="job || session" class="secondary" type="button" :aria-expanded="contextOpen"
        aria-controls="interview-reference-panel" @click="contextOpen = !contextOpen">
        {{ contextOpen ? '收起职位与简历' : '查看职位与简历' }}
      </button>
    </header>
    <p v-if="job || session" class="interview-page-summary">
      <span v-if="companyName">{{ companyName }}</span>
      <span>{{ jobTitle }}</span>
      <span v-if="versionNumber">V{{ versionNumber }}{{ session?.version_deleted ? '（原版本已删除）' : '' }}</span>
    </p>
    <section id="interview-workspace" aria-label="模拟面试问答">
      <div v-if="generating" class="progress-status" role="status" aria-live="polite">
        <span>正在生成面试题和参考回答要点，请稍候…</span>
        <progress aria-label="正在准备模拟面试" />
      </div>
      <div v-else-if="canStart && version" class="interview-start-actions" :class="{ 'interview-ready': !session }">
        <h2 v-if="!session">准备开始面试</h2>
        <p v-if="!session">根据此职位和已保存的 V{{ version.number }} 生成面试题与参考要点。</p>
        <button id="start-interview-here" type="button" @click="onStart">
          用 V{{ version.number }} {{ session ? '开始新面试' : '开始面试' }}
        </button>
      </div>
      <InterviewPanel v-show="!generating && !!session" :job-selected="!!job" :session="session" :show-context="false"
        :api="api" :cloud="cloud" :wait-task="waitTask" :notify="notify" :on-refresh="onRefresh" />
      <div v-if="!session && !canStart && !generating" class="workspace-empty">
        <h2>选择面试使用的简历版本</h2>
        <button class="secondary" type="button" @click="emit('back')">返回简历工作台</button>
      </div>
    </section>

    <aside v-if="contextOpen" id="interview-reference-panel" class="interview-context-panel"
      aria-labelledby="interview-reference-title" @keydown.esc.stop="contextOpen = false">
      <div class="section-heading">
        <h2 id="interview-reference-title">职位与简历</h2>
        <button class="secondary small" type="button" @click="contextOpen = false">收起</button>
      </div>
      <p class="interview-reference-identity">{{ companyName }}<br>{{ jobTitle }}</p>
      <p v-if="versionNumber" class="hint">V{{ versionNumber }} · {{ session ? '本场面试绑定的内容' : '准备使用的已保存版本' }}</p>
      <details open class="interview-reference-section">
        <summary>招聘要求</summary>
        <p class="requirements-text">{{ requirements || '没有保存招聘要求。' }}</p>
      </details>
      <details open class="interview-reference-section">
        <summary>简历内容</summary>
        <ResumePreview v-if="previewVersion" :job="job" :version="previewVersion" :editing="false" :visual="previewVisual"
          :on-field="() => {}" :on-move="() => {}" />
        <p v-else class="hint">没有可显示的简历快照，请返回工作台选择已保存版本。</p>
      </details>
    </aside>
  </div>
</template>
