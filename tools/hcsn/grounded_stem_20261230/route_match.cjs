#!/usr/bin/env node
'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
function source(name,expected) {
  const text=readFileSync(join(__dirname,name),'utf8');
  if(createHash('sha256').update(text).digest('hex')!==expected)throw Error(name+' digest');
  return text.slice(text.indexOf('\n'));
}
const upstream=source('route_joint.cjs','93f63a95556ad8039dfed13e6c7033a5465dea651dcbc3781a5e2954ce5f6b36');
const {loadInputs,check,solve,lower,witness,masses}=Function('require','module','__dirname',upstream+
  '\nreturn Object.freeze({loadInputs,check,solve,lower,witness,masses});'
)(require,Object.freeze({}),__dirname);

const PROTOCOL='d5f5b91bf5faab2705c4bfe74a06e51411be529f';
function matched(rows,prior,reach) {
  const Q=rows.map(r=>masses(r.observations));
  const extra=Q[0].map((_,j)=>{
    let s=0;
    for(let i=0;i<Q.length;i+=2)s+=Q[i][j]*Q[i][j]+Q[i+1][j]*Q[i+1][j];
    return Math.sqrt(Math.max(s/Q.length,1e-12));
  });
  check(extra.every((v,j)=>v===extra[j^1]));
  check(Q.every((q,i)=>q.every((v,j)=>v===Q[i^1][j^1])));
  const names=['hcsn','ewma'], p=reach.probes;
  for(const name of ['constraint_signs','constraint_row_indices'])
    check(p.hcsn[name].every((v,i)=>v===p.ewma[name][i]));
  const envelope=p.hcsn.required_margins.map((v,i)=>Math.max(v,p.ewma.required_margins[i]));
  const pooled=p.hcsn.rms.map((v,i)=>Math.max(v,p.ewma.rms[i]));
  const report={schema:'hepta.r3.matched.v1',protocol:PROTOCOL,
    observations:rows.length*64,component_updates:rows.length*64*12,lp_calls:0,probes:{},comparisons:{}};
  function candidate(rep,source,pricing) {
    const plan=p[rep], base=source==='native'?rep:source==='H'?'hcsn':source==='E'?'ewma':null;
    const old=base?prior[base]:Array(24).fill(0);
    const w=[...old,...Array.from({length:24},(_,j)=>source==='Q'?(j%2===0?1:-1):0)];
    check(w.every(x=>2*Math.fround(x/2)===x));
    const mu=source==='native'?plan.required_margins:envelope;
    const probe={...plan,required_margins:mu};
    const scale=[...(pricing==='max'?pooled:plan.rms),...extra];
    const H=rows.map((r,i)=>[...r.features[rep],...Q[i]]);
    check(H.every((h,i)=>h.slice(0,24).every((v,j)=>v===-H[i^1][j])));
    const A=probe.constraint_row_indices.map((id,k)=>H[id].map(t=>t*probe.constraint_signs[k]));
    const rhs=A.map((a,i)=>1.001*mu[i]-a.reduce((s,x,j)=>s+x*w[j],0));
    const odd=A.map(a=>[...a.slice(0,24),...Array.from({length:12},(_,j)=>a[24+2*j]-a[25+2*j])]);
    const reducedPrice=[...scale.slice(0,24),...extra.filter((_,j)=>j%2===0).map(v=>2*v)];
    report.lp_calls++;
    const {it,dual,edit}=solve(odd,rhs,reducedPrice);
    const raw=[...edit.slice(0,24),...edit.slice(24).flatMap(v=>[v,-v])];
    const W=w.map((v,j)=>Math.fround((v+raw[j])/2));
    const lambda=dual.map((v,j)=>(v+dual[j^1])/2);
    const lo=lower(A,mu,w,scale,lambda),hi=witness(H,rows,probe,W,w,scale);
    // Keep the original dynamic signs for every ablation, including zero/Q.
    hi.moved=H.reduce((n,h,i)=>n+Number(rows[i].kind!=='static'&&
      (h.reduce((s,x,j)=>s+x*W[j],0)>0)!==(h[0]>0)),0);
    check(!(hi.in_budget&&lo.excludes4));
    return {...lo,...hi,iterations:it,positive_f32:W.flatMap((x,j)=>x?[[j,x]]:[]),
            dual:lambda.flatMap((x,j)=>x?[[j,x]]:[])};
  }
  for(const price of ['own','max'])for(const source of ['native','zero','H','E','Q']) {
    if(price==='max'&&source==='native')continue;
    const group=report.probes[price+'/'+source]={};
    for(const rep of names) {
      const n=report.lp_calls;
      try {group[rep]=candidate(rep,source,price)}
      catch(error) {
        if(report.lp_calls===n)throw error;
        group[rep]={failure:String(error)};
      }
    }
  }
  function compare(H,E) {
    if(H.failure||E.failure)return 'failed';
    if(H.passed===354&&H.cost_upper_e12<E.lower_e12)return 'H';
    if(E.passed===354&&E.cost_upper_e12<H.lower_e12)return 'E';
    return 'unseparated';
  }
  for(const [k,v] of Object.entries(report.probes))
    report.comparisons[k]=compare(v.hcsn,v.ewma);
  for(const p of ['own','max']) {
    const h=report.probes[p+'/H'], e=report.probes[p+'/E'];
    report.comparisons[p+'/H-E']=compare(h.hcsn,e.ewma);
    report.comparisons[p+'/E-H']=compare(e.hcsn,h.ewma);
  }
  check(report.lp_calls===18);
  return report;
}
if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  process.stdout.write(JSON.stringify(matched(...loadInputs(root)))+'\n');
}
