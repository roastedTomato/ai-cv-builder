<script setup lang="ts">
import type { Company, Job, Version } from '../types';
import VersionGraph from './VersionGraph.vue';
import RecordActions from './RecordActions.vue';

defineProps<{
  companies: Company[];
  selectedCompanyId: string | null;
  selectedJobId: string | null;
  selectedVersionId: string | null;
}>();

const emit = defineEmits<{
  (event: 'select-company', company: Company): void;
  (event: 'select-job', company: Company, job: Job, version?: Version): void;
  (event: 'rename-company', company: Company): void;
  (event: 'delete-company', company: Company): void;
  (event: 'edit-job', company: Company, job: Job): void;
  (event: 'delete-job', job: Job): void;
  (event: 'delete-version', job: Job, version: Version): void;
  (event: 'add-job'): void;
}>();
</script>

<template>
  <div id="company-list" class="company-tree">
    <p v-if="!companies.length" class="hint">还没有公司记录。点击“＋ 公司”开始。</p>
    <section v-for="company in companies" :key="company.id" class="company-branch">
      <div class="record-row company-row" :class="{ selected: company.id === selectedCompanyId }">
        <button class="record-select company-select" type="button"
          :aria-expanded="company.id === selectedCompanyId" :aria-controls="`company-jobs-${company.id}`"
          @click="emit('select-company', company)"><span class="tree-label">{{ company.name }}</span><span class="tree-chevron" aria-hidden="true"></span></button>
        <RecordActions :label="`${company.name}的更多操作`">
          <button type="button" :aria-label="`${company.name}的公司资料`" @click="emit('rename-company', company)">公司资料</button>
          <button class="delete-action" type="button" :aria-label="`删除${company.name}及其职位和版本`" @click="emit('delete-company', company)">删除公司</button>
        </RecordActions>
      </div>
      <div :id="`company-jobs-${company.id}`" class="company-children" :hidden="company.id !== selectedCompanyId">
        <p v-if="!company.jobs?.length" class="hint">还没有职位。</p>
        <div v-for="job in company.jobs || []" :key="job.id" class="job-branch">
          <div class="record-row job-row" :class="{ selected: job.id === selectedJobId }">
            <button class="record-select job-select" type="button" :aria-pressed="job.id === selectedJobId" @click="emit('select-job', company, job)">
              <span class="tree-label">{{ job.title }}</span><span class="tree-chevron" aria-hidden="true"></span>
            </button>
            <RecordActions :label="`${job.title}的更多操作`">
              <button type="button" :aria-label="`修改${job.title}`" @click="emit('edit-job', company, job)">修改职位</button>
              <button class="delete-action" type="button" :aria-label="`删除${job.title}及其版本`" @click="emit('delete-job', job)">删除职位</button>
            </RecordActions>
          </div>
          <VersionGraph v-if="job.versions?.length" :job="job" :selected-id="selectedVersionId"
            @select="emit('select-job', company, job, $event)"
            @delete="(item, version) => emit('delete-version', item, version)" />
        </div>
        <button v-if="company.id === selectedCompanyId" id="add-job" class="add-job-inline" type="button" @click="emit('add-job')">＋ 添加职位</button>
      </div>
    </section>
  </div>
</template>
