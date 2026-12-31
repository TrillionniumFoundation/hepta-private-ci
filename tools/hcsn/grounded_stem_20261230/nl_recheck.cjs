'use strict';
// Post-score sensitivities. No projection or forecast is changed.
const {sha,digest,norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {strip,parse}=require('./nl_strip.cjs');
const {score,label}=require('./nl_score.cjs');
const receipt=require('./nl_seal.json');
function audit(raw,p){
  check(sha(raw)===receipt.meta.sha256&&sha(p)===receipt.prediction,'pins');
  const {q}=strip(raw),y=parse(raw).map(o=>label(o.label)),{items}=JSON.parse(p);
  const seen=new Map(),dup={dropped:0,conflict:0};
  for(const [i,t] of q.entries()){
    const boxes=t.boxes.map(g=>JSON.stringify(g.map(x=>JSON.stringify(x)).sort())).sort();
    const k=digest([norm(t.text),boxes]);
    if(!seen.has(k))seen.set(k,i);
    else{dup.dropped++;dup.conflict+=y[i]!==y[seen.get(k)]}
  }
  const keep=[...seen.values()];
  check(keep.length===receipt.uniquePaired,'dedup');
  const data=score(...[q,items,y].map(a=>keep.map(i=>a[i])));
  const bounds={};
  for(const j of [1,3,4,7,8,9,10]){
    const deltas=new Map();
    for(const [i,t] of items.entries()){
      const k=norm(q[i].text);
      const margin=Number(t.out[0]===y[i])-Number(t.out[j]===y[i]);
      deltas.set(k,(deltas.get(k)||0)+margin);
    }
    const v=[...deltas.values()],sum=v.reduce((s,x)=>s+x,0);
    bounds[receipt.methods[j]]={minAfterDrop:sum-Math.max(...v),maxAfterDrop:sum-Math.min(...v)};
  }
  const indices=['prior','lex','count','zero','noExclude','noSide'];
  return {dup,n:keep.length,passed:data.passed,rejection:data.rejection,oracle:data.oracle,
          unique:Object.fromEntries(indices.map(k=>[k,data.table[k].correct])),bounds};
}
module.exports={audit};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(audit(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
