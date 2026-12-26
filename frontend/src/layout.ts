import schema from '../../web/static/resume-layout.json';
export type ModuleKey='summary'|'education'|'work'|'projects'|'skills'|'certificates';
export type FontId='sans'|'serif';
export interface GlobalStyle {font:FontId;font_size:number;text_color:string;accent_color:string;background:string;line_height:number;margin:number}
export interface BlockStyle {font?:FontId;font_size?:number;text_color?:string;background?:string;padding?:number;spacing?:number;title_size?:number;title_bold?:boolean;title_color?:string;title_numbering?:'none'|'decimal'|'chinese';line?:'none'|'solid'|'dashed';line_color?:string;line_width?:number;bullet?:'none'|'disc'|'decimal'}
export interface BlockSettings {visible:boolean;column:'left'|'right';style:BlockStyle}
export interface LayoutSettings {schema_version:1;layout:'single'|'double';global_style:GlobalStyle;columns:{ratio:30|40|50;gap:number;left_background:string;right_background:string};blocks:Record<ModuleKey,BlockSettings>}
export const moduleKeys:ModuleKey[]=['summary','education','work','projects','skills','certificates'];
export const fonts=[{value:'sans',label:'Noto 黑体'},{value:'serif',label:'Noto 宋体'}] as const;
export const limits=schema.limits;
export const defaultBlockStyle=schema.block_style as Required<Pick<BlockStyle,'padding'|'spacing'|'title_size'|'title_bold'|'title_numbering'|'line'|'line_color'|'line_width'|'bullet'>>;
export function defaultLayout():LayoutSettings{return {schema_version:1,layout:'single',global_style:{...schema.global_style} as GlobalStyle,columns:{...schema.columns} as LayoutSettings['columns'],blocks:Object.fromEntries(moduleKeys.map(k=>[k,{visible:true,column:['skills','certificates'].includes(k)?'left':'right',style:{}}])) as LayoutSettings['blocks']};}
export function normalizeLayout(input:unknown):LayoutSettings {
 const next=defaultLayout();const old=input&&typeof input==='object'?input as Record<string,unknown>:{};
 if(old.schema_version!==1){next.layout=old.template_id==='template-06'?'double':'single';if(typeof old.color==='string'&&/^#[0-9a-f]{6}$/i.test(old.color))next.global_style.accent_color=old.color;return next;}
 const raw=old as unknown as LayoutSettings;
 const clean=(v:unknown,allowed:string[]):Record<string,unknown>=>{const result:Record<string,unknown>={};if(!v||typeof v!=='object'||Array.isArray(v))return result;
 const enums:Record<string,unknown[]>={font:['sans','serif'],title_numbering:['none','decimal','chinese'],line:['none','solid','dashed'],bullet:['none','disc','decimal']};
 for(const [k,x]of Object.entries(v)){if(!allowed.includes(k))continue;const b=(limits as Record<string,number[]>)[k];if(b&&typeof x==='number'&&Number.isFinite(x)&&x>=b[0]!&&x<=b[1]!)result[k]=x;else if(enums[k]?.includes(x))result[k]=x;else if(k==='title_bold'&&typeof x==='boolean')result[k]=x;else if(!b&&!enums[k]&&k!=='title_bold'&&typeof x==='string'&&/^#[0-9a-f]{6}$/i.test(x))result[k]=x;}return result;};
 next.layout=raw.layout==='double'?'double':'single';next.global_style={...next.global_style,...clean(raw.global_style,Object.keys(schema.global_style))};next.columns={...next.columns,...clean(raw.columns,['gap','left_background','right_background'])};if([30,40,50].includes(raw.columns?.ratio))next.columns.ratio=raw.columns.ratio;
 moduleKeys.forEach(k=>{const b=raw.blocks?.[k];if(typeof b?.visible==='boolean')next.blocks[k].visible=b.visible;if(b?.column==='left'||b?.column==='right')next.blocks[k].column=b.column;next.blocks[k].style=clean(b?.style,[...Object.keys(schema.block_style),'font','font_size','text_color','background','title_color']);});return next;
}
export function readingOrder(order:string[],s:LayoutSettings):string[]{return s.layout==='single'?[...order]:[...order.filter(k=>s.blocks[k as ModuleKey]?.column==='left'),...order.filter(k=>s.blocks[k as ModuleKey]?.column!=='left')];}
