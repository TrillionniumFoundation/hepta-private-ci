'use strict';
const {sha,digest,norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {mask}=require('./bc_strip.cjs');
const {strip:extract,previous}=require('./nl_strip.cjs');
const {domain}=require('./nl_model.cjs');
const {compile,decode,candidates,choices,answer}=require('./na_model.cjs');
const {make}=require('./nx_laws.cjs');
const old=require('./nl_seal.json'),dev=require('./na_seal.json');
const repo='lil-lab/nlvr',ref='a4f4596ce793d06279f96ec3e0596f79dfc4243d';
const file='nlvr/hidden/hidden_final.json';
const perms=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];
const shifts=new Map([['blue','black'],['yellow','blue'],['black','yellow']]);
function rotate(x){
  const boxes=x.boxes.map(g=>g.map(o=>({...o,c:shifts.get(o.c)||o.c})));
  return {...x,boxes};
}
function strip(raw){
  const {q,meta}=extract(raw);
  return {q,meta:{...meta,repo,ref,file}};
}
function predict(q,spec){
  const {f,omissions}=spec;
  check(q.length>0&&f.banks.length===6&&f.ids.length===6,'fit');
  const base=f.banks.map((w,j)=>{
    check(digest(w)===digest(candidates[f.ids[j]]),'policy');return decode(w);
  });
  const omitted=['single','rank','uniform'].map(k=>choices[omissions[k].ids[2]]);
  const methods=f.methods.concat('shift','noSingle','noRank','noUniform');
  function outputs(x){
    const v=base.map(c=>answer(x,c));
    check(v[5]===answer(x,{mode:'direct',separate:true,uniform:true}),'direct');
    return v.concat(answer(rotate(x),base[2]),omitted.map(c=>answer(x,c)));
  }
  const items=q.map(t=>{
    const x=compile(t),out=outputs(x);
    const invariant=perms.every(p=>outputs({...x,boxes:p.map(i=>x.boxes[i])}).every((v,j)=>v===out[j]));
    return {kind:x.kind,out,invariant};
  });
  return {methods,fit:digest(spec),input:digest(q),items};
}
const canonicalScene=t=>JSON.stringify(domain(t).map(g=>JSON.stringify(g.map(o=>JSON.stringify(o)).sort())).sort());
const delex=s=>mask(s).replace(/\b(?:yellow|blue|black)\b/g,'@c')
  .replace(/\b(?:circle|square|triangle|block|cube)s?\b/g,'@t')
  .replace(/\b(?:small|large|medium|big)\b/g,'@z');
function separate(q,N,T){
  check(sha(N)===old.meta.sha256&&sha(T)===dev.meta.sha256,'history');
  const synth=[];make(t=>synth.push(t));
  const groups=[extract(N).q,extract(T).q,synth],ban=new Set(),stress=new Set();
  const entries=q.map(t=>[norm(t.text),mask(t.text),canonicalScene(t),delex(t.text)]);
  const overlaps=groups.map(g=>{
    const texts=new Set(g.map(t=>norm(t.text))),masks=new Set(g.map(t=>mask(t.text)));
    const worlds=new Set(g.map(canonicalScene)),skeletons=new Set(g.map(t=>delex(t.text)));
    let exact=0,masked=0,scene=0,skeleton=0;
    for(const [key,u,v,w] of entries){
      const a=texts.has(key),b=masks.has(u),c=worlds.has(v),d=skeletons.has(w);
      exact+=a;masked+=b;scene+=c;skeleton+=d;
      if(a||b||c)ban.add(key);
      if(a||b||c||d)stress.add(key);
    }
    return {n:g.length,exact,masked,scene,skeleton};
  });
  const retain=s=>entries.flatMap(([key],i)=>s.has(key)?[]:[i]);
  const main=retain(ban),extra=retain(stress);
  const count=ids=>({n:ids.length,groups:new Set(ids.map(i=>entries[i][0])).size,digest:digest(ids)});
  return {main,extra,info:{overlaps,main:count(main),extra:count(extra)}};
}
function seal(q,meta,p,fit,N,T,...files){
  check(meta.repo===repo&&meta.ref===ref&&meta.file===file&&meta.input===digest(q),'binding');
  const t=predict(q,JSON.parse(fit));
  check(JSON.stringify(t)+'\n'===p,'prediction');
  return {meta,n:q.length,fit:sha(fit),methods:t.methods,prediction:sha(p),bytes:Buffer.byteLength(p),
          previous:previous(files,q),separate:separate(q,N,T).info};
}
module.exports={rotate,strip,predict,separate,seal};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,...rest]=process.argv.slice(2);
  if(mode==='strip'){
    const {q,meta}=strip(read(a));write(b,q);write(c,meta);
  }else if(mode==='predict'){
    process.stdout.write(JSON.stringify(predict(JSON.parse(read(a)),JSON.parse(read(b))))+'\n');
  }else if(mode==='seal'){
    const z=seal(JSON.parse(read(a)),JSON.parse(read(b)),read(c),...rest.map(read));
    process.stdout.write(JSON.stringify(z)+'\n');
  }else throw Error('mode');
}
