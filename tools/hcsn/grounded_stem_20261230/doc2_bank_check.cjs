'use strict';
const a=require('node:assert/strict'),counts=require('./doc2_expand.cjs')();
const {predict,run}=require('./doc2_score.cjs'),p=require('./doc2_bank.json');
const r=run(counts,true),baseline=require('./doc2_scores.json'),tv=require('./doc2_tv.json');
a.equal(p.parent,require('./star_isolated.json').manifest.pin);
a.deepEqual(p.source,r.predictions.source);
for(const [i,z] of p.rounds.entries()){
  const f=predict(counts.train.slice(0,i+2).concat(Array.from({length:7-i},()=>({full:Array.from({length:64},()=>[0,0,0])}))));
  // Inserting zero feedback windows does not preserve preference decay. Compare real picks directly.
  a.deepEqual(z.picks,r.trace[i].picks);
  for(const k of ['fixed8','transfer','carry'])a.deepEqual(f.predictions[k],z[k]);
  const s=counts.train.slice(0,i+2).map(w=>w.full).reduce((a,b)=>a.map((u,j)=>u.map((x,k)=>x+b[j][k])));
  const t=require('./star_score.cjs').experts(s);
  for(const [j,v] of z.adaptive.entries()){
    a.deepEqual(v,t[z.picks[j>>3]][j].map(Number));
  }
}
for(const k of ['carry','transfer','adaptive','fixed8'])a.deepEqual(p.rounds.at(-1)[k],r.predictions[k]);
delete r.predictions;a.deepEqual(r,baseline);
a.equal(p.validation_read,0);a.equal(p.undone,17);a.equal(p.steps.length,17);
a.equal(p.terminal,p.steps[15].pin);a.equal(p.fixed,p.steps[16].pin);a.equal(p.digits.length,1216);
a.equal(tv.controls,2025);
for(const [name,v] of Object.entries(tv.held)){
   const b=baseline.partitions[name]||baseline.partitions['domain_'+name];
   a.equal(v.within,v.variation[2]<=tv.training.radius[2]);
   for(const [group,vals] of Object.entries(v.checks)){
       const [l,k]=group.split('-');
       for(let h=0;h<2;h++){
           const x=(b.scores.full[l][h][1]-b.scores.full[k][h][1])/b.full;
           a(Math.abs(x-vals[h][2])<2e-15);
           const w=tv.training.tests[group][h];
           if(v.variation[2]<w.cross[2])a(Math.sign(x)===Math.sign(w.mean[2]));
       }
   }
}
console.log(JSON.stringify({writes:p.steps.reduce((s,v)=>s+v.writes,0),versions:p.steps.length,pairs:p.rounds.length*64*4,controlled:tv.controls,inside:Object.values(tv.held).filter(v=>v.within).length}));
