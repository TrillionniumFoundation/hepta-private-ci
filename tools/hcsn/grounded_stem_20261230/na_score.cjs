'use strict';
const {norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse}=require('./nl_strip.cjs');
const {label,signTail}=require('./nl_score.cjs');
const {strip,seal,separate}=require('./na_blind.cjs');
const {margin}=require('./na_edit.cjs');
function panel(rows,methods){
  const groups=new Map();
  const kinds=[0,0,0];
  for(const r of rows){
    if(!groups.has(r.key))groups.set(r.key,[]);
    groups.get(r.key).push(r);
    kinds[r.kind]++;
  }
  const mixed=[...groups.values()].filter(g=>new Set(g.map(t=>t.y)).size===2);
  const summary={};
  for(const [id,m] of methods.entries()){
    const good=t=>t.v[id]===t.y;
    summary[m]={correct:rows.filter(good).length,
      all:[...groups.values()].filter(g=>g.every(good)).length,mixedAll:mixed.filter(g=>g.every(good)).length,
      correctByKind:kinds.map((_,k)=>rows.filter(t=>t.kind===k&&good(t)).length)};
  }
  const compare=(id,old)=>{
    const r=margin(rows,id,old);
    return {...r,sign:signTail(r.groupWin,r.groupLoss),
      changed:rows.filter(t=>t.v[id]!==t.v[old]).length};
  };
  const first=compare(1,0),second=compare(2,1);
  const comparisons={first,second,net:compare(2,0),vsJoint:compare(2,3),vsOriginalPrior:compare(2,4),vsAllHand:compare(2,5)};
  const passed=[first,second].every(m=>m.worst>0&&m.groupWin>m.groupLoss)&&comparisons.vsOriginalPrior.gain>0;
  return {n:rows.length,groups:groups.size,mixed:mixed.length,kinds,summary,comparisons,passed};
}
function run(raw,p,b,fit,N,...history){
  const {q,meta}=strip(raw),receipt=seal(q,meta,p,fit,N,...history);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  const {indices}=separate(q,N),f=JSON.parse(fit),items=JSON.parse(p).items;
  // First label field read, following a complete receipt match.
  const rows=parse(raw).map((t,i)=>({y:label(t.label),key:norm(q[i].text),v:items[i].out,kind:items[i].kind}));
  const all=panel(rows,f.methods),held=panel(indices.map(i=>rows[i]),f.methods);
  const clean=receipt.previous.every(t=>!t.exact&&!t.masked)&&items.every(t=>t.invariant);
  const kept=f.retain.cleaned===250&&f.retain.scores.every(h=>h===250);
  return {receipt,all,held,clean,kept,passed:clean&&kept&&held.passed};
}
module.exports={panel,run};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
