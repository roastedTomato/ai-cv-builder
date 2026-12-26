<script setup lang="ts">
import {ref,nextTick} from 'vue';
import ResumeDocument from './components/ResumeDocument.vue';
import type {RenderSnapshot} from './pagination';
declare global{interface Window{__CV_RENDER__:(snapshot:RenderSnapshot)=>Promise<void>;__CV_READY__:boolean;__CV_ERROR__:string}}
const snapshot=ref<RenderSnapshot>();let resolveRender:(()=>void)|undefined,rejectRender:((error:Error)=>void)|undefined;
window.__CV_READY__=false;window.__CV_ERROR__='';window.__CV_RENDER__=async(value)=>{window.__CV_READY__=false;window.__CV_ERROR__='';const pending=new Promise<void>((resolve,reject)=>{resolveRender=resolve;rejectRender=reject;});snapshot.value=value;await nextTick();return pending;};
function ready(){window.__CV_READY__=true;resolveRender?.();}function failed(message:string){window.__CV_ERROR__=message;rejectRender?.(new Error(message));}
</script>
<template><ResumeDocument v-if="snapshot" :snapshot="snapshot" @ready="ready" @error="failed" /></template>
