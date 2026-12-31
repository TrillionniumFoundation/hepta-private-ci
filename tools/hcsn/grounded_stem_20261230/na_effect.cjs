'use strict';
// Secondary diagnostics. All scores refer to the original sealed six forecasts.
const {sha,norm,digest}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {domain}=require('./nl_model.cjs');
const {parse}=require('./nl_strip.cjs');
const {label}=require('./nl_score.cjs');
const {strip,separate}=require('./na_blind.cjs');
const {panel}=require('./na_score.cjs');
const {alternatives}=require('./na_model.cjs');
const receipt=require('./na_seal.json');
function audit(T,U,N){
  check(sha(T)===receipt.meta.sha256&&sha(U)===receipt.prediction,'pins');
  const {q}=strip(T),{indices}=separate(q,N);
  check(digest(indices)===receipt.separate.mask,'panel');
  const {items,methods}=JSON.parse(U),y=parse(T).map(t=>label(t.label));
  const rows=items.map((t,i)=>({key:norm(q[i].text),kind:t.kind,y:y[i],v:t.out}));
  const keep=new Set(indices),removed=panel(rows.filter((_,i)=>!keep.has(i)),methods);
  const seen=new Map(),changes=[0,0,0,0];
  let conflicts=0;
  for(const i of indices){
    const {key,kind,v,y}=rows[i];
    const x=alternatives(q[i]).v;
    check(v[0]===x[0]&&v[1]===x[4]&&v[2]===x[7],'stages');
    check(x[7]===x[5]+x[6]-x[4],'scope disjointness');
    check(v[1]===v[2]||kind!==0,'locality');
    changes[2*Number(v[0]!==v[1])+Number(v[1]!==v[2])]++;
    const id=digest([key,domain(q[i]).map(g=>JSON.stringify(g.map(o=>JSON.stringify(o)).sort())).sort()]);
    if(!seen.has(id))seen.set(id,i);
    else conflicts+=rows[seen.get(id)].y!==y;
  }
  const unique=panel([...seen.values()].map(i=>rows[i]),methods);
  const byKind=[0,1,2].map(k=>{
    const r=panel(indices.map(i=>rows[i]).filter(t=>t.kind===k),methods);
    return {n:r.n,groups:r.groups,first:r.comparisons.first,second:r.comparisons.second};
  });
  return {changes,byKind,conflicts,unique,removed};
}
module.exports={audit};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(audit(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
