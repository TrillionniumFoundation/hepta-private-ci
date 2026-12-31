'use strict';
// After scoring only. Separate binding failure, path mismatch and reference anomalies.
const {sha,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse,strip,separate}=require('./sg_strip.cjs');
const {reference,replay,judge}=require('./sg_score.cjs');
const {methods,selector,motor,infer}=require('./sg_model.cjs');
const seal=require('./sg_seal.json');
function run(Y,P){
  check(sha(Y)===seal.meta.sha256&&sha(P)===seal.prediction,'pin');
  const {q,meta}=strip(Y),{held,extra}=separate(q,meta);
  check(digest(held)===seal.separate.mask&&digest(extra)===seal.separate.stress,'panels');
  const w=selector.map(t=>t.slice());w[7][12]=3;
  const rows=parse(Y).flatMap(([,v])=>v.map(reference)),{items}=JSON.parse(P);
  function panel(ids){
    const fixed={strict3:0,strict4:0,near3:0,near4:0,strictDelta:0,nearDelta:0};
    const controls={},hist={},byVerb={},references={},titles={};
    for(const i of ids){
      const a=items[i],obs=q[i],t=rows[i],v=a.out[0],r=judge(obs,t,v);
      const v3=infer(obs,w,motor),p3=infer(obs,w,motor,'lex'),p4=infer(obs,selector,motor,'lex');
      check(JSON.stringify(p3)===JSON.stringify(a.out[1]),'unused slot');
      fixed.strict3+=judge(obs,t,v3).success;fixed.strict4+=r.success;
      fixed.near3+=judge(obs,t,p3).success;fixed.near4+=judge(obs,t,p4).success;
      fixed.strictDelta+=JSON.stringify(v3)!==JSON.stringify(v);
      fixed.nearDelta+=JSON.stringify(p3)!==JSON.stringify(p4);
      const key=!r.accepts?v.reason:!r.bind?'binding':!r.reached?'endpoint':!r.exact?'actions':'success';
      const z=titles[key]??={n:0,zero:0,refEnd:0};
      z.n++;z.zero+=!v.actions.length;
      z.refEnd+=JSON.stringify(replay(obs,t.actions)?.slice(0,2))===JSON.stringify(t.goal);
      const b=byVerb[a.verb]??={n:0,success:0,multi:0};
      b.n++;b.success+=r.success;b.multi+=a.compound;
      for(const [j,m] of methods.entries()){
        const alt=judge(obs,t,a.out[j]),u=controls[m]??={changedBinding:0,sameTargetOtherRoute:0,sameEndpointOtherRoute:0};
        const differs=JSON.stringify(a.out[j].actions)!==JSON.stringify(v.actions);
        u.changedBinding+=JSON.stringify(a.out[j].target)!==JSON.stringify(v.target);
        u.sameTargetOtherRoute+=r.bind&&alt.bind&&differs;
        u.sameEndpointOtherRoute+=r.reached&&alt.reached&&differs;
      }
      hist[v.actions.length]=(hist[v.actions.length]||0)+1;
      const m=t.actions?.length??-1;references[m]=(references[m]||0)+1;
    }
    return {n:ids.length,fixed,titles,byVerb,hist,references,controls};
  }
  return {all:panel(q.map((_,j)=>j)),main:panel(held),stress:panel(extra)};
}
module.exports={run};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
