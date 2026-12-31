'use strict';
const {roots,colors}=require('./bc_weights.json');
const {norm}=require('./gsm_edit.cjs');
const numeral='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split(' ');
function number(s){
  const i=numeral.indexOf(s);
  return i>=0?i:/^\d{1,5}$/.test(s)?Number(s):/^(a|an)$/.test(s)?1:null;
}
const singular=x=>{
  if(Object.hasOwn(roots,x)||/^(?:glass|grass|canvas|compass|lens|bus|pajamas|scissors)$/.test(x))return x;
  const a={mice:'mouse',geese:'goose',children:'child',people:'person',knives:'knife',leaves:'leaf',loaves:'loaf',shelves:'shelf',scarves:'scarf',buses:'bus',pianos:'piano'};
  if(Object.hasOwn(a,x))return a[x];
  return x.replace(/ies$/,'y').replace(/(ch|sh|x|z|ss|to|ro|go)es$/,'$1').replace(/([^s])s$/,'$1');
};
const clean=s=>norm(s).replace(/[’']/g,'').replace(/-/g,' ').replace(/\s+/g,' ').trim();
const words=s=>clean(s).match(/[a-z]+|\d+/g)||[];
const shade=s=>s==='grey'?'gray':s==='golden'?'gold':s;
const colorSet=new Set(colors);
function noun(s){
  return words(s).filter(t=>!/^(?:a|an|the|some)$/.test(t)).map(singular).join(' ');
}
function family(s){
  const keys=words(s).map(singular);
  for(const t of keys.slice().reverse())if(Object.hasOwn(roots,t))return roots[t];
  return 0;
}
function queryFamily(s){
  const word=noun(s),k=word.split(' ').at(-1);
  if(/\b(?:fruit|vegetable)s?\s+(?:and|or)\s+(?:fruit|vegetable)s?\b/.test(s))return 10;
  if(/\b(?:object|thing|item|piece|stuff)$/.test(word))return 0;
  if(/\b(?:clothing|clothes|garment)\b/.test(word))return 7;
  if(/\b(?:instrument|furniture|stationery|food)\b/.test(word))return family(word);
  if(/^(?:animal|bird|fruit|vegetable|vehicle|flower|tool|toy|mammal)$/.test(k))return family(k);
  return -1;
}
function elements(s){
  return s.split(/\s*(?:,\s*(?:and\s+)?|;|\band\b|\bplus\b)\s*/).map(z=>z.trim()).filter(Boolean);
}
function inventory(s){
  const m=s.match(/\bhow many\s+(.+?)\s+(?:do|did|does|have|are|were|is|can|will)\b/);
  if(!m)return null;
  const query=m[1].replace(/\s+in (?:all|total)$/,'');
  const hdr=s.slice(0,m.index).replace(/^.*?\b(?:i|we)\s+(?:have|own|see|bought|possess|found|had)\s+/,'').replace(/[.!?]+$/,'');
  const chunks=elements(hdr),items=[];
  for(const c of chunks){
    const w=words(c),n=number(w[0]);
    if(!w.length)return null;
    const name=noun((n===null?w:w.slice(1)).join(' '));
    if(!name)return null;
    items.push({name,qty:n??1,cls:family(name)});
  }
  if(!items.length||items.length>64)return null;
  return {kind:'count',items,query:noun(query),target:queryFamily(query)};
}
function splitOptions(s){
  const parts=[...s.matchAll(/\(([a-z])\)\s*/g)];
  if(parts.length<2)return null;
  const options=parts.map((m,i)=>{
    const tail=s.slice(m.index+m[0].length,parts[i+1]?.index).replace(/[.;\s]+$/,'');
    return {key:'('+m[1].toUpperCase()+')',value:shade(tail.trim()),num:number(tail.trim())};
  });
  if(new Set(options.map(o=>o.key)).size!==options.length)return null;
  return {s:s.slice(0,parts[0].index).replace(/(?:answer )?(?:options|choices)\s*[:.]\s*$/,'').trim(),options};
}
function scene(s,options){
  let cut=s.lastIndexOf('.',s.lastIndexOf('?'));
  const action=s.search(/\b(?:remove |take away |discard )/);
  if(action>0&&action<cut)cut=s.lastIndexOf('.',action);
  if(cut<0)return null;
  const body=s.slice(0,cut).split(':').at(-1),q=s.slice(cut+1).trim();
  const known=new Set(colors);
  if(options.filter(o=>colorSet.has(o.value)).length>=3)
    for(const o of options)if(/^[a-z]+$/.test(o.value))known.add(o.value);
  const items=[];
  for(const part of elements(body)){
    const w=words(part);
    let i=w.findIndex(t=>known.has(t));
    if(i<0)continue;
    const color=shade(w[i]);
    const name=noun(w.slice(i+1).join(' ').replace(/\s+(?:in a row|in that order|from left to right)$/,''));
    if(!name)return null;
    items.push({name,color});
  }
  if(!items.length||items.length>15)return null;
  return {kind:'scene',items,q,options};
}
function parse(raw){
  const s=clean(raw),opt=splitOptions(s);
  return opt?scene(opt.s,opt.options):inventory(s);
}
module.exports={parse,noun,number,words,shade,colors,clean,singular,queryFamily};
