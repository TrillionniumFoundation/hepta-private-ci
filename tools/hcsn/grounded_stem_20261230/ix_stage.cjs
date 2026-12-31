'use strict';
const {check}=require('./sv_form.cjs');
const {sha,digest}=require('./gsm_edit.cjs');
const {project}=require('./ip_input.cjs');
const {acquire:old}=require('./ip_stage.cjs');
const {levels}=require('./ip_bounds.cjs');
const {predict}=require('./ix_model.cjs');
const spec=require('./ix_sources.json');
// Canonical form of the union of two directed sets of disjoint paths.
// Order each rooted component by the four labeled ports, then minimize over roots.
function canonical(t){
  if(t.domain!=='blocks')return;
  const a=levels(t.objects,t.init,true),b=levels(t.objects,t.goal,false);
  if(!a||!b)return;
  const left=new Set(t.objects),words=[];
  function word(x){
    const ids=new Map([[x,0]]),queue=[x],rows=[];
    const tag=y=>{
      if(y===undefined)return -2;
      if(y===null)return -1;
      if(!ids.has(y)){ids.set(y,queue.length);queue.push(y)}
      return ids.get(y);
    };
    for(const z of queue)rows.push([a.under.get(z),a.over.get(z),b.under.get(z),b.over.get(z)].map(tag));
    return {queue,s:JSON.stringify(rows)};
  }
  while(left.size){
    const {queue}=word(left.values().next().value);
    for(const x of queue)left.delete(x);
    words.push(queue.map(x=>word(x).s).sort()[0]);
  }
  return JSON.stringify(words.sort());
}
function split(q,legacy){
  const prior=new Set(legacy.map(canonical).filter(Boolean)),seen=new Set();
  const ids={all:[],incompatible:[],small:[],old:[],repeat:[],independent:[]};
  for(const [i,t] of q.entries()){
    ids.all.push(i);
    const c=canonical(t);
    if(!c)ids.incompatible.push(i);
    else if(t.objects.length<=4)ids.small.push(i);
    else if(prior.has(c))ids.old.push(i);
    else if(seen.has(c))ids.repeat.push(i);
    else {seen.add(c);ids.independent.push(i)}
  }
  return ids;
}
function acquire(root,previous){
  const fs=require('node:fs'),files=[];
  function read(path,n){
    const v=fs.readFileSync(root+'/'+path,'utf8');
    check(Buffer.byteLength(v)===n,'file size');
    files.push(sha(v));
    return v;
  }
  const raw=read(spec.domain.path,spec.domain.size);
  const q=spec.samples.map(([i,n])=>{
    const s=read(spec.template.replace('#',String(i)),n);
    try{
      const t=project(s);
      check(t.domain==='blocksworld-4ops','task domain');
      return {...t,domain:'blocks'};
    }catch{
      return {domain:'unsupported',objects:[],init:[],goal:[]};
    }
  });
  const prior=old(previous);
  check(digest(prior.meta)===digest(require('./ip_seal.json').meta),'old lineage');
  const groups=split(q,prior.q);
  const meta={source:digest(spec),previous:digest(prior.meta),input:digest(q),files:digest(files),groups:digest(groups)};
  return {q,groups,meta,raw};
}
function seal(q,meta,p){
  check(meta.source===digest(spec)&&meta.input===digest(q),'source');
  const z=predict(q);
  check(JSON.stringify(z)+'\n'===p,'forecast');
  return {meta,methods:z.methods,n:q.length,prediction:sha(p),bytes:Buffer.byteLength(p)};
}
module.exports={canonical,split,acquire,seal};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,d]=process.argv.slice(2);
  if(mode==='prepare'){
    const {q,meta}=acquire(a,b);write(c,q);write(d,meta);
  }else if(mode==='seal'){
    process.stdout.write(JSON.stringify(seal(JSON.parse(read(a)),JSON.parse(read(b)),read(c)))+'\n');
  }else throw Error('mode');
}
