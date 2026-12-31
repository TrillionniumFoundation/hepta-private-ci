'use strict';
const {sha,digest,norm}=require('./gsm_edit.cjs');
const {loadSources}=require('./ap_edit.cjs');
const {predict}=require('./ap_predict.cjs');
const {check}=require('./ap_form.cjs');
const spec={repo:'MatthewWaller/Arithmetic_Word_Problem_Compendium',
  ref:'4c3c2e39d9a4de898e7ce4060338e72db7398749',path:'sample.jsonl'};
const lines=raw=>raw.replace(/^\uFEFF/,'').trimEnd().split('\n').filter(s=>s.trim());
const mask=s=>norm(s).replace(/\d+(?:[.,/]\d+)*%?/gu,'#');
function strip(raw){
  const q=lines(raw).map(s=>JSON.parse(s).question);
  const meta={...spec,sha256:sha(raw),bytes:Buffer.byteLength(raw),input:digest(q),rows:q.length};
  return {q,meta};
}
function seal(gsm,sv,q,meta,p){
  check(meta.input===digest(q)&&meta.rows===q.length&&Object.keys(spec).every(k=>meta[k]===spec[k]),'meta');
  const t=predict(q);
  check(JSON.stringify(t)+'\n'===p,'prediction');
  const counts=loadSources(gsm,sv).map(rows=>{
    const exact=new Set(rows.map(a=>norm(a[0]))),masked=new Set(rows.map(a=>mask(a[0])));
    return {n:rows.length,exact:q.filter(s=>exact.has(norm(s))).length,masked:q.filter(s=>masked.has(mask(s))).length};
  });
  return {meta,binding:t.binding,methods:t.methods,counts,unique:new Set(q.map(norm)).size,
    maskedUnique:new Set(q.map(mask)).size,prediction:sha(p),predictionBytes:Buffer.byteLength(p)};
}
module.exports={strip,seal,lines,mask};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8'),write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,d,e]=process.argv.slice(2);
  if(mode==='strip'){
    const {q,meta}=strip(read(a));write(b,q);write(c,meta);
  }else if(mode==='seal'){
    const s=seal(read(a),read(b),JSON.parse(read(c)),JSON.parse(read(d)),read(e));
    process.stdout.write(JSON.stringify(s)+'\n');
  }else throw Error('usage');
}
