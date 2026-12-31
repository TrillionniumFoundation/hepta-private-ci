'use strict';
const {L,run,propose}=require('./meta_choice.cjs');
const assert=require('node:assert/strict');
function evaluate(data){
  const scored={};
  for(const [mode,v] of Object.entries(data.modes)){
    const [base,f,a,b,c,tail,dev,test]=v;
    const r=run(base.full,f.full,[a,b,c]);
    const feedback=L.merge(c.full,tail.full,2);
    const states=Object.fromEntries(Object.keys(r.counts).map(k=>[k,base.full]));
    for(let i=0;i<3;i++){
      for(const k in states){
        const log=r.rounds[i];
        const next=propose(states[k],v[i+1].full,log.prior,k);
        if(k==='meta')assert.deepEqual(next.q,log.q);
        states[k]=next.next;
      }
    }
    const final=Object.fromEntries(Object.entries(states).map(([k,x])=>[k,propose(x,feedback,r.rounds[2].after,k)]));
    const result={};
    for(const [key,window] of Object.entries({dev,test})){
      result[key]={};
      for(const t of ['full','distinct']){
        result[key][t]=Object.fromEntries(Object.entries(final).map(([k,row])=>[k,L.measure(row.q,window[t])]));
      }
    }
    scored[mode]={touched:r.totalMeta,switched:r.switched,passing:r.passed,result,pick:final.meta.pick};
  }
  const wins=(q,p)=>q.every((e,i)=>e.nll<p[i].nll&&e.brier<p[i].brier&&e.ece<=p[i].ece);
  const passed=['dev','test'].every(z=>['full','distinct'].every(t=>{
    const values=scored.ja.result[z][t];
    return [values.hold,values.carry,scored.english.result[z][t].meta,scored.position.result[z][t].meta]
       .every(prev=>wins(values.meta,prev));
  }));
  return {scored,passed};
}
module.exports=evaluate;
if(require.main===module)console.log(JSON.stringify(evaluate(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));
