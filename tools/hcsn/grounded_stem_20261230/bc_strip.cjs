'use strict';
const {sha,pin,norm,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const gsm=require('./gsm_seal.json'),sv=require('./sv_seal.json'),ap=require('./ap_seal.json');
const {predict}=require('./bc_model.cjs');
const repo='suzgunmirac/BIG-Bench-Hard',ref='9ee07bd481feebf959a6b59d61ea57bdcf30964d';
const names=['object_counting','reasoning_about_colored_objects'];
const parse=raw=>JSON.parse(raw.replace(/^\uFEFF/,'')).examples;
function strip(a,b){
  const q=[],source=[];
  for(const [i,raw] of [a,b].entries()){
    const rows=parse(raw);
    check(rows.length===250,'panel count');
    q.push(...rows.map(r=>r.input));
    source.push({file:'bbh/'+names[i]+'.json',bytes:Buffer.byteLength(raw),sha256:sha(raw)});
  }
  return {q,meta:{repo,ref,source,input:digest(q)}};
}
function previous(g,s,a,en,zh){
  const files=[g,s,a,en,zh],pins=[pin,sv.meta.sha256,ap.meta.sha256,gsm.source.en.sha256,gsm.source.zh.sha256];
  check(files.every((s,i)=>sha(s)===pins[i]),'historical pins');
  const q=files.map((t,i)=>{
    if(i===1)return JSON.parse(t).map(x=>x.Body+' '+x.Question);
    const lines=t.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/).filter(s=>s.trim());
    return lines.map(l=>i>=3?l.split('\t')[0]:JSON.parse(l).question);
  });
  return {pins,q};
}
const mask=s=>norm(s).replace(/\d+(?:[.,/]\d+)*|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b/gu,'#');
function overlap(xs,ys){
  const seen=new Set(xs.map(norm)),masked=new Set(xs.map(mask));
  return {n:xs.length,exact:ys.filter(q=>seen.has(norm(q))).length,masked:ys.filter(q=>masked.has(mask(q))).length};
}
function seal(q,meta,p,...files){
  check(meta.repo===repo&&meta.ref===ref&&meta.input===digest(q),'meta');
  const t=predict(q);
  check(JSON.stringify(t)+'\n'===p,'predictions');
  const old=previous(...files),groups=[q.slice(0,250),q.slice(250)];
  return {meta,methods:t.methods,pins:old.pins,previous:old.q.map(rows=>groups.map(panel=>overlap(rows,panel))),
    unique:groups.map(panel=>new Set(panel.map(norm)).size),
    maskedUnique:groups.map(panel=>new Set(panel.map(mask)).size),cross:overlap(groups[0],groups[1]),
    prediction:sha(p),predictionBytes:Buffer.byteLength(p)};
}
module.exports={strip,seal,names,parse,mask};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const write=(p,v)=>fs.writeFileSync(p,JSON.stringify(v)+'\n',{flag:'wx'});
  const [mode,a,b,c,d,...rest]=process.argv.slice(2);
  if(mode==='strip'){
    const {q,meta}=strip(read(a),read(b));write(c,q);write(d,meta);
  }else if(mode==='seal'){
    const z=seal(JSON.parse(read(a)),JSON.parse(read(b)),read(c),...[d,...rest].map(read));
    process.stdout.write(JSON.stringify(z)+'\n');
  }else throw Error('mode');
}
