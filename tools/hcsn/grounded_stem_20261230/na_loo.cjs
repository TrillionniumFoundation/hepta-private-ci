'use strict';
// Secondary stability check on old feedback only. Does not select or alter the fit.
const {norm,sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {strip,parse}=require('./nl_strip.cjs');
const {label}=require('./nl_score.cjs');
const {partition,train}=require('./na_edit.cjs');
const {alternatives}=require('./na_model.cjs');
const fit=require('./na_fit.json'),seal=require('./nl_seal.json');
function audit(N){
  check(sha(N)===seal.meta.sha256,'source');
  const y=parse(N).map(t=>label(t.label));
  const rows=strip(N).q.map((t,i)=>({...alternatives(t),y:y[i],key:norm(t.text),batch:partition(t.text)}));
  const old=train(rows);
  check(digest(old.ids)===digest(fit.ids)&&digest(old.log)===digest(fit.log),'baseline');
  const kept={A:[0,0,0],B:[0,0,0],V:[0,0,0]};
  for(const [key,batch] of new Map(rows.map(t=>[t.key,t.batch]))){
    const a=train(rows.filter(t=>t.key!==key));
    const k=kept[batch];
    for(let i=0;i<3;i++)k[i]+=a.ids[i+1]===old.ids[i+1];
  }
  const zero=train(rows.map(t=>({...t,v:t.v.map(()=>t.v[0])})));
  check(zero.log.every(x=>!x.length),'identical alternatives');
  const policy=train(rows.map(t=>({...t,y:t.v[0]})));
  check(policy.log.every(x=>!x.length),'self confirmation');
  return {kept,zero:zero.log,policy:policy.log};
}
module.exports={audit};
if(require.main===module)process.stdout.write(JSON.stringify(audit(require('node:fs').readFileSync(process.argv[2],'utf8')))+'\n');
