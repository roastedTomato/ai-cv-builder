import {createApp} from 'vue';
import App from './App.vue';
import PrintApp from './PrintApp.vue';
import './resume-print.css';
const root=document.getElementById('root');if(!root)throw Error('工作台挂载节点缺失。');
createApp(window.location.pathname==='/print'?PrintApp:App).mount(root);
