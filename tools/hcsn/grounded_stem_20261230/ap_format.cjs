'use strict';
// Explanatory ablation on the opened panel, with no updates.
const {observe,vote,check}=require('./ap_form.cjs');
const {split}=require('./sv_form.cjs');
const {models}=require('./ap_fit.json');
const {run,label,hit}=require('./ap_score.cjs');
const {lines,strip}=require('./ap_strip.cjs');
const precision=/\b\d+(?=\s*decimal\s+places?\b)/gi;
function adapt(s,fn){
  const [b,q]=split(s);
  return b+' '+q.replace(precision,fn);
}
const blank=()=>'';
const flip=n=>String(Number(n)%6+1);
function main(gsm,sv,raw,p,seal){
  const primary=run(gsm,sv,raw,p,seal);
  const {q}=strip(raw),ys=lines(raw).map(label),tr=JSON.parse(p).items;
  const stats={};
  for(const [i,s] of q.entries()){
    const y=ys[i],test=v=>hit(v,y);
    const g=stats[y.d]??={n:0,marks:0,agree:0,raw:0,blank:0,blankInit:0,noQuery:0,
      blankReachable:0,changed:0,win:0,loss:0,perturbed:0,postPerturbed:0,postVsNoQuery:0};
    g.n++;
    const markers=split(s)[1].match(precision)||[];
    g.marks+=markers.length>0;g.agree+=markers.length===1&&Number(markers[0])===y.d;
    const x=observe(adapt(s,blank)),orig=tr[i].out[4],next=vote(x,models.target),no=tr[i].out[6];
    const counter=adapt(s,flip);
    const before=vote(observe(counter),models.target),after=vote(observe(adapt(counter,blank)),models.target);
    g.raw+=test(orig);g.blank+=test(next);g.noQuery+=test(no);
    g.blankInit+=test(vote(x,models.init));
    g.blankReachable+=!!x&&x.values.some(test);
    g.changed+=orig!==next;g.win+=test(next)&&!test(orig);g.loss+=!test(next)&&test(orig);
    g.perturbed+=orig!==before;g.postPerturbed+=next!==after;g.postVsNoQuery+=next!==no;
  }
  const total=k=>Object.values(stats).reduce((s,g)=>s+g[k],0);
  check(total('raw')===primary.all.target.correct&&total('noQuery')===primary.all.noQuery.correct,'bind');
  check(total('changed')>=total('win')+total('loss')&&total('blank')-total('raw')===total('win')-total('loss'),'pairs');
  return {prediction:primary.receipt.prediction,stats,
    totals:Object.fromEntries(Object.keys(Object.values(stats)[0]).map(k=>[k,total(k)]))};
}
module.exports={main,adapt};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
