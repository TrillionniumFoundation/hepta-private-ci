'use strict';
const {check}=require('./sv_form.cjs');
const {sha,digest,norm,pin:source}=require('./gsm_edit.cjs');
const {predict}=require('./sv_predict.cjs');
const repo='arkilpatel/SVAMP',ref='78e727689e1c1bebfc4be39c446898e8e10b0518',path='SVAMP.json';
function strip(raw){
  const q=JSON.parse(raw).map(({Body,Question})=>[Body,Question]);
  const meta={repo,ref,path,sha256:sha(raw),bytes:Buffer.byteLength(raw),input:digest(q),rows:q.length};
  return {q,meta};
}
function seal(train,q,meta,p){
  check(sha(train)===source&&meta.input===digest(q)&&meta.rows===q.length&&
        meta.repo===repo&&meta.ref===ref&&meta.path===path,'source');
  const t=predict(q);
  check(JSON.stringify(t)+'\n'===p,'replay');
  const mask=s=>s.replace(/\d+(?:[.,/]\d+)*%?/gu,'#');
  const src=train.trimEnd().split('\n').map(l=>norm(JSON.parse(l).question));
  const full=q.map(a=>norm(a.join(' '))),body=q.map(a=>a[0]);
  const same=new Set(src),masked=new Set(src.map(mask));
  return {meta,train:source,fit:t.fit,oldFit:t.oldFit,methods:t.methods,
    distinct:new Set(full).size,distinctBodies:new Set(body).size,
    exact:full.filter(s=>same.has(s)).length,masked:full.filter(s=>masked.has(mask(s))).length,
    prediction:sha(p),predictionBytes:Buffer.byteLength(p)};
}
module.exports={strip,seal};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8'),write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,d]=process.argv.slice(2);
  if(mode==='strip'){
    const {q,meta}=strip(read(a));write(b,q);write(c,meta);
  }else if(mode==='seal'){
    const s=seal(read(a),JSON.parse(read(b)),JSON.parse(read(c)),read(d));
    process.stdout.write(JSON.stringify(s)+'\n');
  }else throw Error('usage');
}
