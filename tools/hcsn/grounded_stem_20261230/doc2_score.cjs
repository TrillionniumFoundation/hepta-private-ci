'use strict';
const a=require('node:assert/strict'),{experts,collapse,tune}=require('./star_score.cjs');
const Q=4294967296n;
const sum=(t,v)=>t.map((r,i)=>r.map((m,j)=>m+v[i][j]));
const zero=()=>Array.from({length:64},()=>[0,0,0]);
const num=t=>t.map(row=>row.map(Number));
const raw=require('./star_vectors.json').full;
function predict(history){
  a.equal(history.length,9);
  const t=history.map(w=>w.full);t.forEach(collapse);
  const held=experts(t[0]);
  let weights=Array.from({length:8},()=>[0,0,0,0]),state=t[0],trace=[];
  for(let i=1;i<=8;i++){
    state=sum(state,t[i]);
    const candidates=experts(state),picks=weights.map(r=>r.indexOf(Math.max(...r)));
    const adaptive=candidates[0].map((_,i)=>candidates[picks[i>>3]][i]);
    trace.push({picks,weights});
    if(i===8){
      const prior=(J,m)=>J.map((row,j)=>row.map((q,h)=>{
        const n=state[j][0],x=state[j][h+1];
        return Number((BigInt(m)*BigInt(q)+Q*BigInt(x))/(BigInt(n)+BigInt(m)));
      }));
      const predictions={source:raw.adaptive,source8:raw.fixed8,sourceParent:raw.carry,source24:raw.fixed24,
         hold:num(held[3]),carry:num(candidates[3]),fixed24:num(candidates[0]),fixed8:num(candidates[1]),
         adaptive:num(adaptive),transfer:prior(raw.adaptive,24),transfer8:prior(raw.fixed8,24),
         transferParent:prior(raw.carry,24)};
      return {predictions,trace};
    }
    weights=tune(candidates,weights,t[i+1]);
  }
}
const n=t=>t.reduce((v,r)=>v+r[0],0);
function measure(q,t){
  collapse(t);
  return [1,2].map(h=>{
    const bins=Array(10).fill(0n);let cost=0n,miss=0,nll=0;
    for(let i=0;i<64;i++){
      a(q[i][0]<Number(Q)&&q[i][0]>=q[i][1]&&q[i][1]>0);
      const v=BigInt(q[i][h-1]),p=Number(v)/Number(Q);
      const m=t[i][0],x=t[i][h];
      bins[Number(10n*v/Q)]+=v*BigInt(m)-Q*BigInt(x);
      cost+=BigInt(m-x)*v*v+BigInt(x)*(Q-v)**2n;
      miss+=v*2n>=Q?m-x:x;
      nll-=x*Math.log(p)+(m-x)*Math.log1p(-p);
    }
    const e=bins.reduce((a,b)=>a+(b<0n?-b:b),0n);
    return [+nll.toFixed(9),Number(cost)/Number(Q*Q),Number(e)/Number(Q),miss];
  });
}
const targets={source:['sourceParent','source8'],adaptive:['hold','carry','fixed8'],
               transfer:['source','carry','fixed8','adaptive','transfer8']};
function pass(q,a){
  return q.every(([l,b,e,m],h)=>l<a[h][0]&&b<a[h][1]&&e<=a[h][2]&&m<=a[h][3]);
}
function panel(pred,docs){
  const report={docs:docs.length,dialogs:docs.reduce((a,r)=>a+r.n,0),scores:{}};
  for(const k of ['full','unique']){
    const t=docs.reduce((a,r)=>sum(a,r[k]),zero());
    report[k]=n(t);
    if(!report[k])continue;
    const rows=report.scores[k]={};
    for(const [key,p] of Object.entries(pred))rows[key]=measure(p,t);
  }
  report.passed={};
  for(const [name,others] of Object.entries(targets)){
    report.passed[name]=Boolean(report.full&&report.unique&&Object.values(report.scores).every(s=>
      others.every(o=>pass(s[name],s[o]))));
  }
  return report;
}
function run(data,details=false){
  const {trace,predictions}=predict(data.train);
  const docs=data.documents;
  const main=docs.filter(v=>v.domain!=='dmv');
  const groups={primary:main,unseen:main.filter(r=>!r.seen),overlap:main.filter(r=>r.seen),all:docs};
  for(const domain of [...new Set(docs.map(r=>r.domain))].sort())groups['domain_'+domain]=docs.filter(r=>r.domain===domain);
  const partitions=Object.fromEntries(Object.entries(groups).map(([k,v])=>[k,panel(predictions,v)]));
  const joint=Object.fromEntries(Object.keys(targets).map(k=>[k,['primary','unseen',...Object.keys(partitions)
    .filter(x=>x.startsWith('domain_')&&x!=='domain_dmv')].every(p=>partitions[p].passed[k])]));
  a.deepEqual(data.counts,[3474,661]);a.equal(partitions.all.dialogs,661);
  return {joint,partitions,trace,...(details?{predictions}:{})};
}
module.exports={predict,measure,run};
if(require.main===module)console.log(JSON.stringify(run(JSON.parse(require('node:fs').readFileSync(process.argv[2])))));
