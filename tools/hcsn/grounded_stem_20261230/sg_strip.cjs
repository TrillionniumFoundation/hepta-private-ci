'use strict';
const {check}=require('./sv_form.cjs');
const {sha,digest}=require('./gsm_edit.cjs');
const {previous,strip:scene}=require('./nl_strip.cjs');
const {predict,clean}=require('./sg_model.cjs');
const historical=['nl','na','nx'].map(n=>require('./'+n+'_seal.json').meta.sha256);
const repo='LauraRuis/groundedSCAN',ref='29d2247dff8f060f81910092a3bc01eef6874ff7';
const file='data/demo_dataset/dataset.txt';
function num(x){
  if(typeof x==='number'&&Number.isSafeInteger(x))return x;
  return typeof x==='string'&&/^\d{1,5}$/.test(x)?Number(x):null;
}
function position(t){return [num(t?.column),num(t?.row)]}
function parse(raw){
  const d=JSON.parse(raw.replace(/^\uFEFF/,''));
  check(d&&typeof d==='object'&&d.examples&&!Array.isArray(d.examples),'schema');
  const pairs=Object.entries(d.examples).sort(([a],[b])=>a<b?-1:a===b?0:1);
  check(pairs.length&&pairs.every(([k,v])=>/^[a-zA-Z0-9_-]+$/.test(k)&&Array.isArray(v)),'split');
  return pairs;
}
function project(t){
  const s=t?.situation,entries=s?.placed_objects;
  const items=entries&&typeof entries==='object'?Object.values(entries).map(p=>{
    const [x,y]=position(p?.position);
    return {type:clean(p?.object?.shape),color:clean(p?.object?.color),size:num(p?.object?.size),x,y};
  }).sort((a,b)=>a.x-b.x||a.y-b.y||a.size-b.size||
     (JSON.stringify(a)<JSON.stringify(b)?-1:JSON.stringify(a)===JSON.stringify(b)?0:1)):null;
  return {cmd:typeof t?.command==='string'?t.command:'',grid:num(s?.grid_size),
          at:[...position(s?.agent_position),num(s?.agent_direction)],items};
}
function strip(raw){
  const pairs=parse(raw);
  const splits=pairs.map(([key,a])=>[key,a.length]),q=pairs.flatMap(([,v])=>v.map(project));
  return {q,meta:{repo,ref,file,bytes:Buffer.byteLength(raw),sha256:sha(raw),splits,input:digest(q)}};
}
function separate(q,meta){
  const tags=meta.splits.flatMap(([k,n])=>Array(n).fill(k));
  check(tags.length===q.length,'split sizes');
  const old=k=>/^(?:train|dev|val|valid|validation)$/i.test(k);
  const keys=q.map(t=>JSON.stringify([clean(t.cmd),t.grid,t.at,t.items]));
  const worlds=q.map(t=>JSON.stringify([t.grid,t.at,t.items]));
  const previous=new Set(),seen=new Set(),priorWorld=new Set(),unique=new Set();
  const held=[],extra=[];
  for(let i=0;i<q.length;i++)if(old(tags[i])){
    previous.add(keys[i]);priorWorld.add(worlds[i]);
  }
  let duplicates=0,overlap=0,evalRows=0;
  for(let i=0;i<q.length;i++)if(!old(tags[i])){
    evalRows++;
    if(previous.has(keys[i])){overlap++;continue}
    if(seen.has(keys[i])){duplicates++;continue}
    seen.add(keys[i]);held.push(i);
    if(!priorWorld.has(worlds[i]))extra.push(i);
    unique.add(clean(q[i].cmd));
  }
  return {tags,held,extra,info:{evalRows,overlap,duplicates,held:held.length,extra:extra.length,
    commands:unique.size,mask:digest(held),stress:digest(extra)}};
}
function seal(q,meta,p,N,T,H,...hist){
  check(meta.repo===repo&&meta.ref===ref&&meta.file===file&&meta.input===digest(q),'binding');
  const t=predict(q);
  check(JSON.stringify(t)+'\n'===p,'prediction');
  const commands=q.map(t=>({text:clean(t.cmd)}));
  const others=[N,T,H].map((s,i)=>{
    check(sha(s)===historical[i],'history');
    const z=scene(s).q,seen=new Set(z.map(t=>clean(t.text)));
    return {n:z.length,overlap:commands.filter(t=>seen.has(t.text)).length};
  });
  return {meta,n:q.length,methods:t.methods,prediction:sha(p),bytes:Buffer.byteLength(p),
          previous:previous(hist,commands),others,separate:separate(q,meta).info};
}
module.exports={num,position,parse,project,strip,separate,seal};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,...rest]=process.argv.slice(2);
  if(mode==='strip'){
    const {q,meta}=strip(read(a));write(b,q);write(c,meta);
  }else if(mode==='seal'){
    const z=seal(JSON.parse(read(a)),JSON.parse(read(b)),read(c),...rest.map(read));
    process.stdout.write(JSON.stringify(z)+'\n');
  }else throw Error('mode');
}
