'use strict';
const {norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {methods}=require('./nl_model.cjs');
const {strip,seal,parse}=require('./nl_strip.cjs');
function label(v){
  const s=String(v).trim().toLowerCase();
  check(s==='true'||s==='false','label');return Number(s==='true');
}
// Descriptive one-sided paired sign tail, by normalized sentence.
function signTail(w,l){
  const n=w+l;
  if(!n)return 1;
  const center=n>>1;
  let sum=1,tail=Number(center>=w);
  for(const d of [-1,1]){
    let v=1;
    for(let i=center+d;i>=0&&i<=n;i+=d){
      v*=d<0?(i+1)/(n-i):(n-i+1)/i;
      sum+=v;if(i>=w)tail+=v;
    }
  }
  return Number((tail/sum).toPrecision(8));
}
function score(q,items,y){
  const bins=new Map(),usage=Array(20).fill(0),tags={};
  let nonInvariant=0,oracle=0,mixed=0,mixedRows=0;
  for(const [i,t] of items.entries()){
    const key=norm(q[i].text);
    if(!bins.has(key))bins.set(key,[]);
    bins.get(key).push(i);
    nonInvariant+=!t.invariant;
    for(let j=0;j<20;j++)usage[j]+=t.u[j];
    const g=tags[t.tag]??={n:0,hits:Array(methods.length).fill(0)};
    g.n++;
    t.out.forEach((v,j)=>g.hits[j]+=v===y[i]);
  }
  const table={};
  for(const [j,m] of methods.entries()){
    const r={correct:0,change:0,win:0,loss:0,all:0,mixedCorrect:0,mixedAll:0,groupWin:0,groupLoss:0};
    for(const ids of bins.values()){
      let h=0,h0=0,positive=0;
      for(const i of ids){
        const v=items[i].out[j],a=items[i].out[0],ok=v===y[i],ref=a===y[i];
        h+=ok;h0+=ref;positive+=y[i];
        r.correct+=ok;r.change+=v!==a;r.win+=ref&&!ok;r.loss+=!ref&&ok;
      }
      const both=positive>0&&positive<ids.length;
      if(!j){
        oracle+=Math.max(positive,ids.length-positive);
        mixed+=both;mixedRows+=both?ids.length:0;
      }
      r.all+=h===ids.length;
      r.mixedCorrect+=both?h:0;r.mixedAll+=both&&h===ids.length;
      r.groupWin+=h0>h;r.groupLoss+=h0<h;
    }
    r.sign=signTail(r.groupWin,r.groupLoss);
    table[m]=r;
  }
  const clean=!nonInvariant&&!table.direct.change;
  const a=table.prior;
  const refs=['lex','zero','count','true','false'];
  const passed=clean&&mixed>0&&refs.every(m=>a.correct>table[m].correct)&&a.mixedAll>table.lex.mixedAll;
  const rejection=clean&&a.correct>table.noExclude.correct&&a.correct>table.noSide.correct;
  return {n:q.length,groups:bins.size,mixed,mixedRows,nonInvariant,oracle,usage,tags,table,refs,passed,rejection};
}
function run(raw,p,b,...files){
  const {q,meta}=strip(raw),receipt=seal(q,meta,p,...files);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  // First read of labels, after all private files and predictions are bound.
  const y=parse(raw).map(t=>label(t.label)),items=JSON.parse(p).items;
  const view=score(q,items,y),clean=receipt.previous.every(v=>!v.exact&&!v.masked);
  return {receipt,view,clean,passed:clean&&view.passed,rejection:clean&&view.rejection};
}
module.exports={run,score,signTail,label};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
