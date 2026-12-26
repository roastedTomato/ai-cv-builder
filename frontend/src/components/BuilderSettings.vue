<script setup lang="ts">
import {computed} from 'vue';
import type {LayoutSettings,ModuleKey} from '../layout';
import {sections} from '../types';
import StyleFields from './StyleFields.vue';
const props=defineProps<{settings:LayoutSettings;selected:string}>();
const emit=defineEmits<{setting:[scope:'global'|'columns'|'block',key:string,value:unknown];layout:[value:'single'|'double'];reset:[scope:'global'|'block'];select:[key:string];visible:[key:string];move:[key:string,direction:-1|1];column:[key:string,column:'left'|'right']}>();
const hidden=computed(()=>sections.filter(([key])=>!props.settings.blocks[key].visible));
const title=computed(()=>sections.find(([k])=>k===props.selected)?.[1]||'个人信息');const block=computed(()=>props.settings.blocks[props.selected as ModuleKey]);
const input=(e:Event)=>(e.target as HTMLInputElement).value;
</script>
<template>
<section class="appearance-section"><h3>页面布局</h3><button type="button" :class="{secondary:settings.layout!=='single'}" :aria-pressed="settings.layout==='single'" @click="emit('layout','single')">单栏</button> <button type="button" :class="{secondary:settings.layout!=='double'}" :aria-pressed="settings.layout==='double'" @click="emit('layout','double')">双栏</button><p class="hint">固定 A4，切换保留内容和样式。</p></section>
<details class="appearance-section" open><summary class="global-style-heading"><span>全局样式</span><button class="secondary small global-style-reset" type="button" @click.stop.prevent="emit('reset','global')">恢复全局默认样式</button></summary><StyleFields scope="global" :value="{...settings.global_style}" @change="(k,v)=>emit('setting','global',k,v)"/></details>
<section class="appearance-section canvas-module-settings">
<label class="current-module-label"><span>当前编辑模块选择</span><select :value="selected" @change="emit('select',input($event))"><option value="personal">个人信息 · 顶部固定</option><option v-for="[key,label] in sections" :key="key" :value="key">{{ label }}{{ settings.blocks[key].visible?'':'（已隐藏）' }}</option></select></label>
<p class="hint">点击简历区块选择排版样式，拖动 ⠿ 调整顺序或移入另一栏。</p>
<div v-if="block" class="canvas-module-actions"><button class="secondary small" type="button" @click="emit('move',selected,-1)">上移</button><button class="secondary small" type="button" @click="emit('move',selected,1)">下移</button><template v-if="settings.layout==='double'"><button class="secondary small" type="button" :aria-pressed="block.column==='left'" @click="emit('column',selected,'left')">移至左栏</button><button class="secondary small" type="button" :aria-pressed="block.column==='right'" @click="emit('column',selected,'right')">移至右栏</button></template><button class="secondary small" type="button" @click="emit('visible',selected)">{{ block.visible?'隐藏此区块':'恢复此区块' }}</button></div>
<details v-if="hidden.length" class="canvas-hidden-blocks"><summary>恢复隐藏区块（{{ hidden.length }}）</summary><button v-for="[key,label] in hidden" :key="key" class="secondary small" type="button" @click="emit('visible',key);emit('select',key)">恢复{{ label }}</button></details>
</section>
<details v-if="settings.layout==='double'" class="appearance-section" open><summary>双栏设置</summary><StyleFields scope="columns" :value="{...settings.columns}" @change="(k,v)=>emit('setting','columns',k,v)"/></details>
<details v-if="block" class="appearance-section" open><summary>{{title}} · 区块样式</summary><StyleFields scope="block" :value="{...block.style}" inherit @change="(k,v)=>emit('setting','block',k,v)"/><button class="secondary small" type="button" @click="emit('reset','block')">恢复区块默认样式</button></details>
</template>

<style scoped>
.global-style-heading{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.global-style-heading>span{font-size:14px;font-weight:600}
.global-style-heading .global-style-reset{font-size:11px;font-weight:500;line-height:1.4;padding:4px 7px;min-height:26px;white-space:nowrap}
.current-module-label>span{display:block;margin-bottom:8px;font-size:14px;font-weight:600}
.current-module-label>select{font-size:13px;font-weight:400}
</style>
