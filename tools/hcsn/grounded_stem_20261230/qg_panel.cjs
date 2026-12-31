'use strict';
const {sha,pin,digest}=require('./gsm_edit.cjs');
const {strip:stripSV}=require('./sv_strip.cjs');
const {strip:stripAP,lines}=require('./ap_strip.cjs');
const {loadSources}=require('./ap_edit.cjs');
const {observe,vote,check,exact}=require('./ap_form.cjs');
const {models}=require('./ap_fit.json');
const {hit,label}=require('./ap_score.cjs');
const {compile,verify}=require('./qg_graph.cjs');
const {focus,validate,head}=require('./qg_focus.cjs');
const spec=require('./qg_weights.json');
const sSeal=require('./sv_seal.json'),pSeal=require('./ap_seal.json');
function questions(g,s,p){
  const a=stripSV(s),b=stripAP(p);
  check(sha(g)===pin&&a.meta.sha256===sSeal.meta.sha256&&b.meta.sha256===pSeal.meta.sha256,'source pins');
  return [g.trimEnd().split('\n').map(l=>JSON.parse(l).question),a.q.map(x=>x.join(' ')),b.q];
}
function traces(q,version){
  const items=q.map(rows=>rows.map(t=>{
    if(version===2){
      const x=focus(t);
      if(!x.error)validate(t,x);
      return x;
    }
    const z=compile(t);
    if(!z.error)verify(t,z);
    return z;
  }));
  return version===2?{spec:digest(spec),focus:digest(head),questions:digest(q),items}:
    {spec:digest(spec),questions:digest(q),items};
}
function grade(t,pairs,q,f){
  const rejected={},byOp={},byPort={};
  let accepted=0,win=0,loss=0,correct=0,baseline=0,sameSubset=0,terms=0,rates=0,marks=0,owners=0;
  for(const [i,g] of t.entries()){
    const ref=vote(observe(q[i]),models.target),ok=f(ref,pairs[i]);
    baseline+=ok;
    if(g.error){rejected[g.error]=(rejected[g.error]||0)+1;continue}
    const z=f(g.out,pairs[i]);
    accepted++;correct+=z;sameSubset+=ok;win+=z&&!ok;loss+=!z&&ok;
    const graph=g.g||g;
    terms+=graph.e.terms.length;rates+=graph.e.terms.some(a=>a.per);
    marks+=graph.e.marks.length>0;owners+=graph.e.terms.some(a=>a.owner>1);
    const edge=byPort[g.query?.k||1]??={n:0,correct:0};
    edge.n++;edge.correct+=z;
    for(const e of graph.steps)byOp[e.k]=(byOp[e.k]||0)+1;
  }
  check(accepted+Object.values(rejected).reduce((a,b)=>a+b,0)===t.length&&correct-sameSubset===win-loss,'count');
  return {n:t.length,accepted,correct,wrong:accepted-correct,rejected,byOp,byPort,terms,rates,marks,owners,
    baseline,sameSubset,win,loss,replace:baseline+win-loss};
}
function main(version,g,s,p,privateTrace=null){
  check(version===1||version===2,'version');
  const q=questions(g,s,p),t=traces(q,version),raw=JSON.stringify(t)+'\n';
  if(privateTrace===null)return raw;
  check(privateTrace===raw,'private trace');
  const sources=loadSources(g,s).map(data=>data.map(x=>x[1]));
  sources.push(lines(p).map(label));
  const stats=t.items.map((v,i)=>grade(v,sources[i],q[i],i===2?hit:exact));
  check(stats[0].baseline===232&&stats[1].baseline===293&&stats[2].baseline===153,'baseline');
  return JSON.stringify({prediction:sha(raw),spec:t.spec,stats})+'\n';
}
module.exports={main,traces};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(main(Number(process.argv[2]),...process.argv.slice(3).map(f=>fs.readFileSync(f,'utf8'))));
}
