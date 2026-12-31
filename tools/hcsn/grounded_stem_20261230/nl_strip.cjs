'use strict';
const {norm,sha,pin,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {predict}=require('./nl_model.cjs');
const {mask}=require('./bc_strip.cjs');
const bc=require('./bc_seal.json');
const repo='lil-lab/nlvr',ref='18924841aa96d519cfb8584f0945350f07a6d860';
const file='nlvr/test/test.json';
const lines=s=>s.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/).filter(z=>z.trim());
const parse=s=>lines(s).map(s=>JSON.parse(s));
function strip(raw){
  const q=parse(raw).map(({sentence,structured_rep})=>({
    text:sentence,boxes:structured_rep.map(g=>g.map(({x_loc,y_loc,type,color,size})=>[x_loc,y_loc,type,color,size]))
  }));
  const meta={repo,ref,file,bytes:Buffer.byteLength(raw),sha256:sha(raw),input:digest(q)};
  return {q,meta};
}
function previous(files,q){
  const pins=[...bc.pins,...bc.meta.source.map(z=>z.sha256)];
  check(pins[0]===pin&&files.length===7&&files.every((s,j)=>sha(s)===pins[j]),'history');
  return files.map((raw,j)=>{
    let old;
    if(j>=5)old=JSON.parse(raw).examples.map(t=>t.input);
    else if(j===1)old=JSON.parse(raw).map(t=>t.Body+' '+t.Question);
    else old=lines(raw).map(l=>j>=3?l.split('\t')[0]:JSON.parse(l).question);
    const full=new Set(old.map(norm)),masked=new Set(old.map(mask));
    return {pin:pins[j],n:old.length,exact:q.filter(t=>full.has(norm(t.text))).length,
      masked:q.filter(t=>masked.has(mask(t.text))).length};
  });
}
function seal(q,meta,p,...files){
  check(meta.repo===repo&&meta.ref===ref&&meta.file===file&&meta.input===digest(q),'binding');
  const t=predict(q);
  check(JSON.stringify(t)+'\n'===p,'prediction');
  return {meta,n:q.length,methods:t.methods,previous:previous(files,q),
          uniqueText:new Set(q.map(o=>norm(o.text))).size,
          uniquePaired:new Set(q.map(o=>digest([norm(o.text),o.boxes.map(g=>g.map(v=>JSON.stringify(v)).sort()).sort((a,b)=>{
            const x=JSON.stringify(a),y=JSON.stringify(b);return x<y?-1:x===y?0:1;
          })]))).size,
          prediction:sha(p),bytes:Buffer.byteLength(p)};
}
module.exports={strip,seal,parse,previous};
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
