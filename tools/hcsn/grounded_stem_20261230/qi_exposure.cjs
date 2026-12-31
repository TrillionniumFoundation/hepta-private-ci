'use strict';
// Uses a sealed private prediction trace, without labels or training rows.
const {sha,digest}=require('./gsm_edit.cjs');
const {sequence,check}=require('./ap_form.cjs');
const {models}=require('./ap_fit.json');
const {edits}=require('./qi_leave.json');
const {prediction}=require('./ap_seal.json');
function main(raw){
  check(sha(raw)===prediction,'sealed trace');
  const q=JSON.parse(raw);
  check(q.methods[3]==='joint'&&q.methods[4]==='target','methods');
  const inputs=q.items.map(({obs})=>{
    if(!obs)return null;
    const {acts,events:[e,f],nums,locks}=obs;
    const values=sequence(nums.map(v=>v.split('/').map(BigInt)),acts);
    const r=Math.min(7,nums.length+2),c=4*e+f,v=models.init[r][c];
    check(r===obs.row&&c===obs.col,'address');
    return {r,c,values,locked:locks.some(Boolean),fallback:values[v]??values[1]};
  });
  const rule=(w)=>inputs.map(x=>{
    if(!x)return null;
    const {r,c,values,locked,fallback}=x;
    return locked?values[0]:values[w[16*r+c]]??fallback;
  });
  const joint=rule(models.joint.flat()),target=rule(models.target.flat());
  check(q.items.every((t,i)=>t.out[3]===joint[i]&&t.out[4]===target[i]),'rule comparator');
  const variants=new Map();
  for(const e of edits){
    check(e.name==='joint'&&e.patch.length===1,'edit family');
    if(variants.has(e.after)){
      variants.get(e.after).counts[e.d]+=e.count;
      continue;
    }
    const [[r,c,b,k]]=e.patch,flat=models.joint.flat();
    check(flat[16*r+c]===b,'stale');flat[16*r+c]=k;
    const replay=Array.from({length:8},(_,i)=>flat.slice(i*16,i*16+16));
    check(digest(replay)===e.after,'checksum');
    const outputs=rule(flat);
    let touched=0,protectedCount=0,changed=0;
    for(const [i,x] of inputs.entries()){
      const on=x&&x.r===r&&x.c===c,diff=outputs[i]!==joint[i];
      check(!diff||on&&!x.locked,'nonlocal');
      if(on){touched++;protectedCount+=x.locked}
      changed+=diff;
    }
    const counts=[0,0];counts[e.d]=e.count;
    variants.set(e.after,{patch:e.patch[0],table:e.after,counts,output:digest(outputs),touched,protectedCount,changed});
  }
  const changes=[...variants.values()];
  const effect=changes.filter(t=>t.changed);
  const impact=[0,1].map(j=>effect.reduce((s,t)=>s+t.counts[j],0));
  return {prediction,target:digest(target),joint:digest(joint),all:changes.length,nonempty:effect.length,
    impact,max:Math.max(...changes.map(x=>x.changed)),changes};
}
module.exports={main};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
