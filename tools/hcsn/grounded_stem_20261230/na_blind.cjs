'use strict';
const {domain}=require('./nl_model.cjs');
const {sha,digest,norm}=require('./gsm_edit.cjs');
const {mask}=require('./bc_strip.cjs');
const {check}=require('./sv_form.cjs');
const {strip:extract,previous}=require('./nl_strip.cjs');
const {compile,answer,decode,candidates}=require('./na_model.cjs');
const old=require('./nl_seal.json');
const repo='lil-lab/nlvr',ref='18924841aa96d519cfb8584f0945350f07a6d860',file='nlvr/dev/dev.json';
const perms=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]];
function strip(raw){
  const {q,meta}=extract(raw);
  return {q,meta:{...meta,repo,ref,file}};
}
function predict(q,f){
  check(q.length>0&&f.ids.length===6&&f.methods.length===6&&f.banks.length===6,'fit');
  const codes=f.banks.map((w,j)=>{
    check(digest(w)===digest(candidates[f.ids[j]]),'choice');return decode(w);
  });
  const items=q.map(t=>{
    const x=compile(t),out=codes.map(c=>answer(x,c));
    check(out[5]===answer(x,{mode:'direct',separate:true,uniform:true}),'all hand');
    const invariant=perms.every(p=>{
      const y={...x,boxes:p.map(j=>x.boxes[j])};
      return codes.every((c,j)=>answer(y,c)===out[j]);
    });
    return {kind:x.kind,out,invariant};
  });
  return {methods:f.methods,fit:digest(f),input:digest(q),items};
}
const scene=q=>JSON.stringify(domain(q).map(g=>JSON.stringify(g.map(o=>JSON.stringify(o)).sort())).sort());
function separate(q,N){
  check(sha(N)===old.meta.sha256,'old source');
  const oldRows=extract(N).q;
  const texts=new Set(oldRows.map(t=>norm(t.text))),masks=new Set(oldRows.map(t=>mask(t.text)));
  const scenes=new Set(oldRows.map(scene)),excluded=new Set();
  let exact=0,masked=0,shared=0;
  for(const t of q){
    const a=texts.has(norm(t.text)),b=masks.has(mask(t.text)),c=scenes.has(scene(t));
    if(a||b||c)excluded.add(norm(t.text));
    exact+=a;masked+=b;shared+=c;
  }
  const indices=q.flatMap((t,i)=>excluded.has(norm(t.text))?[]:[i]);
  return {indices,info:{old:oldRows.length,exact,masked,shared,excludedGroups:excluded.size,
    n:indices.length,includedGroups:new Set(indices.map(i=>norm(q[i].text))).size,mask:digest(indices)}};
}
function seal(q,meta,p,fit,N,...files){
  check(meta.repo===repo&&meta.ref===ref&&meta.file===file&&meta.input===digest(q),'binding');
  const f=JSON.parse(fit),t=predict(q,f);
  check(JSON.stringify(t)+'\n'===p,'prediction');
  return {meta,n:q.length,fit:sha(fit),methods:t.methods,prediction:sha(p),bytes:Buffer.byteLength(p),
          previous:previous(files,q),separate:separate(q,N).info};
}
module.exports={strip,predict,separate,seal};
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
