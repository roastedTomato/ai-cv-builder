import {defaultBlockStyle,normalizeLayout,readingOrder,type ModuleKey,type LayoutSettings} from './layout';
import type {ResumeContent} from './types';
export interface RenderSnapshot {resume_content:ResumeContent;module_order:string[];visual_settings:unknown}
const MM=96/25.4;
const labels:Record<ModuleKey,string>={summary:'个人简介',education:'教育经历',work:'工作经历',projects:'项目经历',skills:'技能',certificates:'证书'};
const text=(v:unknown)=>typeof v==='string'?v:'';
function el(tag:string,value='',className=''):HTMLElement{const n=document.createElement(tag);n.textContent=value;n.className=className;return n;}
const font=(v:string)=>v==='serif'?'ResumeSerif':'ResumeSans';
function section(key:ModuleKey,s:LayoutSettings){const b={...defaultBlockStyle,...s.blocks[key].style};const n=el('section','','pdf-block');n.dataset.module=key;Object.assign(n.style,{background:b.background||'transparent',padding:`${b.padding}mm`,marginBottom:`${b.spacing}mm`,fontFamily:font(b.font||s.global_style.font),fontSize:`${b.font_size||s.global_style.font_size}pt`,lineHeight:String(s.global_style.line_height),color:b.text_color||s.global_style.text_color});return n;}
function field(value: unknown,path: string,placeholder: string,editing: boolean): HTMLElement {
 const node=el('span',text(value));node.dataset.editPath=path;if(editing){node.classList.add('canvas-edit-field');node.dataset.placeholder=placeholder;node.tabIndex=0;}return node;
}
function units(key:ModuleKey,value:unknown,s:LayoutSettings,number:number,editing=false){
 const b={...defaultBlockStyle,...s.blocks[key].style};const values=Array.isArray(value)?value:typeof value==='string'&&value.trim()?[value]:[];const result:HTMLElement[]=[];
 const source=(raw:unknown)=>typeof raw==='string'?{text:raw}:raw&&typeof raw==='object'?raw as Record<string,unknown>:{};
 if(key==='skills'){
  const seen=new Set<string>();const norm=(v:string)=>v.replace(/\s+/g,'').replace(/（/g,'(').replace(/）/g,')').toLowerCase();
  values.forEach((raw,index)=>{const item=source(raw),title=(text(item.title)||text(item.text)).trim(),level=text(item.organization).trim();const heading=title&&level&&norm(title)!==norm(level)?`${title}（${level}）`:title||level;const used=new Set([title,level,heading].map(norm));const parts=heading?[heading]:[];const paragraph=el('p','','pdf-prose');paragraph.dataset.entry=String(index);
   const path=typeof raw==='string'?`${key}.${index}`:`${key}.${index}.${text(item.title)?'title':'text'in item?'text':'title'}`;
   if(title||editing)paragraph.append(field(title,path,'技能名称',editing));
   if(level&&(editing||norm(title)!==norm(level))){if(title)paragraph.append('（');paragraph.append(field(level,`${key}.${index}.organization`,'熟练程度',editing));if(title)paragraph.append('）');}
   else if(editing&&!level)paragraph.append(' ',field('',`${key}.${index}.organization`,'熟练程度',editing));
   for(const [i,bullet]of (Array.isArray(item.bullets)?item.bullets:[]).entries()){const v=(typeof bullet==='string'?bullet:text(bullet?.text)).trim();if((norm(v)&&!used.has(norm(v)))||(editing&&!norm(v))){used.add(norm(v));if(v)parts.push(v);if(paragraph.textContent)paragraph.append('；');const description=field(v,typeof bullet==='string'?`${key}.${index}.bullets.${i}`:`${key}.${index}.bullets.${i}.text`,'技能描述',editing);description.dataset.entry=String(index);description.dataset.bullet=String(i);paragraph.append(description);}}
   const line=parts.join('；');if((norm(line)&&!seen.has(norm(line)))||(editing&&!norm(line))){seen.add(norm(line));result.push(paragraph);}
  });
 }else values.forEach((raw,index)=>{
  const item=source(raw),start=result.length,prefix=Array.isArray(value)?`${key}.${index}`:key;
  if(text(item.text)||(editing&&key==='summary')){const paragraph=el('p','','pdf-prose');paragraph.append(field(item.text,typeof raw==='string'?prefix:`${prefix}.text`,'填写内容',editing));result.push(paragraph);}
  if(key!=='summary'){
   if(text(item.title)||text(item.organization)||editing){const title=el('p','','pdf-entry-title');title.append(field(item.title,`${prefix}.title`,'名称／职位',editing));if(editing||(text(item.title)&&text(item.organization)))title.append('  ');title.append(field(item.organization,`${prefix}.organization`,'公司／机构',editing));result.push(title);}
   if(text(item.start_date)||text(item.end_date)||editing){const dates=el('p','','pdf-dates');dates.append(field(item.start_date,`${prefix}.start_date`,'开始时间',editing));if(editing||(text(item.start_date)&&text(item.end_date)))dates.append(' — ');dates.append(field(item.end_date,`${prefix}.end_date`,'结束时间',editing));result.push(dates);}
  }
  if(Array.isArray(item.bullets))item.bullets.forEach((rawBullet,i)=>{const v=typeof rawBullet==='string'?rawBullet:rawBullet&&typeof rawBullet==='object'?text(rawBullet.text):'';if(!v&&!editing)return;const paragraph=el('p','','pdf-bullet'),body=field(v,typeof rawBullet==='string'?`${prefix}.bullets.${i}`:`${prefix}.bullets.${i}.text`,'填写成果要点',editing);body.classList.add('pdf-bullet-text');paragraph.dataset.bullet=String(i);paragraph.append(el('span',b.bullet==='decimal'?`${i+1}.`:b.bullet==='disc'?'•':'','pdf-marker'),body);result.push(paragraph);});
  result.slice(start).forEach(node=>{node.dataset.group=`${key}-${index}`;node.dataset.entry=String(index);});if(result.length>start)result[result.length-1]!.classList.add('pdf-entry-end');
 });
 if(!result.length)return [];const prefix=b.title_numbering==='decimal'?`${number}. `:b.title_numbering==='chinese'?`${['一','二','三','四','五','六'][number-1]||number}、`:'';const h=el('h2',prefix+labels[key],'pdf-heading');Object.assign(h.style,{fontSize:`${b.title_size}pt`,fontWeight:b.title_bold?'700':'400',color:b.title_color||s.global_style.accent_color,borderBottom:b.line==='none'?'none':`${b.line_width}pt ${b.line} ${b.line_color}`});return [h,...result];
}
// Slice only text nodes: field spans and their source paths survive pagination.
function sliceText(source:HTMLElement,start:number,end:number):HTMLElement{
 const clone=source.cloneNode(true) as HTMLElement,walker=document.createTreeWalker(clone,NodeFilter.SHOW_TEXT);let offset=0,node:Node|null;
 while((node=walker.nextNode())){const content=node.textContent||'',length=content.length;node.textContent=content.slice(Math.max(0,start-offset),Math.max(0,Math.min(length,end-offset)));offset+=length;}clone.querySelectorAll<HTMLElement>('[data-edit-path]').forEach(node=>{if(!node.textContent)node.dataset.fragmentEmpty='true';});return clone;
}
export async function renderPages(host:HTMLElement,snapshot:RenderSnapshot,options:{editing?:boolean}={}):Promise<void>{
 const s=normalizeLayout(snapshot.visual_settings),g=s.global_style;await Promise.all([document.fonts.load('11pt ResumeSans'),document.fonts.load('11pt ResumeSerif')]);if(!document.fonts.check('11pt ResumeSans')||!document.fonts.check('11pt ResumeSerif'))throw Error('简历字体未加载，请检查字体资源。');host.replaceChildren();const pages:HTMLElement[]=[],columns:HTMLElement[][]=[];const personal=snapshot.resume_content.personal||{};
 function pageAt(index:number):HTMLElement[]{if(index>=30)throw Error('简历超过30页，请精简后导出。');if(columns[index])return columns[index]!;const page=el('div','','pdf-page resume-page');Object.assign(page.style,{width:'210mm',height:'297mm',padding:`${g.margin}mm`,background:g.background,fontFamily:font(g.font),fontSize:`${g.font_size}pt`,lineHeight:String(g.line_height),color:g.text_color});
  if(index===0){const header=el('header','','pdf-personal'),name=el('h1'),contact=el('p');name.append(field(personal.name,'personal.name','姓名',!!options.editing));for(const key of ['email','phone','location']as const){if(personal[key]||options.editing){if(contact.childNodes.length)contact.append(' · ');contact.append(field(personal[key],`personal.${key}`,{email:'邮箱',phone:'电话',location:'城市'}[key],!!options.editing));}}header.append(name,contact);page.append(header);}
  const row=el('div','','pdf-columns');row.style.gap=`${s.columns.gap}mm`;const count=s.layout==='double'?2:1;const cols:HTMLElement[]=[];
  for(let i=0;i<count;i++){const col=el('div','','pdf-column');col.dataset.column=count===1?'single':i===0?'left':'right';col.style.width=count===1?'100%':`calc((100% - ${s.columns.gap}mm) * ${i===0?s.columns.ratio/100:1-s.columns.ratio/100})`;col.style.background=count===1?'transparent':i===0?s.columns.left_background:s.columns.right_background;row.append(col);cols.push(col);}page.append(row);host.append(page);
  const available=(297-g.margin*2)*MM-(index===0?page.querySelector('header')!.getBoundingClientRect().height:0);if(available<35*MM)throw Error('个人信息过长，页面无法留出正文空间，请缩短姓名或联系方式。');row.style.height=`${available}px`;pages.push(page);columns.push(cols);return cols;
 }
 pageAt(0);const order=readingOrder(snapshot.module_order,s).filter(k=>k in labels&&s.blocks[k as ModuleKey].visible);const streams=s.layout==='single'?[order]:[order.filter(k=>s.blocks[k as ModuleKey].column==='left'),order.filter(k=>s.blocks[k as ModuleKey].column==='right')];let number=0;
 streams.forEach((keys,columnIndex)=>{let pageIndex=0;for(const rawKey of keys){const key=rawKey as ModuleKey,pieces=units(key,snapshot.resume_content[key],s,number+1,options.editing);if(!pieces.length)continue;number++;let block=section(key,s),col=pageAt(pageIndex)[columnIndex]!;col.append(block);const fits=()=>col.scrollHeight<=col.clientHeight+0.5;
  const nextPage=(carryTitles=true)=>{const carry:Element[]=[];while(carryTitles&&block.lastElementChild&&(block.lastElementChild.tagName==='H2'||block.lastElementChild.classList.contains('pdf-dates')||block.lastElementChild.classList.contains('pdf-entry-title'))){const last=block.lastElementChild;carry.unshift(last);last.remove();}if(!block.childNodes.length)block.remove();pageIndex++;col=pageAt(pageIndex)[columnIndex]!;block=section(key,s);col.append(block);carry.forEach(p=>block.append(p));};
  const measure=(nodes:HTMLElement[])=>{const probe=section(key,s);Object.assign(probe.style,{position:'absolute',visibility:'hidden',width:`${col.clientWidth}px`});nodes.forEach(p=>probe.append(p.cloneNode(true)));host.append(probe);const height=probe.getBoundingClientRect().height;probe.remove();return height;};
  for(let i=0;i<pieces.length;i++){const piece=pieces[i]!;
   if(piece.tagName==='H2'||piece.classList.contains('pdf-entry-title')){const group=[piece];let j=i+1;if(piece.tagName==='H2'){if(pieces[j])group.push(pieces[j]!);if(pieces[j]?.classList.contains('pdf-entry-title')&&pieces[j+1])group.push(pieces[j+1]!);}else while(j<pieces.length&&pieces[j]!.dataset.group===piece.dataset.group)group.push(pieces[j++]!);group.forEach(p=>block.append(p.cloneNode(true)));const failed=!fits();group.forEach(()=>block.lastChild?.remove());if(failed&&(col.children.length>1||block.childNodes.length)&&measure(group)<=(297-g.margin*2)*MM/3)nextPage();}
   block.append(piece);if(fits())continue;piece.remove();if(block.lastElementChild?.tagName==='H2'){const heading=block.lastElementChild;heading.remove();nextPage();block.append(heading);}block.append(piece);if(fits())continue;piece.remove();if(measure([piece])<=col.clientHeight/4&&(block.childNodes.length||col.children.length>1))nextPage();block.append(piece);if(fits())continue;piece.remove();const source=piece.querySelector<HTMLElement>('.pdf-bullet-text')||piece,total=source.textContent?.length||0;let offset=0;
   while(offset<total){const fragment=piece.cloneNode(true) as HTMLElement,target=fragment.querySelector<HTMLElement>('.pdf-bullet-text')||fragment;
    if(offset)fragment.querySelector('.pdf-marker')?.replaceChildren();block.append(fragment);let low=0,high=total-offset;
    const setText=(length:number)=>{const sliced=sliceText(source,offset,offset+length);target.replaceChildren(...sliced.childNodes);};
    while(low<high){const mid=Math.ceil((low+high)/2);setText(mid);if(fits())low=mid;else high=mid-1;}
    if(!low){fragment.remove();if(!block.childNodes.length&&col.children.length===1)throw Error('当前字号或间距无法在页面内排版。');nextPage();continue;}
    const content=source.textContent||'';if(offset+low<total&&/[\uD800-\uDBFF]/.test(content[offset+low-1]!))low--;if(!low)throw Error('内容无法分页，请调整样式。');
    setText(low);offset+=low;if(offset<total)nextPage(false);
   }
  }
 }});pages.forEach((p,i)=>p.dataset.page=String(i+1));
}
