'use strict';
// Corrective replay only. Verify previous inputs and predictions before size adaptation.
const {sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse,strip,separate}=require('./sg_strip.cjs');
const {reference,judge}=require('./sg_score.cjs');
const {methods,predict}=require('./ss_model.cjs');
const seal=require('./sg_seal.json');
function run(Y,P){
  check(sha(Y)===seal.meta.sha256&&sha(P)===seal.prediction,'pin');
  const {q,meta}=strip(Y),{tags,held}=separate(q,meta),items=JSON.parse(P).items;
  check(digest(held)===seal.separate.mask&&meta.input===seal.meta.input,'sample');
  const refs=parse(Y).flatMap(([,v])=>v.map(reference));
  const out=predict(q);
  for(const [i,t] of out.items.entries()){
    check(JSON.stringify(t.out[1])===JSON.stringify(items[i].out[0]),'frozen change');
    if(!t.size)check(JSON.stringify(t.out[0])===JSON.stringify(t.out[1]),'scope');
  }
  function panel(ids){
    const byMethod={},reasons={};
    let sizes=0;
    for(const i of ids){
      const t=out.items[i];
      sizes+=t.size;
      const k=t.out[0].reason;reasons[k]=(reasons[k]||0)+1;
    }
    for(const [j,m] of methods.entries()){
      const r={success:0,accepts:0,exact:0,reached:0,bind:0,empty:0,unsafe:0,steps:0,changed:0,loss:0,gain:0};
      for(const i of ids){
        const a=out.items[i].out[j],f=items[i].out[0];
        const z=judge(q[i],refs[i],a),base=judge(q[i],refs[i],f);
        for(const k of ['success','accepts','exact','reached','bind','empty','unsafe'])r[k]+=z[k];
        r.steps+=a.actions.length;
        r.changed+=JSON.stringify(a)!==JSON.stringify(f);
        r.loss+=base.success&&!z.success;r.gain+=!base.success&&z.success;
      }
      byMethod[m]=r;
    }
    return {n:ids.length,sizes,reasons,byMethod};
  }
  const all=panel(q.map((_,i)=>i)),main=panel(held);
  const splits=Object.fromEntries(meta.splits.map(([k])=>{
    const x=panel(tags.flatMap((s,i)=>s===k?[i]:[]));
    return [k,{n:x.n,sizes:x.sizes,success:x.byMethod.rank.success}];
  }));
  return {seal:seal.prediction,prediction:digest(out),all,main,splits};
}
module.exports={run};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
