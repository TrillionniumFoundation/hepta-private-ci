'use strict';
// Export only multiplicities of group counts, without item IDs, sentence keys or votes.
const {sha,norm}=require('./gsm_edit.cjs');
const {check}=require('./sv_form.cjs');
const {parse,strip}=require('./nl_strip.cjs');
const {label}=require('./nl_score.cjs');
const {partition}=require('./na_edit.cjs');
const {alternatives}=require('./na_model.cjs');
const {meta}=require('./nl_seal.json');
function aggregate(rows,old,id){
  const groups=new Map();
  for(const {key,hit} of rows){
    if(!groups.has(key))groups.set(key,[0,0,0,0]);
    const g=groups.get(key);
    g[0]++;g[1]+=hit[old];g[2]+=hit[id];g[3]+=hit[old]&&!hit[id];
  }
  const hist=new Map();
  for(const counts of groups.values()){
    const k=counts.join(',');
    hist.set(k,(hist.get(k)||0)+1);
  }
  return [...hist.keys()].sort().map(k=>[...k.split(',').map(Number),hist.get(k)]);
}
function feedback(N){
  check(sha(N)===meta.sha256,'old source');
  const {q}=strip(N),raw=parse(N);
  const bins={A:[],B:[]};
  for(const [i,t] of q.entries()){
    const batch=partition(t.text);
    if(batch==='V')continue;
    const v=alternatives(t).v;
    const y=label(raw[i].label);
    bins[batch].push({key:norm(t.text),hit:v.map(a=>a===y)});
  }
  function table(batch){
    return [0,4].map(old=>Array.from({length:8},(_,id)=>aggregate(bins[batch],old,id)));
  }
  return {A:table('A'),B:table('B')};
}
module.exports={feedback,aggregate};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(feedback(fs.readFileSync(process.argv[2],'utf8')))+'\n');
}
