<script setup lang="ts">
import {computed,ref,onMounted,onUnmounted} from 'vue';
import type {Job,Version,VisualSettings} from '../types';
import ResumeDocument from './ResumeDocument.vue';
const props=defineProps<{job:Job|null;version:Version|null;editing:boolean;visual:VisualSettings;onField:(path:string,value:string)=>void;onMove:(key:string,direction:-1|1)=>void;disabled?:boolean;onSelect?:(key:string)=>void;onAdd?:(key:string,kind:'entry'|'bullet',index?:number)=>void;onRemove?:(key:string,index:number,bullet?:number)=>void;selected?:string;onDrop?:(key:string,column:'left'|'right',target:string|null,after:boolean)=>void}>();
const wrapper=ref<HTMLElement>(),scale=ref(1);let observer:ResizeObserver|undefined;
onMounted(()=>{observer=new ResizeObserver(()=>scale.value=Math.min(1,(wrapper.value?.clientWidth||794)/794));if(wrapper.value)observer.observe(wrapper.value);});onUnmounted(()=>observer?.disconnect());
const snapshot=computed(()=>({resume_content:props.version?.resume_content||{},module_order:props.version?.module_order||[],visual_settings:props.visual}));
const emptyMessage=computed(()=>!props.job?'选择岗位版本后，这里会显示简历。':props.job.has_generated&&!props.job.versions?.length?'该岗位的版本已全部删除。请新建岗位以重新生成 V1。':props.job.versions?.length?'从左侧投递图谱选择一个简历版本。':'该岗位还没有简历版本。点击“确认生成简历”创建 V1。');
</script>
<template><div ref="wrapper" class="resume-preview-shell" id="resume-document"><p v-if="!version" class="resume-empty">{{emptyMessage}}</p><div v-else class="resume-preview-zoom" :style="{zoom:scale}"><ResumeDocument :snapshot="snapshot" :on-select="disabled ? undefined : onSelect" :editing="editing" :on-field="onSelect && !disabled ? onField : undefined" :on-add="onSelect && !disabled ? onAdd : undefined" :on-remove="onSelect && !disabled ? onRemove : undefined" :selected="selected" :on-drop="disabled ? undefined : onDrop" :on-move="onMove" /></div></div></template>
