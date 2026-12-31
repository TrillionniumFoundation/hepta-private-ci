'use strict';
const {sha,digest}=require('./gsm_edit.cjs');
const {project}=require('./ip_input.cjs');
const {predict}=require('./ip_model.cjs');
const {check}=require('./sv_form.cjs');
const {repo,ref,origins}=require('./ip_sources.json');
function acquire(root){
  const fs=require('node:fs'),q=[],sources=[],domains={};
  for(const {name,domain,problems} of origins){
    const read=f=>{
      const s=fs.readFileSync(root+'/'+f.path,'utf8');
      check(Buffer.byteLength(s)===f.size,'size');return s;
    };
    const raw=read(domain);
    domains[name]=raw;
    const files=problems.map(f=>{
      const p=read(f);
      let t;
      try{t=project(p)}catch{
        t={domain:'unsupported',objects:[],init:[],goal:[]};
      }
      q.push(t);
      return sha(p);
    });
    sources.push({name,domain:sha(raw),n:problems.length,files});
  }
  return {q,domains,meta:{repo,ref,input:digest(q),sources}};
}
function seal(q,meta,p){
  check(meta.repo===repo&&meta.ref===ref&&meta.input===digest(q),'identity');
  const expected=predict(q);
  check(JSON.stringify(expected)+'\n'===p,'prediction');
  return {meta,methods:expected.methods,n:q.length,unique:new Set(q.map(digest)).size,
          prediction:sha(p),bytes:Buffer.byteLength(p)};
}
module.exports={acquire,seal};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c]=process.argv.slice(2);
  if(mode==='prepare'){
    const {q,meta}=acquire(a);write(b,q);write(c,meta);
  }else if(mode==='seal'){
    process.stdout.write(JSON.stringify(seal(JSON.parse(read(a)),JSON.parse(read(b)),read(c)))+'\n');
  }else throw Error('mode');
}
