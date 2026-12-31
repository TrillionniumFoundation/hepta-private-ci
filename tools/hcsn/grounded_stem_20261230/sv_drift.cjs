'use strict';
// Private analysis after the pre-registered test. No checkpoint selection.
const {check,init,plan,vote,split}=require('./sv_form.cjs');
const {run}=require('./sv_score.cjs');
const {strip}=require('./sv_strip.cjs');
const {digest}=require('./gsm_edit.cjs');
const fit=require('./sv_fit.json');
function pairs(cases,before,after){
  let hit=0,win=0,loss=0,changed=0;
  for(const [p,y] of cases){
    const a=vote(p,before),b=vote(p,after);
    hit+=b===y;win+=b===y&&a!==y;loss+=a===y&&b!==y;changed+=a!==b;
  }
  return {hit,win,loss,changed};
}
function bins(cases,before,after){
  const by=Array.from({length:64},()=>[]);
  for(const e of cases){
    const [p]=e;if(p)by[16*(p.row-4)+p.col].push(e);
  }
  return by.map(g=>pairs(g,before,after));
}
function main(train,raw,p,commitment){
  const primary=run(train,raw,p,commitment);
  const cases=train.trimEnd().split('\n').map(l=>{
    const {question,answer}=JSON.parse(l);
    return [plan(...split(question)),Number(answer.split('####').at(-1).replace(/,/g,''))];
  });
  const y=JSON.parse(raw).map(r=>Number(r.Answer));
  const held=strip(raw).q.map((item,j)=>[plan(...item),y[j]]);
  const to=fit.stream;
  const src=bins(cases,init,to),dst=bins(held,init,to);
  const cross=Array.from({length:3},()=>Array(3).fill(0)),byArity={};
  const sign=g=>1+Math.sign(g.win-g.loss);
  let written=0,exposed=0,blocked=0,stayed=0,changed=0;
  const w=init.map(r=>r.slice()),curve=[];
  for(const [j,b] of fit.batches.entries()){
    let all=0;
    for(const e of fit.changes.filter(t=>t.batch===j)){
      check(w[e.row][e.col]===e.from,'old');w[e.row][e.col]=e.to;all+=e.all;
    }
    check(digest(w)===b.post,'checkpoint');
    const prev=curve.at(-1),a=pairs(cases,init,w),h=pairs(held,init,w);
    if(prev)check(pairs(cases.slice(0,b.hi),init,w).hit-prev.nextHit===all,'history');
    const nextHit=pairs(cases.slice(0,fit.batches[j+1]?.hi??b.hi),init,w).hit;
    curve.push({after:b.hi,writes:b.modified,historicalGain:all,fullTrain:a.hit,held:h.hit,nextHit});
  }
  for(const b of curve)delete b.nextHit;
  for(const [i,a] of src.entries()){
    const r=4+Math.floor(i/16),s=i%16;
    if(init[r][s]===to[r][s])continue;
    written++;cross[sign(a)][sign(dst[i])]++;
  }
  for(const [x,y0] of held){
    if(!x)continue;
    const {row:r,col:s}=x,k=to[r][s],j=init[r][s];
    if(k===j)continue;
    exposed++;
    const d=byArity[r-2]??={exposed:0,blocked:0,same:0,changed:0,win:0,loss:0};
    d.exposed++;
    if(x.values[k]===null){blocked++;d.blocked++;continue}
    const a=vote(x,init),b=vote(x,to);
    if(a===b){stayed++;d.same++;continue}
    d.changed++;changed++;d.win+=b===y0;d.loss+=a===y0;
  }
  const target=pairs(held,init,w),source=pairs(cases,init,w);
  check(curve[0].held===primary.res.base.correct&&target.hit===primary.res.stream.correct&&
    target.win===primary.compare.base.win&&target.loss===primary.compare.base.loss&&
    changed===target.changed&&exposed===blocked+stayed+changed,'bind');
  return {prediction:primary.receipt.prediction,source,target,written,cross,exposed,blocked,stayed,changed,
    byArity,curve};
}
module.exports={main};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(p=>fs.readFileSync(p,'utf8'))))+'\n');
}
