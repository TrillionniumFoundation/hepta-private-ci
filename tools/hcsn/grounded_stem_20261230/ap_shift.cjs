'use strict';
// Post-hoc exposure and feasibility only. No settings returned.
const {check,observe,vote,exact}=require('./ap_form.cjs');
const {loadSources}=require('./ap_edit.cjs');
const {lines,strip}=require('./ap_strip.cjs');
const {run,label,hit}=require('./ap_score.cjs');
const {models,changes,stats}=require('./ap_fit.json');
function study(pairs,score=hit){
  const rows=changes.map(e=>({r:e.row,s:e.col,touched:0,fixed:0,changed:0,win:0,loss:0}));
  const split={locked:{n:0,correct:0},free:{n:0,correct:0}};
  let failed=0;
  for(const [q,y] of pairs){
    const x=observe(q);
    if(!x){failed++;continue}
    const a=vote(x,models.init),b=vote(x,models.target),locked=x.locks.some(Boolean);
    const g=locked?split.locked:split.free;
    g.n++;g.correct+=score(b,y);
    const m=rows.find(e=>e.r===x.row&&e.s===x.col);
    if(!m){check(a===b,'nonlocal');continue}
    m.touched++;m.fixed+=locked;m.changed+=a!==b;
    m.win+=score(b,y)&&!score(a,y);
    m.loss+=score(a,y)&&!score(b,y);
  }
  const total=k=>rows.reduce((v,r)=>v+r[k],0);
  return {n:pairs.length,failed,rows,split,touched:total('touched'),changed:total('changed'),
    win:total('win'),loss:total('loss')};
}
function main(gsm,sv,raw,p,seal){
  const primary=run(gsm,sv,raw,p,seal);
  const sources=loadSources(gsm,sv).map((data,j)=>{
    const g=study(data,exact),r=stats[j].summary.target;
    check(g.win===r.win&&g.loss===r.loss&&g.changed===r.changed&&
      g.split.locked.correct+g.split.free.correct===r.correct,'trained source');
    return g;
  });
  const {q}=strip(raw);
  const panel=study(lines(raw).map((s,i)=>[q[i],label(s)]));
  const {all,capacity,reachable,parsed}=primary;
  check(panel.changed===all.init.change&&panel.win===all.init.win&&panel.loss===all.init.loss&&
    panel.split.locked.correct+panel.split.free.correct===all.target.correct,'binding');
  const need=primary.primary.map(m=>({against:m,required:Math.max(1+all[m].correct,parsed-all[m].wrong)}));
  const required=Math.max(...need.map(o=>o.required));
  return {prediction:primary.receipt.prediction,sources,panel,need,required,
    editUpper:all.init.correct+panel.changed,capacity,reachable};
}
module.exports={study,main};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
