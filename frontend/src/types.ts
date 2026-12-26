import { normalizeLayout, moduleKeys } from './layout';
import type { LayoutSettings } from './layout';
export type VisualSettings=Partial<LayoutSettings>&{template_id?:string;color?:string;page_width?:string};

export interface ResumeContent {
  personal?: { name?: string; email?: string; phone?: string; location?: string };
  [section: string]: unknown;
}

export interface Version {
  id: string;
  number: number;
  created_at?: string;
  saved_at?: string;
  source_version_id?: string;
  source_version_number?: number;
  job_text?: string;
  resume_content: ResumeContent;
  module_order: string[];
  visual_settings: VisualSettings;
}

export interface Job {
  id: string;
  title: string;
  job_text: string;
  revision?: number;
  has_generated?: boolean;
  versions: Version[];
  resume_draft?: Version;
}

export interface Company {
  id: string;
  name: string;
  jobs: Job[];
  website?: string | null;
  description?: string | null;
  notes?: string | null;
}
export interface Template { id: string; name: string }

export interface BaseItem { id?: string; [field: string]: string | string[] | undefined }
export interface BaseResumeData {
  resume_id: string;
  version: string;
  personal: Record<string, string>;
  education: BaseItem[];
  work: BaseItem[];
  projects: BaseItem[];
  skills: BaseItem[];
  certificates: BaseItem[];
  fixture_note?: string;
  [field: string]: unknown;
}

export interface InterviewFeedback {
  evaluation?: string;
  suggestions?: string;
  answer_points?: string;
  reference_answer?: string;
  confirmed_facts?: string[];
  user_claims?: string[];
  unconfirmed_suggestions?: string[];
}
export interface InterviewTurn {
  id: string;
  category?: string;
  question?: string;
  reference_answer?: string;
  answer?: string | null;
  answered_at?: string | null;
  feedback?: InterviewFeedback | null;
  follow_up?: string;
}
export interface InterviewSession {
  id: string;
  company_name?: string;
  resume_content?: ResumeContent;
  job_title?: string;
  job_text?: string;
  version_id?: string;
  version_number?: number;
  version_deleted?: boolean;
  status: 'new' | 'question_pending' | 'reference_pending' | 'awaiting_answer' | 'feedback_pending' | 'feedback_ready' | 'failed' | 'ended';
  turns?: InterviewTurn[];
  error?: { message?: string } | null;
}

export const sidebarModules = ['skills', 'certificates'];

export const sections = [
  ['summary', '个人简介'], ['education', '教育经历'], ['work', '工作经历'],
  ['projects', '项目经历'], ['skills', '技能'], ['certificates', '证书'],
] as const;

export function versionDate(version: Version): string {
  const raw = version.saved_at || version.created_at;
  if (!raw) return '';
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? raw : new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  }).format(date);
}

export function normalizeVersion(version: Version): Version {
  // API versions are JSON data; this also unwraps Vue's reactive proxies.
  const value = JSON.parse(JSON.stringify(version)) as Version;
  value.module_order=[...new Set((value.module_order || []).filter(k=>moduleKeys.includes(k as typeof moduleKeys[number])))];
  moduleKeys.forEach(k=>{if(!value.module_order.includes(k))value.module_order.push(k);const items=value.resume_content?.[k];if(Array.isArray(items))value.resume_content[k]=items.map(x=>typeof x==='string'?{text:x}:x);});
  value.visual_settings=normalizeLayout(value.visual_settings);
  return value;
}
