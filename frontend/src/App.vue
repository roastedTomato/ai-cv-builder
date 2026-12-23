<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import { api, errorMessage, isCloud, json, objectResult, queuedTask, stringField, waitTask } from './api';
import type { BaseResumeData, Company, InterviewSession, Job, Template, Version, VisualSettings } from './types';
import { normalizeVersion, sidebarModules } from './types';
import BaseResume from './components/BaseResume.vue';
import CompanyTree from './components/CompanyTree.vue';
import InterviewWorkspace from './components/InterviewWorkspace.vue';
import ResumePreview from './components/ResumePreview.vue';
import RecordActions from './components/RecordActions.vue';

const colors = [
  { value: '#2C5263', name: '墨染蓝' }, { value: '#16766d', name: '青碧' },
  { value: '#647a9e', name: '雾蓝' }, { value: '#707956', name: '苔绿' },
  { value: '#7a4b78', name: '暮紫' }, { value: '#927559', name: '素纸' },
];
const widths = [
  { value: 'narrow', name: '古典雅宋', width: '窄幅' },
  { value: 'standard', name: '简约内敛', width: '标准' },
  { value: 'wide', name: '现代留白', width: '宽幅' },
];
const visualDefaults: VisualSettings = { template_id: 'template-04', color: '#2C5263', page_width: 'standard' };
const snapshot = (version: Version | null) => version ? JSON.stringify({
  resume_content: version.resume_content, module_order: version.module_order,
  visual_settings: version.visual_settings,
}) : '';

const base = ref<BaseResumeData | null>(null);
const companies = ref<Company[]>([]);
const templates = ref<Template[]>([]);
const selectedCompanyId = ref<string | null>(null);
const selectedJobId = ref<string | null>(null);
const selectedVersionId = ref<string | null>(null);
const draft = ref<Version | null>(null);
const savedSnapshot = ref('');
const editing = ref(false);
const savingVersion = ref(false);
const saveFeedback = ref<{ text: string; error: boolean } | null>(null);
const visual = ref<VisualSettings>({ ...visualDefaults });
const activeTab = ref<'versions' | 'interview'>(window.location.hash === '#interview' ? 'interview' : 'versions');
const baseResumePage = ref(window.location.hash === '#base-resume');
const interviewPage = computed(() => !baseResumePage.value && activeTab.value === 'interview');

function scrollPageTop() {
  void nextTick(() => {
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
  });
}

function updatePage() {
  baseResumePage.value = window.location.hash === '#base-resume';
  activeTab.value = window.location.hash === '#interview' ? 'interview' : 'versions';
  scrollPageTop();
}

onMounted(() => window.addEventListener('hashchange', updatePage));
onUnmounted(() => window.removeEventListener('hashchange', updatePage));

const appearanceOpen = ref(false);
const navigationMin = 260;
const navigationMax = 380;
const navigationWidth = ref(300);
let resizeStartX = 0;
let resizeStartWidth = 0;

function setNavigationWidth(width: number) {
  navigationWidth.value = Math.max(navigationMin, Math.min(navigationMax, width));
}

function startNavigationResize(event: PointerEvent) {
  if (event.button !== 0 || !event.isPrimary) return;
  resizeStartX = event.clientX;
  resizeStartWidth = navigationWidth.value;
  (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
}

function moveNavigationResize(event: PointerEvent) {
  if (!(event.currentTarget as HTMLElement).hasPointerCapture(event.pointerId)) return;
  setNavigationWidth(resizeStartWidth + event.clientX - resizeStartX);
}

const currentInterview = ref<InterviewSession | null>(null);
const companyFormOpen = ref(false);
const companyDialog = ref<HTMLDialogElement | null>(null);
const companyFormInitial = ref('');
const companyEditId = ref<string | null>(null);
const savingCompany = ref(false);
const companyForm = ref({ name: '', website: '', description: '', notes: '' });
const jobFormOpen = ref(false);
const jobFormCompanyId = ref<string | null>(null);
const savingJob = ref(false);
const jobUploading = ref(false);
let jobUploadEpoch = 0;
const jobEditRevision = ref(0);
const jobTitle = ref('');
const jobText = ref('');
const jobEditing = ref(false);
const jobDetailsOpen = ref(false);
const editJobTitle = ref('');
const editJobText = ref('');
const uploadState = ref('');
const editUploadState = ref('');
const busy = ref<'generate' | 'export' | 'interview' | null>(null);
const notice = ref<{ text: string; error: boolean } | null>(null);
const cloud = isCloud();

const selectedCompany = computed(() => companies.value.find(item => item.id === selectedCompanyId.value) || null);
const selectedJob = computed(() => selectedCompany.value?.jobs?.find(item => item.id === selectedJobId.value) || null);
const storedVersion = computed(() => selectedJob.value?.versions?.find(item => item.id === selectedVersionId.value) || null);
const currentVersion = computed(() => draft.value || storedVersion.value);
const interviewStartVersion = computed(() => storedVersion.value || selectedJob.value?.versions?.find(
  version => version.id === currentInterview.value?.version_id,
));
const showAppearance = computed(() => appearanceOpen.value && currentVersion.value && activeTab.value === 'versions');
watch(companyFormOpen, async open => {
  await nextTick();
  const dialog = companyDialog.value;
  if (open && dialog && !dialog.open) {
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', '');
  }
});

const dirty = computed(() => editing.value && draft.value !== null && snapshot(draft.value) !== savedSnapshot.value);
const hasGenerated = computed(() => Boolean(selectedJob.value?.has_generated || selectedJob.value?.versions?.length));
const currentMeta = computed(() => selectedJob.value
  ? currentVersion.value ? editing.value ? `正在编辑 · 来源 V${currentVersion.value.number}` : `V${currentVersion.value.number}`
    : `招聘要求已保存 · ${selectedJob.value.versions?.length || 0} 个简历版本`
  : '从左侧选择公司和职位，查看简历版本。');
let selectionEpoch = 0;
let interviewRequest = 0;
let applicationsRequest = 0;

watch(selectedVersionId, id => {
  if (id) sessionStorage.setItem('cv-selected-version', id);
  else sessionStorage.removeItem('cv-selected-version');
});

async function enterInterview() {
  if (!await beforeSwitch()) return;
  editing.value = false;
  appearanceOpen.value = false;
  baseResumePage.value = false;
  activeTab.value = 'interview';
  window.location.hash = 'interview';
  scrollPageTop();
  await run(refreshInterviewView);
}

function leaveInterview() {
  activeTab.value = 'versions';
  window.location.hash = 'workspace';
  scrollPageTop();
}

function invalidateInterview() {
  interviewRequest += 1;
  currentInterview.value = null;
  sessionStorage.removeItem('cv-selected-interview');
}

function selectionMatches(epoch: number, jobId: string, versionId?: string): boolean {
  return selectionEpoch === epoch && selectedJobId.value === jobId &&
    (versionId === undefined || selectedVersionId.value === versionId);
}

function notify(text: string, error = false) {
  notice.value = { text, error };
  window.setTimeout(() => { if (notice.value?.text === text) notice.value = null; }, 5000);
}

async function run(action: () => Promise<void>) {
  try { await action(); } catch (error) { notify(errorMessage(error), true); }
}

async function refreshApplications(): Promise<Company[]> {
  const request = ++applicationsRequest;
  const data = await api<{ companies: Company[] }>('/api/applications');
  if (request !== applicationsRequest) return companies.value;
  companies.value = data.companies || [];
  if (selectedCompanyId.value && !selectedCompany.value) {
    selectedCompanyId.value = null;
    clearSelection();
  } else if (selectedJobId.value && !selectedJob.value) {
    clearSelection();
  } else if (selectedVersionId.value && !storedVersion.value &&
    !(editing.value && selectedJob.value?.resume_draft?.id === selectedVersionId.value)) {
    selectionEpoch += 1;
    selectedVersionId.value = null;
    draft.value = null;
    savedSnapshot.value = '';
    visual.value = { ...visualDefaults };
    editing.value = false;
  }
  return companies.value;
}

async function refreshInterviews(jobId = selectedJobId.value): Promise<InterviewSession | null> {
  const request = ++interviewRequest;
  if (!jobId) { invalidateInterview(); return null; }
  const list = await api<InterviewSession[]>(`/api/interviews?job_id=${encodeURIComponent(jobId)}`);
  if (request !== interviewRequest || selectedJobId.value !== jobId || !selectedJob.value) return null;
  let latest = list[0] ? await api<InterviewSession>(`/api/interviews/${encodeURIComponent(list[0].id)}`) : null;
  if (request !== interviewRequest || selectedJobId.value !== jobId || !selectedJob.value) return null;
  if (request !== interviewRequest || selectedJobId.value !== jobId || !selectedJob.value) return null;
  currentInterview.value = latest;
  if (latest) sessionStorage.setItem('cv-selected-interview', latest.id);
  else sessionStorage.removeItem('cv-selected-interview');
  return latest;
}

let interviewTimer: number | undefined;
onMounted(async () => {
  await window.cvAuth?.ready;
  if (cloud && document.querySelector('main')?.hidden) return;
  try {
    const [loadedBase, loadedTemplates, applications] = await Promise.all([
      api<BaseResumeData | null>('/api/resume'), api<Template[]>('/api/templates'),
      api<{ companies: Company[] }>('/api/applications'),
    ]);
    base.value = loadedBase;
    templates.value = loadedTemplates;
    companies.value = applications.companies || [];
    const jobId = sessionStorage.getItem('cv-selected-job');
    const parent = companies.value.find(company => company.jobs?.some(job => job.id === jobId));
    if (parent && jobId) {
      selectedCompanyId.value = parent.id;
      selectedJobId.value = jobId;
      const savedVersionId = sessionStorage.getItem('cv-selected-version');
      const savedVersion = selectedJob.value?.versions.find(version => version.id === savedVersionId);
      if (savedVersion) showVersion(savedVersion);
      const epoch = ++selectionEpoch;
      const request = ++interviewRequest;
      const list = await api<InterviewSession[]>(`/api/interviews?job_id=${encodeURIComponent(jobId)}`);
      if (selectionMatches(epoch, jobId) && request === interviewRequest) {
        const saved = sessionStorage.getItem('cv-selected-interview');
        const interview = list.find(item => item.id === saved) || list[0];
        if (interview) {
          const loaded = await api<InterviewSession>(`/api/interviews/${encodeURIComponent(interview.id)}`);
          if (selectionMatches(epoch, jobId) && request === interviewRequest) {
            currentInterview.value = loaded;
          }
        }
      }
    }
  } catch (error) { notify(errorMessage(error), true); }
  interviewTimer = window.setInterval(() => {
    if (activeTab.value !== 'interview' || !currentInterview.value ||
      !['new', 'question_pending', 'reference_pending', 'feedback_pending'].includes(currentInterview.value.status)) return;
    void run(async () => { await refreshInterviews(); });
  }, 5000);
});
onUnmounted(() => { if (interviewTimer) window.clearInterval(interviewTimer); });

async function saveVersion(asNew: boolean): Promise<boolean> {
  if (savingVersion.value) return false;
  if (!draft.value || !selectedJob.value || !selectedVersionId.value) {
    saveFeedback.value = { text: '当前简历的来源版本不可用，请重新选择职位和版本。', error: true };
    return false;
  }
  const jobId = selectedJob.value.id;
  const versionId = selectedVersionId.value;
  const epoch = selectionEpoch;
  if (!asNew && !storedVersion.value) {
    saveFeedback.value = { text: '来源版本已删除，请使用「另存为新版本」保留当前内容。', error: true };
    return false;
  }
  savingVersion.value = true;
  saveFeedback.value = { text: asNew ? '正在另存为新版本…' : '正在保存…', error: false };
  try {
    const candidate = normalizeVersion({ ...draft.value, visual_settings: visual.value });
    const endpoint = asNew ? '/edits' : '';
    const version = await api<Version>(`/api/jobs/${encodeURIComponent(jobId)}/versions/${encodeURIComponent(versionId)}${endpoint}`,
      json(asNew ? 'POST' : 'PUT', { resume_content: candidate.resume_content, module_order: candidate.module_order, visual_settings: candidate.visual_settings }));
    const next = normalizeVersion(version);
    const job = companies.value.flatMap(company => company.jobs).find(item => item.id === jobId);
    if (job) {
      const index = job.versions.findIndex(item => item.id === next.id);
      if (index >= 0) job.versions[index] = next;
      else job.versions.push(next);
    }
    if (!selectionMatches(epoch, jobId, versionId)) return false;
    selectedVersionId.value = next.id;
    draft.value = next;
    editing.value = false;
    savedSnapshot.value = snapshot(next);
    if (asNew) {
      const message = `已另存为 V${next.number}，原版本保留。`;
      saveFeedback.value = { text: message, error: false };
      notify(message);
    } else {
      saveFeedback.value = { text: `V${next.number} 已保存。`, error: false };
    }
    return true;
  } catch (error) {
    const message = errorMessage(error);
    saveFeedback.value = { text: `保存失败。${message}`, error: true };
    notify(message, true);
    return false;
  }
  finally { savingVersion.value = false; }
}

async function beforeSwitch(): Promise<boolean> {
  if (savingVersion.value || savingJob.value) return false;
  if ((jobFormOpen.value || jobEditing.value) && !closeJobForm()) return false;
  if (!dirty.value) return true;
  const choice = prompt('当前版本有未保存修改。输入“保存”覆盖当前版本，输入“放弃”丢弃，或取消以留在当前版本。', '保存');
  if (choice === '保存') return saveVersion(false);
  if (choice === '放弃') { draft.value = storedVersion.value ? normalizeVersion(storedVersion.value) : null; editing.value = false; return true; }
  return false;
}

function clearSelection() {
  jobDetailsOpen.value = false;
  saveFeedback.value = null;
  selectionEpoch += 1;
  selectedJobId.value = null;
  selectedVersionId.value = null;
  draft.value = null;
  editing.value = false;
  jobEditing.value = false;
  invalidateInterview();
  sessionStorage.removeItem('cv-selected-job');
}

async function selectCompany(company: Company) {
  if (!await beforeSwitch()) return;
  selectedCompanyId.value = selectedCompanyId.value === company.id ? null : company.id;
  clearSelection();
  jobFormOpen.value = false;
}

async function selectJob(company: Company, job: Job, version?: Version) {
  if (version && selectedJob.value?.id === job.id) return selectVersion(version);
  if (!await beforeSwitch()) return;
  selectedCompanyId.value = company.id;
  selectedJobId.value = job.id;
  saveFeedback.value = null;
  selectionEpoch += 1;
  selectedVersionId.value = null;
  draft.value = null;
  editing.value = false;
  jobEditing.value = false;
  invalidateInterview();
  sessionStorage.setItem('cv-selected-job', job.id);
  if (version) showVersion(version);
  else jobDetailsOpen.value = true;
  await run(async () => { await refreshInterviews(job.id); });
}

async function selectVersion(version: Version) {
  if (!await beforeSwitch()) return;
  showVersion(version);
}

function showVersion(version: Version) {
  jobDetailsOpen.value = false;
  appearanceOpen.value = false;
  const next = normalizeVersion(version);
  selectionEpoch += 1;
  saveFeedback.value = null;
  selectedVersionId.value = version.id;
  draft.value = next;
  visual.value = { ...visualDefaults, ...next.visual_settings };
  savedSnapshot.value = snapshot(next);
  editing.value = false;
}

async function openDraft() {
  if (!await beforeSwitch()) return;
  const saved = selectedJob.value?.resume_draft;
  if (!saved) return;
  saveFeedback.value = null;
  selectionEpoch += 1;
  selectedVersionId.value = saved.id;
  draft.value = normalizeVersion(saved);
  visual.value = { ...visualDefaults, ...saved.visual_settings };
  savedSnapshot.value = snapshot(draft.value);
  activeTab.value = 'versions';
  editing.value = true;
  appearanceOpen.value = false;
}

function openCompanyForm(company?: Company) {
  if (savingCompany.value) return;
  companyEditId.value = company?.id ?? null;
  companyForm.value = {
    name: company?.name ?? '',
    website: company?.website ?? '',
    description: company?.description ?? '',
    notes: company?.notes ?? '',
  };
  companyFormInitial.value = JSON.stringify(companyForm.value);
  companyFormOpen.value = true;
}

function closeAppearance() {
  appearanceOpen.value = false;
}

function closeCompanyForm() {
  if (savingCompany.value) return;
  if (JSON.stringify(companyForm.value) !== companyFormInitial.value &&
      !confirm('公司资料尚未保存，确定放弃修改？')) return;
  companyDialog.value?.close?.();
  companyFormOpen.value = false;
}

async function openJobForm() {
  if (!selectedCompany.value || !await beforeSwitch()) return;
  jobFormCompanyId.value = selectedCompany.value.id;
  jobTitle.value = '';
  jobText.value = '';
  uploadState.value = '';
  jobUploadEpoch += 1;
  jobUploading.value = false;
  jobFormOpen.value = true;
  await nextTick();
  document.getElementById('job-title')?.focus();
}

function closeJobForm(): boolean {
  if (savingJob.value) return false;
  const changed = jobFormOpen.value
    ? jobTitle.value.trim() || jobText.value.trim()
    : jobEditing.value && (editJobTitle.value !== selectedJob.value?.title || editJobText.value !== (selectedJob.value?.job_text || ''));
  if ((changed || jobUploading.value) && !confirm('职位资料尚未保存，确定放弃修改？')) return false;
  jobUploadEpoch += 1;
  jobUploading.value = false;
  jobFormOpen.value = false;
  jobEditing.value = false;
  uploadState.value = '';
  editUploadState.value = '';
  return true;
}

async function saveCompany() {
  if (savingCompany.value) return;
  savingCompany.value = true;
  try {
    await run(async () => {
      const id = companyEditId.value;
      const endpoint = id ? `/api/companies/${encodeURIComponent(id)}` : '/api/companies';
      if (!id && !await beforeSwitch()) return;
      const company = await api<Company>(endpoint, json(id ? 'PATCH' : 'POST', companyForm.value));
      await refreshApplications();
      if (!id) {
        selectedCompanyId.value = company.id;
        clearSelection();
      }
      companyDialog.value?.close?.();
      companyFormOpen.value = false;
      notify('公司资料已保存。');
    });
  } finally {
    savingCompany.value = false;
  }
}

async function deleteCompany(company: Company) {
  await run(async () => {
    if (!confirm(`永久删除“${company.name}”及其所有岗位和简历版本？`) || !await beforeSwitch()) return;
    await api(`/api/companies/${encodeURIComponent(company.id)}`, { method: 'DELETE' });
    if (selectedCompanyId.value === company.id) { selectedCompanyId.value = null; clearSelection(); }
    if (companyEditId.value === company.id) companyFormOpen.value = false;
    await refreshApplications();
    notify('公司及其岗位和版本已删除。');
  });
}

async function createJob() {
  if (!jobFormCompanyId.value || savingJob.value || jobUploading.value) return;
  const companyId = jobFormCompanyId.value;
  savingJob.value = true;
  let created: { company: Company; job: Job } | undefined;
  try {
    await run(async () => {
      const job = await api<Job>(`/api/companies/${encodeURIComponent(companyId)}/jobs`,
        json('POST', { title: jobTitle.value.trim(), job_text: jobText.value.trim() }));
      jobFormOpen.value = false;
      jobTitle.value = ''; jobText.value = ''; uploadState.value = '';
      const next = await refreshApplications();
      const company = next.find(item => item.id === companyId);
      if (company) created = { company, job };
      notify('职位已保存。');
    });
  } finally {
    savingJob.value = false;
  }
  if (created) await selectJob(created.company, created.job);
}

async function extractJobFile(file: File | undefined, setText: (text: string) => void, setState: (text: string) => void) {
  if (!file) return;
  setState('正在提取招聘要求…');
  try {
    let result: { text: string };
    if (cloud) {
      const upload = await api<{ url: string; key: string }>('/api/uploads', json('POST', { filename: file.name, size: file.size }));
      const put = await fetch(upload.url, { method: 'PUT', body: file });
      if (!put.ok) throw Error('文件上传失败，请重试。');
      const queued = queuedTask(await api('/api/jobs/extract', json('POST', { key: upload.key })));
      result = { text: await waitTask(queued.task_id, value => stringField(value, 'text')) };
    } else {
      const form = new FormData(); form.append('file', file);
      result = { text: stringField(await api('/api/jobs/extract', { method: 'POST', body: form }), 'text') };
    }
    setText(result.text);
    setState('文字已提取。请检查并修改后保存。');
  } catch (error) { setState(errorMessage(error)); notify(errorMessage(error), true); }
}

async function uploadJob(event: Event, editingJob = false) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file || savingJob.value) return;
  input.value = '';
  const upload = ++jobUploadEpoch;
  jobUploading.value = true;
  try {
    await extractJobFile(file, text => {
      if (upload !== jobUploadEpoch) return;
      if (editingJob) editJobText.value = text;
      else jobText.value = text;
    }, text => {
      if (upload !== jobUploadEpoch) return;
      if (editingJob) editUploadState.value = text;
      else uploadState.value = text;
    });
  } finally {
    if (upload === jobUploadEpoch) jobUploading.value = false;
  }
}

async function editJob(company: Company, job: Job) {
  if (!await beforeSwitch()) return;
  if (selectedJobId.value !== job.id) await selectJob(company, job);
  selectedCompanyId.value = company.id;
  selectedJobId.value = job.id;
  jobEditRevision.value = Number(job.revision || 0);
  editJobTitle.value = job.title;
  editJobText.value = job.job_text || '';
  editUploadState.value = '';
  jobEditing.value = true;
  await nextTick();
  document.getElementById('job-edit-title')?.focus();
}

async function saveJob() {
  if (!selectedJob.value || savingJob.value || jobUploading.value) return;
  const jobId = selectedJob.value.id;
  savingJob.value = true;
  try {
    await run(async () => {
      await api(`/api/jobs/${encodeURIComponent(jobId)}`,
        json('PATCH', { title: editJobTitle.value.trim(), job_text: editJobText.value.trim(), expected_revision: jobEditRevision.value }));
      jobEditing.value = false; editUploadState.value = '';
      await refreshApplications();
      notify('职位和招聘要求已保存；已有版本保持原快照。');
    });
  } finally {
    savingJob.value = false;
  }
}

async function deleteJob(job: Job) {
  await run(async () => {
    if (!confirm(`永久删除“${job.title}”及其全部简历版本？`) || !await beforeSwitch()) return;
    await api(`/api/jobs/${encodeURIComponent(job.id)}`, { method: 'DELETE' });
    if (selectedJobId.value === job.id) clearSelection();
    await refreshApplications(); notify('岗位及其版本已删除。');
  });
}

async function deleteVersion(job: Job, version: Version) {
  await run(async () => {
    if (!confirm(`永久删除 V${version.number}？其他版本和编号保持不变。`) || !await beforeSwitch()) return;
    await api(`/api/jobs/${encodeURIComponent(job.id)}/versions/${encodeURIComponent(version.id)}`, { method: 'DELETE' });
    if (selectedVersionId.value === version.id) { selectedVersionId.value = null; draft.value = null; editing.value = false; }
    await refreshApplications(); await refreshInterviews(); notify(`V${version.number} 已删除。`);
  });
}

async function createVersion() {
  if (!selectedJob.value || hasGenerated.value || busy.value) return;
  const jobId = selectedJob.value.id;
  const epoch = selectionEpoch;
  busy.value = 'generate';
  try {
    let result: Version;
    if (cloud) {
      const queued = queuedTask(await api(`/api/jobs/${encodeURIComponent(jobId)}/versions`, json('POST', {})));
      result = await waitTask(queued.task_id, value => {
        const version = objectResult(value).version;
        return objectResult(version) as unknown as Version;
      });
    } else {
      result = await api<Version>(`/api/jobs/${encodeURIComponent(jobId)}/versions`, json('POST', {}));
    }
    await refreshApplications();
    if (!selectionMatches(epoch, jobId)) return;
    const next = normalizeVersion(result);
    selectedVersionId.value = next.id; draft.value = next;
    visual.value = { ...visualDefaults, ...next.visual_settings };
    savedSnapshot.value = snapshot(next); editing.value = false;
    notify('已生成 V1，可以编辑、保存或另存为新版本。');
  } catch (error) { notify(errorMessage(error), true); }
  finally { busy.value = null; }
}

function updateVisual(key: keyof VisualSettings, value: string) {
  if (!currentVersion.value || savingVersion.value) return;
  saveFeedback.value = null;
  const next = { ...visual.value, [key]: value };
  visual.value = next;
  draft.value = { ...normalizeVersion(draft.value || currentVersion.value), visual_settings: next };
  editing.value = true;
}

function updateField(path: string, value: string) {
  if (!editing.value || !currentVersion.value) return;
  const next = normalizeVersion(draft.value || currentVersion.value);
  const parts = path.split('.');
  let target: unknown = next.resume_content;
  for (const part of parts.slice(0, -1)) {
    if (!target || typeof target !== 'object') return;
    target = (target as Record<string, unknown>)[part];
  }
  if (target && typeof target === 'object') (target as Record<string, unknown>)[parts.at(-1)!] = value;
  draft.value = next;
}

function moveModule(key: string, direction: -1 | 1) {
  if (!currentVersion.value) return;
  const next = normalizeVersion(draft.value || currentVersion.value);
  const from = next.module_order.indexOf(key);
  let to = from + direction;
  if (visual.value.template_id === 'template-06') {
    const onSidebar = sidebarModules.includes(key);
    while (to >= 0 && to < next.module_order.length && sidebarModules.includes(next.module_order[to]) !== onSidebar) {
      to += direction;
    }
  }
  if (from >= 0 && to >= 0 && to < next.module_order.length) {
    [next.module_order[from], next.module_order[to]] = [next.module_order[to], next.module_order[from]];
  }
  draft.value = next;
}

function cancelVersion() {
  appearanceOpen.value = false;
  const restored = storedVersion.value ? normalizeVersion(storedVersion.value) : null;
  saveFeedback.value = null;
  draft.value = restored;
  visual.value = { ...visualDefaults, ...(restored?.visual_settings || {}) };
  editing.value = false;
  notify('已放弃本次未保存修改。');
}

async function exportResume(format: 'docx' | 'pdf') {
  if (!currentVersion.value || editing.value || !selectedJobId.value || busy.value) return;
  busy.value = 'export';
  try {
    if (cloud) {
      const queued = queuedTask(await api('/api/export', json('POST', {
        job_id: selectedJobId.value, version_id: selectedVersionId.value, template_id: visual.value.template_id, format,
      })));
      await waitTask(queued.task_id, objectResult);
      const file = await api<{ url: string; format: string }>(`/api/download/${queued.task_id}`);
      const link = document.createElement('a'); link.href = file.url; link.download = `resume.${file.format}`; link.click();
    } else {
      const response = await api<Response>('/api/export', json('POST', {
        template_id: visual.value.template_id, format,
        resume_content: currentVersion.value.resume_content,
        module_order: currentVersion.value.module_order,
        visual_settings: visual.value,
      }));
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a'); link.href = url; link.download = `resume.${format}`; link.click();
      URL.revokeObjectURL(url);
    }
    notify('文件已导出。');
  } catch (error) { notify(errorMessage(error), true); }
  finally { busy.value = null; }
}

async function startInterview() {
  if (!currentVersion.value || !selectedJob.value || !selectedVersionId.value || busy.value || !await beforeSwitch()) return;
  const jobId = selectedJob.value?.id;
  const versionId = selectedVersionId.value;
  if (!jobId || !versionId) return;
  const epoch = selectionEpoch;
  await run(async () => {
    const request = interviewRequest + 1;
    const existing = await refreshInterviews(jobId);
    if (!selectionMatches(epoch, jobId, versionId) || request !== interviewRequest) return;
    if (existing && !confirm('开始新面试会删除该职位之前保存的面试记录，确定继续吗？')) return;
    busy.value = 'interview';
    activeTab.value = 'interview';
    window.location.hash = 'interview';
    scrollPageTop();
    try {
      const url = `/api/jobs/${encodeURIComponent(jobId)}/versions/${encodeURIComponent(versionId)}/interviews`;
      if (cloud) {
        const queued = await api<unknown>(url, json('POST', {}));
        if (!selectionMatches(epoch, jobId, versionId)) return;
        const session = await api<InterviewSession>(`/api/interviews/${encodeURIComponent(stringField(queued, 'session_id'))}`);
        if (selectionMatches(epoch, jobId, versionId)) currentInterview.value = session;
        await waitTask(queuedTask(queued).task_id, objectResult);
      } else {
        const session = await api<InterviewSession>(url, json('POST', {}));
        if (!selectionMatches(epoch, jobId, versionId)) return;
        currentInterview.value = session;
      }
      if (selectionMatches(epoch, jobId, versionId)) await refreshInterviews(jobId);
    } finally { busy.value = null; }
  });
}

async function restartInterview() {
  const version = interviewStartVersion.value;
  if (!version || busy.value || editing.value) return;
  if (selectedVersionId.value !== version.id) showVersion(version);
  await startInterview();
}

function resetWorkspace() {
  companies.value = []; selectedCompanyId.value = null; clearSelection();
}
function onBaseChange(value: BaseResumeData | null) { base.value = value; }
async function refreshInterviewView() { await refreshInterviews(); }
</script>

<template>
  <header v-show="!interviewPage" class="atelier-header" :class="{ 'base-page': baseResumePage }" :style="{ '--navigation-width': navigationWidth + 'px' }">
    <div class="atelier-title">
      <h1>{{ baseResumePage ? '基础简历' : '简历工作台' }}</h1>
      <a v-if="baseResumePage" class="button secondary page-nav-button" href="#workspace">← 返回工作台</a>
      <a v-else class="button secondary page-nav-button" href="#base-resume">基础简历 →</a>
    </div>
    <div class="atelier-status">
      <button id="auth-logout" type="button" :hidden="!cloud">退出登录</button>
    </div>
  </header>

  <BaseResume v-show="baseResumePage" :base="base" :on-base-change="onBaseChange" :api="api" :cloud="cloud"
    :wait-task="waitTask" :notify="notify" :before-reset="beforeSwitch" :on-reset="async () => resetWorkspace()" />

  <div v-show="!baseResumePage && !interviewPage" class="workspace wide-preview" :style="{ '--navigation-width': navigationWidth + 'px' }">
    <aside id="application-navigation" class="card navigation" :inert="savingJob || undefined">
      <div class="section-heading"><h2>公司与职位</h2><button id="add-company" class="secondary small" type="button" @click="openCompanyForm()" :disabled="savingCompany">＋ 公司</button></div>
      <CompanyTree :companies="companies" :selected-company-id="selectedCompanyId" :selected-job-id="selectedJobId"
        :selected-version-id="selectedVersionId" @select-company="selectCompany" @select-job="selectJob"
        @rename-company="openCompanyForm" @delete-company="deleteCompany"
        @edit-job="editJob" @delete-job="deleteJob" @delete-version="deleteVersion" @add-job="openJobForm" />
      <div class="navigation-resize" role="separator" tabindex="0" aria-orientation="vertical"
        aria-label="调整公司与职位栏宽度" aria-controls="application-navigation"
        :aria-valuemin="navigationMin" :aria-valuemax="navigationMax" :aria-valuenow="navigationWidth"
        @pointerdown="startNavigationResize" @pointermove="moveNavigationResize"
        @keydown.left.prevent="setNavigationWidth(navigationWidth - 10)"
        @keydown.right.prevent="setNavigationWidth(navigationWidth + 10)"
        @keydown.home.prevent="setNavigationWidth(navigationMin)"
        @keydown.end.prevent="setNavigationWidth(navigationMax)" />
    </aside>

    <section class="resume-column">
      <section v-if="jobFormOpen" id="job-form-wrap" class="job-entry-form">
        <h2>添加职位</h2>
        <p class="entry-company">{{ companies.find(company => company.id === jobFormCompanyId)?.name }}</p>
        <form id="job-form" class="compact-form" @submit.prevent="createJob">
          <label>职位名称<input id="job-title" v-model="jobTitle" placeholder="例如：数据分析师" required /></label>
          <label>招聘要求<textarea id="job-text" v-model="jobText" rows="14" placeholder="粘贴职位职责、任职要求等招聘原文" required /></label>
          <label class="button secondary">上传 DOCX / DOC / PDF<input id="job-upload" type="file" :disabled="jobUploading || savingJob" accept=".docx,.doc,.pdf" @change="uploadJob($event)" /></label>
          <p id="job-upload-state" class="hint" role="status">{{ uploadState }}</p>
          <div class="form-actions"><button type="submit" :disabled="savingJob || jobUploading">保存职位</button>
          <button id="cancel-job" class="button-text" type="button" @click="closeJobForm" :disabled="savingJob">取消</button></div>
        </form>
      </section>

      <section v-else-if="jobEditing && selectedJob" class="job-entry-form">
        <h2>修改职位</h2>
        <p class="entry-company">{{ selectedCompany?.name }}</p>
          <form id="job-edit-form" @submit.prevent="saveJob">
            <label>职位名称<input id="job-edit-title" v-model="editJobTitle" required /></label>
            <label>招聘要求<textarea id="job-edit-text" v-model="editJobText" rows="14" required /></label>
            <label class="button secondary">上传 DOCX / DOC / PDF<input id="job-edit-upload" type="file" :disabled="jobUploading || savingJob" accept=".docx,.doc,.pdf" @change="uploadJob($event, true)" /></label>
            <p id="job-edit-upload-state" class="hint" role="status">{{ editUploadState }}</p>
            <div class="form-actions"><button type="submit" :disabled="savingJob || jobUploading">保存修改</button>
              <button id="cancel-job-edit" class="button-text" type="button" @click="closeJobForm" :disabled="savingJob">取消</button></div>
          </form>
      </section>
      <section v-else-if="!selectedJob" class="workspace-empty">
        <h2>{{ selectedCompany ? selectedCompany.name : companies.length ? '选择公司或职位' : '从一家公司开始' }}</h2>
        <p>{{ selectedCompany ? '选择左侧职位，或添加一个新职位。' : companies.length ? '从左侧继续已有记录，或添加新的目标公司。' : '添加目标公司，再保存职位和招聘要求。' }}</p>
        <button v-if="selectedCompany" type="button" @click="openJobForm">添加职位</button>
        <button v-else type="button" @click="openCompanyForm()">添加公司</button>
      </section>
      <template v-else>

      <div class="section-heading"><div class="current-heading">
        <h2 id="current-title">{{ selectedJob ? `${selectedCompany?.name || ''} · ${selectedJob.title}` : '选择一个岗位' }}</h2>
        <p id="current-meta" class="hint" :class="{ 'current-version-label': currentVersion }">{{ currentMeta }}</p>
        <p v-if="saveFeedback" id="resume-save-status" class="hint" :class="{ error: saveFeedback.error }"
          role="status">{{ saveFeedback.text }}</p>
      </div>
        <button v-if="!editing" id="tab-interview" class="interview-entry" type="button" :disabled="!!busy" @click="enterInterview">
          <span>模拟面试</span>
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4" /></svg>
        </button>
      </div>
      <details v-if="selectedJob && activeTab !== 'interview'" :key="selectedJob.id" :open="jobDetailsOpen"
        id="job-details" class="job-details" @toggle="jobDetailsOpen = ($event.currentTarget as HTMLDetailsElement).open">
        <summary><span>目标职位与招聘要求</span><span aria-hidden="true">⌄</span></summary>
        <div class="job-details-content">
          <div class="section-heading">
            <button id="edit-job" class="secondary small" type="button"
              @click="editJob(selectedCompany!, selectedJob)">修改职位</button>
          </div>
          <p id="job-requirements" class="requirements-text">{{ selectedJob.job_text || '' }}</p>

        </div>
      </details>
      <div class="resume-toolbar" role="group" aria-label="简历操作">
        <template v-if="!editing">
          <button v-if="!hasGenerated" id="create-version" type="button" :disabled="!selectedJob || !!busy" @click="createVersion">生成简历</button>
          <button v-if="currentVersion" id="edit-version" type="button" :disabled="!!busy"
            @click="draft = normalizeVersion(currentVersion); editing = true; appearanceOpen = false; saveFeedback = null">编辑简历</button>
          <button v-if="selectedJob?.resume_draft" id="open-resume-draft" class="secondary" type="button" :disabled="!!busy" @click="openDraft">继续草稿</button>
          <button v-if="currentVersion" id="open-appearance" class="secondary" type="button" :disabled="!!busy" @click="appearanceOpen = true">排版设置</button>
        </template>
        <template v-else>
          <button id="save-current-version" type="button" :disabled="savingVersion" @click="saveVersion(false)">保存修改</button>
          <button id="save-version" class="secondary" type="button" :disabled="savingVersion" @click="saveVersion(true)">另存为新版本</button>
          <button id="open-appearance" class="secondary" type="button" :disabled="savingVersion" @click="appearanceOpen = true">排版设置</button>
          <button id="cancel-version" class="button-text" type="button" :disabled="savingVersion" @click="cancelVersion">取消</button>
        </template>
      </div>

      <section v-if="activeTab === 'versions'" id="versions-panel" role="tabpanel">
        <div v-if="currentVersion" class="notice resume-export-notice">
          <span>AI 生成内容未经事实核验。请核对简历内容后再导出。</span>
          <RecordActions class="export-menu" label="导出简历" text="导出" :disabled="!!busy">
            <button id="export-pdf" type="button" :disabled="!!busy" @click="exportResume('pdf')">导出 PDF</button>
            <button id="export" type="button" :disabled="!!busy" @click="exportResume('docx')">导出 Word</button>
          </RecordActions>
        </div>
        <div v-if="busy === 'generate' || busy === 'export'" id="generation-progress" class="progress-status" role="status" aria-live="polite">
          <span>{{ busy === 'generate' ? '正在根据基础简历和岗位要求生成简历模块…' : '正在导出文件…' }}</span>
          <progress aria-label="正在处理岗位简历" />
        </div>
        <ResumePreview v-if="currentVersion" :job="selectedJob" :version="currentVersion" :editing="editing" :visual="visual" :inert="savingVersion || undefined"
          :on-field="updateField" :on-move="moveModule" />
        <div v-else class="workspace-empty version-empty">
          <h3>{{ hasGenerated ? '选择一个简历版本' : '招聘要求已保存' }}</h3>
          <p>{{ hasGenerated ? '从左侧版本列表选择简历。' : '点击上方“确认生成简历”，创建此职位的第一份简历。' }}</p>
        </div>
        <details v-if="currentVersion" :key="currentVersion.id" id="version-requirements" class="job-details">
          <summary><span>V{{ currentVersion.number }} 使用的招聘要求</span><span aria-hidden="true">⌄</span></summary>
          <div class="job-details-content">
            <p class="requirements-text">{{ currentVersion.job_text || '此版本没有保存招聘要求。' }}</p>
          </div>
        </details>
      </section>

      </template>
    </section>

    <aside v-if="showAppearance" class="card appearance appearance-panel"
      aria-labelledby="appearance-heading" @keydown.esc.stop="closeAppearance">
      <div class="appearance-title section-heading">
        <h2 id="appearance-heading">排版设置</h2>
        <button class="secondary small appearance-collapse" type="button" aria-label="关闭排版设置"
          title="关闭排版设置" @click="closeAppearance">
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><path d="M5 5l8 8M13 5l-8 8" /></svg>
        </button>
      </div>
      <section class="appearance-section"><h3>简历模板</h3><div id="template-cards" class="template-cards" role="group" aria-label="简历模板">
        <button v-for="item in templates" :key="item.id" class="template-card" :class="{ selected: visual.template_id === item.id }"
          type="button" :aria-pressed="visual.template_id === item.id" :disabled="!currentVersion || savingVersion" @click="updateVisual('template_id', item.id)">
          <span class="template-miniature" :class="item.id" aria-hidden="true"><i></i><i></i><i></i></span>
          <span>{{ item.name }}</span>
        </button>
      </div></section>
      <section class="appearance-section"><h3>主题配色</h3><div id="color-swatches" class="color-swatches" role="group" aria-label="主题颜色">
        <button v-for="(item, index) in colors" :key="item.value" type="button" class="color-swatch"
          :class="{ selected: visual.color?.toLowerCase() === item.value.toLowerCase() }"
          :style="{ '--swatch-position': `${index * 20}%` }" :aria-label="item.name" :aria-pressed="visual.color?.toLowerCase() === item.value.toLowerCase()"
          :title="item.name" :disabled="!currentVersion || savingVersion || visual.template_id === 'template-04'" @click="updateVisual('color', item.value)"><span class="color-swatch-dot" aria-hidden="true" /><span class="color-swatch-name">{{ item.name }}</span></button>
      </div></section>
      <section class="appearance-section"><h3>排版细节</h3><div id="width-options" class="width-options" role="group" aria-label="页面宽度">
        <button v-for="item in widths" :key="item.value" type="button" :class="{ selected: visual.page_width === item.value }"
          :aria-pressed="visual.page_width === item.value" :title="item.width" :aria-label="`${item.name}（${item.width}）`" :disabled="!currentVersion || savingVersion" @click="updateVisual('page_width', item.value)">{{ item.name }}</button>
      </div></section>
      <footer class="appearance-save-actions">
        <p v-if="saveFeedback" class="hint" :class="{ error: saveFeedback.error }" role="status">{{ saveFeedback.text }}</p>
        <p v-else class="hint">{{ dirty ? '排版修改尚未保存。' : `当前版本 V${currentVersion?.number}` }}</p>
        <button type="button" :disabled="savingVersion || !dirty || !storedVersion" @click="saveVersion(false)">
          {{ savingVersion ? '正在保存…' : '保存修改' }}
        </button>
        <button class="secondary" type="button" :disabled="savingVersion || !currentVersion" @click="saveVersion(true)">另存为新版本</button>
      </footer>
    </aside>
  </div>
  <InterviewWorkspace v-show="interviewPage" :active="interviewPage" :company="selectedCompany" :job="selectedJob"
    :version="interviewStartVersion || null" :session="currentInterview" :generating="busy === 'interview'"
    :can-start="!!interviewStartVersion && !editing && !busy" :api="api" :cloud="cloud" :wait-task="waitTask"
    :notify="notify" :on-refresh="refreshInterviewView" :on-start="restartInterview" @back="leaveInterview" />
  <dialog v-if="companyFormOpen" ref="companyDialog" class="company-dialog" aria-labelledby="company-dialog-title"
    @cancel.prevent="closeCompanyForm" @close="companyFormOpen = false">
      <form v-if="companyFormOpen" id="company-form" class="compact-form company-details-form" @submit.prevent="saveCompany">
        <h2 id="company-dialog-title">{{ companyEditId ? '公司资料' : '添加公司' }}</h2>
        <label>公司名称<input id="company-name" v-model.trim="companyForm.name" required maxlength="255" /></label>
        <label>官网<input v-model.trim="companyForm.website" type="url" placeholder="https://example.com" maxlength="2048" /></label>
        <label>公司简介<textarea v-model.trim="companyForm.description" rows="3" maxlength="5000" /></label>
        <label>备注<textarea v-model.trim="companyForm.notes" rows="3" maxlength="5000" /></label>
        <div class="row tight">
          <button type="submit" :disabled="savingCompany">保存公司</button>
          <button class="button-text" type="button" :disabled="savingCompany" @click="closeCompanyForm">取消</button>
        </div>
      </form>
  </dialog>
  <div id="status" role="status" :class="{ show: !!notice, error: notice?.error }">{{ notice?.text || '' }}</div>
</template>
