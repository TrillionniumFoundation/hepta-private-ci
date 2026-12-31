'use strict';
const {norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse}=require('./nl_strip.cjs');
const {label,signTail}=require('./nl_score.cjs');
const {strip,seal,separate}=require('./nx_blind.cjs');
const {panel}=require('./na_score.cjs');
const {margin}=require('./na_edit.cjs');
function view(rows,methods){
  const v=panel(rows,methods);
  for(let j=6;j<methods.length;j++){
    const m=margin(rows,2,j);
    v.comparisons[methods[j]]={...m,sign:signTail(m.groupWin,m.groupLoss),
      changed:rows.filter(t=>t.v[2]!==t.v[j]).length};
  }
  const p=v.comparisons.shift;
  v.identifiableByLaws=p.changed===0?null:false;
  v.grounding=p.worst>0&&p.groupWin>p.groupLoss;
  return v;
}
function run(raw,p,b,fit,N,T,...files){
  const {q,meta}=strip(raw),receipt=seal(q,meta,p,fit,N,T,...files);
  check(JSON.stringify(receipt)+'\n'===b,'unsealed');
  const {main,extra}=separate(q,N,T),{items,methods}=JSON.parse(p);
  // Original hidden labels are first accessed only after the commitment matches.
  const rows=parse(raw).map((t,i)=>({y:label(t.label),key:norm(q[i].text),v:items[i].out,kind:items[i].kind}));
  const all=view(rows,methods),held=view(main.map(i=>rows[i]),methods),stress=view(extra.map(i=>rows[i]),methods);
  const clean=receipt.previous.every(t=>!t.exact&&!t.masked)&&items.every(t=>t.invariant);
  return {receipt,all,held,stress,clean,passed:clean&&held.passed&&held.grounding};
}
module.exports={view,run};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(run(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
