#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const source=readFileSync(join(__dirname,'route_belief.cjs'),'utf8');
if(createHash('sha256').update(source).digest('hex')!==
    'd83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a')
  throw Error('solver digest');
const {loadInputs,check,problem,solve,lower,witness}=Function('require','module',
  source.slice(source.indexOf('\n'))+
  '\nreturn Object.freeze({loadInputs,check,problem,solve,lower,witness});'
)(require,Object.freeze({}));
function masses(xs) {
  const models=[.6,.75,.9].flatMap(p=>[0,.02,.1,.3].map(h=>({p,h,a:1/24,b:1/24})));
  for(const x of xs) {
    let total=0;
    for(const t of models) {
      const {a,b,p,h}=t;
      t.a=((1-h)*a+h*b)*(x==='+'?p:1-p);
      t.b=((1-h)*b+h*a)*(x==='-'?p:1-p);
      total+=t.a+t.b;
    }
    for(const t of models) { t.a/=total; t.b/=total }
  }
  return models.flatMap(t=>[t.a,t.b]);
}
function evaluate(rows,priors,reach) {
  const report={schema:'hepta.r3.joint.v1',protocol:'99a10f0015a2d9bf08f06a349f2050926156cae6',
    rows:rows.length,observations:0,component_updates:0,lp_calls:0,
    solver_dimension:36,readout_dimension:48,posterior_total_error:0,observer_error:0,
    rms_order:'sum adjacent mirror-pair squares first, then accumulate in TRAIN order',
    probes:{}};
  check(rows.length===384&&rows.every(t=>t.split==='train'&&t.observations.length===64));
  const Q=rows.map((r,i)=>{
    const q=masses(r.observations);
    report.observations+=r.observations.length;
    report.component_updates+=12*r.observations.length;
    let observer=0;
    for(let j=0;j<24;j+=2)observer+=q[j]-q[j+1];
    report.posterior_total_error=Math.max(report.posterior_total_error,
      Math.abs(q.reduce((s,v)=>s+v,0)-1));
    report.observer_error=Math.max(report.observer_error,Math.abs(observer-r.scores.unknown_bayes));
    check(q.every(v=>Number.isFinite(v)&&v>=0));
    return q;
  });
  check(report.observer_error<1e-12&&report.posterior_total_error<1e-12);
  for(let i=0;i<rows.length;i++)
    check(rows[i].seed===rows[i^1].seed && rows[i].mirror===-rows[i^1].mirror &&
          Q[i].every((v,j)=>v===Q[i^1][j^1]),'observation mirror');
  const extra=Q[0].map((_,j)=>{
    // Price each column independently. Group adjacent mirror pairs so bitwise
    // equality of exchanged lanes survives binary64 summation.
    let ss=0;
    for(let i=0;i<Q.length;i+=2) ss+=Q[i][j]**2+Q[i+1][j]**2;
    return Math.sqrt(Math.max(ss/Q.length,1e-12));
  });
  check(extra.every((x,j)=>x===extra[j^1]),'scale mirror');
  report.posterior_rms=extra;
  for(const rep of ['hcsn','ewma']) {
    const probe=reach.probes[rep],ids=probe.constraint_row_indices;
    const H=rows.map((r,i)=>[...r.features[rep],...Q[i]]);
    check(H.every((h,i)=>h.slice(0,24).every((v,j)=>v===-H[i^1][j])));
    check(ids.length===354&&ids.every((v,i)=>ids[i^1]===(v^1) &&
      probe.constraint_signs[i]===-probe.constraint_signs[i^1] &&
      probe.required_margins[i]===probe.required_margins[i^1]));
    const scale=[...probe.rms,...extra];
    const {A,mu,w,rhs}=problem(rows,rep,H,scale,priors[rep],probe);
    const reduced=A.map(a=>[...a.slice(0,24),
      ...Array.from({length:12},(_,j)=>a[24+2*j]-a[25+2*j])]);
    const price=[...probe.rms,...extra.filter((_,j)=>j%2===0).map(x=>2*x)];
    report.lp_calls++;
    const {dual,edit,it}=solve(reduced,rhs,price);
    const update=[...edit.slice(0,24),...edit.slice(24).flatMap(x=>[x,-x])];
    const W=w.map((v,j)=>Math.fround((v+update[j])/2));
    const lambda=dual.map((v,i)=>(v+dual[i^1])/2);
    const bound=lower(A,mu,w,scale,lambda);
    const field=witness(H,rows,probe,W,w,scale);
    check(!(bound.excludes4&&field.in_budget),'inconsistent');
    report.probes[rep]={verdict:field.in_budget?'feasible':bound.excludes4?'excluded':'unresolved',
      ...bound,...field,iterations:it,
      positive_f32:W.flatMap((v,j)=>v?[[j,v]]:[]),
      dual:lambda.flatMap((v,j)=>v?[[j,v]]:[])};
  }
  return report;
}
if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  process.stdout.write(JSON.stringify(evaluate(...loadInputs(root)))+'\n');
}
