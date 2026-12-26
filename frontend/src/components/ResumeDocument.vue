<script setup lang="ts">
import { ref, shallowRef, watch, nextTick, onMounted, onUnmounted } from 'vue';
import { renderPages, type RenderSnapshot } from '../pagination';
import { normalizeLayout, type ModuleKey } from '../layout';
import { sections } from '../types';

const props = defineProps<{
  snapshot: RenderSnapshot;
  editing?: boolean;
  onField?: (path: string, value: string) => void;
  onAdd?: (key: string, kind: 'entry' | 'bullet', index?: number) => void;
  onRemove?: (key: string, index: number, bullet?: number) => void;
  selected?: string;
  onSelect?: (key: string) => void;
  onMove?: (key: string, direction: -1 | 1) => void;
  onDrop?: (key: string, column: 'left' | 'right', target: string | null, after: boolean) => void;
}>();
const emit = defineEmits<{ ready: []; error: [message: string] }>();
const host = ref<HTMLElement>();
const error = ref('');
let epoch = 0;
let dragging = '';
const editor=shallowRef<{path:string;original:string;element:HTMLElement;style:Record<string,string>}|null>(null);
const editorValue=ref(''),editorInput=ref<HTMLTextAreaElement>();let composing=false,renderPending=false;
const interactive=()=>!!props.onSelect&&!!props.onField;
function valueAt(path:string):string{let value:unknown=props.snapshot.resume_content;for(const part of path.split('.')){if(value===null||typeof value!=='object')return '';value=(value as Record<string,unknown>)[part];}return typeof value==='string'?value:'';}
function positionEditor() {
  const current=editor.value;
  if(!current)return;
  const box=current.element.getBoundingClientRect(),computed=getComputedStyle(current.element);
  const ratio=current.element.offsetWidth ? box.width/current.element.offsetWidth : 1;
  const size=parseFloat(computed.fontSize)*Math.max(0.1,ratio);
  const lineHeight=computed.lineHeight==='normal'?size*1.4:parseFloat(computed.lineHeight)*ratio;
  const width=Math.min(Math.max(box.width+12,120),Math.max(40,window.innerWidth-16));
  const left=Math.max(8,Math.min(box.left-3,window.innerWidth-width-8));
  const top=Math.max(8,Math.min(box.top-3,window.innerHeight-80));
  editor.value={...current,style:{position:'fixed',top:`${top}px`,left:`${left}px`,width:`${width}px`,minHeight:`${lineHeight+10}px`,height:`${Math.max(box.height,lineHeight)+10}px`,fontFamily:computed.fontFamily,fontSize:`${size}px`,fontWeight:computed.fontWeight,lineHeight:`${lineHeight}px`,color:computed.color}};
  void nextTick(sizeEditor);
}
function sizeEditor() {
  const input=editorInput.value;
  if(!editor.value || !input)return;
  input.style.height='0px';
  const style=getComputedStyle(input);
  const border=parseFloat(style.borderTopWidth)+parseFloat(style.borderBottomWidth);
  const limit=window.innerHeight*0.65;
  const height=input.scrollHeight+border;
  input.style.height=`${Math.min(height,limit)}px`;
  input.style.overflowY=height>limit?'auto':'hidden';
}
function syncField(event?:Event){if(event?.target instanceof HTMLTextAreaElement)editorValue.value=event.target.value;if(editor.value)props.onField?.(editor.value.path,editorValue.value);sizeEditor();}
function closeEditor(commit=true){const current=editor.value;if(!current)return;composing=false;if(commit)props.onField?.(current.path,editorValue.value);editor.value=null;window.removeEventListener('scroll',positionEditor,true);window.removeEventListener('resize',positionEditor);if(renderPending){renderPending=false;void render();}}
async function editField(node:HTMLElement){if(!interactive()||!node.dataset.editPath)return;closeEditor();const path=node.dataset.editPath;editor.value={path,original:valueAt(path),element:node,style:{}};editorValue.value=editor.value.original;positionEditor();window.addEventListener('scroll',positionEditor,true);window.addEventListener('resize',positionEditor);await nextTick();editorInput.value?.focus();}
function editorKey(event:KeyboardEvent){if(event.key==='Escape'&&!composing){event.preventDefault();const current=editor.value;if(current)props.onField?.(current.path,current.original);closeEditor(false);}event.stopPropagation();}
function canvasPointer(event:MouseEvent){if((event.target as Element).closest('[data-edit-path],[data-canvas-action]'))event.preventDefault();}
function actionButton(label:string,action:string,key:string,index?:string,bullet?:string){const button=document.createElement('button');button.type='button';button.className='canvas-content-action';if(action==='remove-bullet')button.classList.add('canvas-remove-bullet');button.textContent=label;button.dataset.canvasAction=action;button.dataset.key=key;if(index!==undefined)button.dataset.index=index;if(bullet!==undefined)button.dataset.bullet=bullet;return button;}


function clearMarker() {
  host.value?.querySelectorAll('.canvas-drop-before,.canvas-drop-after,.canvas-drop-empty').forEach(node => {
    node.classList.remove('canvas-drop-before', 'canvas-drop-after', 'canvas-drop-empty');
  });
}
function endDrag() {
  dragging = '';
  clearMarker();
  host.value?.classList.remove('canvas-dragging');
}
function decorate() {
  if (!host.value || !props.onSelect) return;
  if(interactive())host.value.querySelectorAll<HTMLElement>('[data-edit-path]').forEach(field=>{field.classList.add('canvas-edit-field');field.tabIndex=0;});
  host.value.querySelectorAll<HTMLElement>('[data-module],.pdf-personal').forEach(block => {
    const key = block.dataset.module || 'personal';
    block.dataset.selectKey = key;
    block.classList.add('canvas-block');
    block.classList.toggle('canvas-selected', props.selected === key);
    block.tabIndex = 0;
    block.setAttribute('aria-label', key === 'personal' ? '个人信息，点击编辑' : `${sections.find(([id]) => id === key)?.[1] || key}，点击编辑`);
    if(interactive()&&key!=='personal'&&!block.querySelector('.canvas-content-actions')){
      const actions=document.createElement('div');actions.className='canvas-content-actions';actions.append(actionButton('＋条目','add-entry',key));
      const entries=new Set<string>();
      block.querySelectorAll<HTMLElement>('[data-entry]').forEach(node=>{const index=node.dataset.entry!;if(entries.has(index))return;entries.add(index);const row=document.createElement('span');row.className='canvas-entry-actions';row.append(document.createTextNode(`第${Number(index)+1}条 `));if(key!=='summary')row.append(actionButton('＋要点','add-bullet',key,index));row.append(actionButton('删除条目','remove-entry',key,index));actions.append(row);});
      block.querySelectorAll<HTMLElement>('[data-bullet]').forEach(node=>{if(node.dataset.entry!==undefined)node.append(actionButton('删除要点','remove-bullet',key,node.dataset.entry,node.dataset.bullet));});block.append(actions);
    }
    if (key === 'personal' || !props.onDrop || block.querySelector('.canvas-drag-handle')) return;
    const handle = document.createElement('button');
    handle.type = 'button';
    handle.className = 'canvas-drag-handle';
    handle.draggable = true;
    handle.dataset.dragKey = key;
    handle.textContent = '⠿';
    handle.title = '拖动整个区块排序或移入另一栏';
    handle.setAttribute('aria-label', `拖动${sections.find(([id]) => id === key)?.[1] || key}；也可选中后在右侧移动`);
    block.append(handle);
  });
}
async function render() {
  if(editor.value){renderPending=true;return;}
  const request = ++epoch;
  endDrag();
  await nextTick();
  if (!host.value) return;
  const staging = document.createElement('div');
  staging.className = 'pdf-pages';
  staging.style.cssText = 'position:fixed;left:-20000px;top:0;visibility:hidden;width:210mm';
  document.body.append(staging);
  try {
    await renderPages(staging, props.snapshot, {editing:interactive() && !!props.editing});
    if (request !== epoch || !host.value) return;
    if(editor.value){renderPending=true;return;}
    host.value.replaceChildren(...staging.childNodes);
    decorate();
    error.value = '';
    emit('ready');
  } catch (cause) {
    if (request === epoch) {
      host.value?.replaceChildren();
      error.value = cause instanceof Error ? cause.message : '排版失败，请调整内容。';
      emit('error', error.value);
    }
  } finally { staging.remove(); }
}
watch(() => props.snapshot, render, { deep: true });
watch(() => props.editing, render);
watch(() => [props.selected, props.onDrop], decorate);
watch(() => [props.onSelect,props.onField],()=>{if(!interactive())closeEditor();void render();});
onMounted(render);
onUnmounted(() => { epoch++; renderPending=false;closeEditor(false);endDrag(); });

function select(event: MouseEvent) {
  const action=(event.target as Element).closest<HTMLElement>('[data-canvas-action]');
  if(action&&interactive()){event.stopPropagation();closeEditor();const key=action.dataset.key!,index=Number(action.dataset.index);if(action.dataset.canvasAction==='add-entry')props.onAdd?.(key,'entry');else if(action.dataset.canvasAction==='add-bullet')props.onAdd?.(key,'bullet',index);else props.onRemove?.(key,index,action.dataset.canvasAction==='remove-bullet'?Number(action.dataset.bullet):undefined);return;}
  const field=(event.target as Element).closest<HTMLElement>('[data-edit-path]');
  if(field&&interactive())void editField(field);
  const key = (event.target as Element).closest<HTMLElement>('[data-select-key]')?.dataset.selectKey;
  if (key) props.onSelect?.(key);
}
function keyboard(event: KeyboardEvent) {
  if((event.target as Element).closest('input,textarea,button,[contenteditable]'))return;
  const field=(event.target as Element).closest<HTMLElement>('[data-edit-path]');if(field&&interactive()&&(event.key==='Enter'||event.key===' ')){event.preventDefault();void editField(field);return;}
  const key = (event.target as Element).closest<HTMLElement>('[data-select-key]')?.dataset.selectKey;
  if (!key) return;
  if (event.altKey && key !== 'personal' && ['ArrowUp', 'ArrowDown'].includes(event.key)) {
    event.preventDefault();
    props.onMove?.(key, event.key === 'ArrowUp' ? -1 : 1);
  } else if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    props.onSelect?.(key);
  }
}
function startDrag(event: DragEvent) {
  const key = (event.target as Element).closest<HTMLElement>('[data-drag-key]')?.dataset.dragKey;
  if (!props.onDrop || !key || !sections.some(([id]) => id === key)) { event.preventDefault(); return; }
  dragging = key;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('application/x-cv-block', key);
    event.dataTransfer.setData('text/plain', key);
  }
  host.value?.classList.add('canvas-dragging');
}
function location(event: DragEvent) {
  if (!dragging || !props.onDrop || !(event.target instanceof Element)) return null;
  const column = event.target.closest<HTMLElement>('.pdf-column');
  if (!column || !host.value?.contains(column)) return null;
  const settings = normalizeLayout(props.snapshot.visual_settings);
  const side = column.dataset.column === 'left' ? 'left' : column.dataset.column === 'right' ? 'right' : settings.blocks[dragging as ModuleKey].column;
  let target = event.target.closest<HTMLElement>('[data-module]');
  if (!target) {
    const blocks = [...column.querySelectorAll<HTMLElement>('[data-module]')].filter(block => block.dataset.module !== dragging);
    target = blocks.find(block => event.clientY < block.getBoundingClientRect().bottom) || blocks.at(-1) || null;
  }
  if (target?.dataset.module === dragging) return null;
  const box = target?.getBoundingClientRect();
  return { column, side, target, key: target?.dataset.module || null, after: box ? event.clientY >= box.top + box.height / 2 : true };
}
function dragOver(event: DragEvent) {
  const spot = location(event);
  clearMarker();
  if (!spot) return;
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  if (spot.target) spot.target.classList.add(spot.after ? 'canvas-drop-after' : 'canvas-drop-before');
  else spot.column.classList.add('canvas-drop-empty');
}
function drop(event: DragEvent) {
  const spot = location(event);
  const key = dragging;
  endDrag();
  if (!spot || !key) return;
  event.preventDefault();
  props.onDrop?.(key, spot.side, spot.key, spot.after);
}
function leave(event: DragEvent) {
  if (!(event.relatedTarget instanceof Node) || !host.value?.contains(event.relatedTarget)) clearMarker();
}
</script>

<template>
  <div v-if="onSelect && onField && onAdd" class="canvas-add-content"><span>添加内容</span><button v-for="[key,label] in sections" :key="key" type="button" @click="closeEditor(); onAdd(key,'entry')">＋{{label}}</button></div>
  <Teleport to="body"><textarea v-if="editor" ref="editorInput" v-model="editorValue" class="canvas-inline-editor" :style="editor.style" :aria-label="`编辑${editor.path}`" rows="1" @input="syncField" @compositionstart="composing=true" @compositionend="composing=false;syncField($event)" @blur="closeEditor()" @keydown="editorKey" /></Teleport>
  <p v-if="error" class="render-error" role="alert">{{ error }}</p>
  <div ref="host" class="pdf-pages" :class="{ 'canvas-interactive': !!onSelect }"
    @mousedown="canvasPointer" @click="select" @keydown="keyboard" @dragstart="startDrag" @dragover="dragOver"
    @drop="drop" @dragend="endDrag" @dragleave="leave" />
</template>
