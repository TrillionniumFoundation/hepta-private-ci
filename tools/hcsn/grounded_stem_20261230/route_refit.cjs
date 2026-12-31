#!/usr/bin/env node
'use strict';
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
function frozen(name,digest) {
  const bytes=readFileSync(join(__dirname,name));
  if(createHash('sha256').update(bytes).digest('hex')!==digest)throw Error(name);
  return bytes.toString('utf8');
}
function modulePart(name,digest,keys) {
  const source=frozen(name,digest);
  return Function('require','module','__dirname',source.slice(source.indexOf('\n'))+
    '\nreturn Object.freeze({'+keys+'});')(require,Object.freeze({}),__dirname);
}
const {loadInputs,check,problem,solve,lower,witness}=modulePart('route_belief.cjs',
  'd83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a',
  'loadInputs,check,problem,solve,lower,witness');
const {masses}=modulePart('route_joint.cjs',
  '93f63a95556ad8039dfed13e6c7033a5465dea651dcbc3781a5e2954ce5f6b36','masses');
const field=JSON.parse(frozen('route_joint.json',
  'a52490d72f8604c8db96dc3b958248a0c82279d30fccba755007b1e8b27425bf'));
const priorCheck=JSON.parse(frozen('route_belief.json',
  'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a'));
const ids=[0,2,7],reps=['hcsn','ewma'];
function active(mask){return ids.filter((_,i)=>mask&(1<<i))}
function run(rows,priors,reach) {
  const report={schema:'hepta.hcsn.restricted.v1',protocol:'481e3cf3d0e9cfac5eb7e93e5eda8b3b2b5eabaf',
    order:ids,rows:rows.length,lp_calls:0,probes:{}};
  const q=rows.map(r=>masses(r.observations));
  const rms=field.posterior_rms;
  check(q.length===384&&rms.length===24);
  check(q.every((p,i)=>p.every((x,j)=>x===q[i^1][j^1])),'mirror');
  for(const rep of reps){
    const p=reach.probes[rep],w=priors[rep];
    check(w.length===24&&p.constraint_row_indices.length===354);
    const archive=priorCheck.probes[rep].original;
    const full=field.probes[rep];
    const variants=report.probes[rep]=[{mask:0,verdict:'excluded',
      lower_e12:archive.lower_e12,excludes4:archive.excludes4,in_budget:archive.in_budget}];
    check(archive.excludes4&&full.in_budget&&full.passed===354,'endpoint contracts');
    for(let mask=1;mask<7;mask++){
      const models=active(mask),idx=Array.from({length:24},(_,j)=>j);
      for(const i of models)idx.push(24+2*i,25+2*i);
      const H=rows.map((r,i)=>[...r.features[rep],...models.flatMap(j=>[q[i][2*j],q[i][2*j+1]])]);
      const price=[...p.rms,...models.flatMap(j=>[rms[2*j],rms[2*j+1]])];
      const base={mask,idx,models};
      variants.push(base);
      const {A,rhs,mu,w:prior}=problem(rows,rep,H,price,w,p);
      const design=A.map(a=>[...a.slice(0,24),...models.map((_,j)=>a[24+2*j]-a[25+2*j])]);
      const cost=[...p.rms,...models.map(j=>rms[2*j]+rms[2*j+1])];
      report.lp_calls++;
      try{
        const {dual,edit,it}=solve(design,rhs,cost);
        const lambda=dual.map((v,i)=>(v+dual[i^1])/2);
        const update=[...edit.slice(0,24),...edit.slice(24).flatMap(x=>[x,-x])];
        const W=prior.map((v,j)=>Math.fround((v+update[j])/2));
        base.iterations=it;
        base.positive_f32=W.flatMap((v,j)=>v?[[idx[j],v]]:[]);
        base.dual=lambda.flatMap((x,i)=>x?[[i,x]]:[]);
        const exclusion=lower(A,mu,prior,price,lambda);
        const candidate=witness(H,rows,p,W,prior,price);
        Object.assign(base,exclusion,candidate);
        check(!(base.excludes4&&base.in_budget),'contradiction');
        base.verdict=base.in_budget?'feasible':base.excludes4?'excluded':'unresolved';
      }catch(e){
        base.verdict='error';base.error=String(e.message);
      }
    }
    variants.push({mask:7,models:ids,verdict:'feasible',...full});
  }
  check(report.lp_calls===12,'budget');
  const both=t=>reps.map(r=>report.probes[r][t]);
  const shared=[1,2,3,4,5,6,7].filter(t=>both(t).every(f=>f.verdict==='feasible'))
    .map(t=>({mask:t,size:active(t).length,worst:Math.max(...both(t).map(f=>f.cost_upper_e12))}))
    .sort((a,b)=>a.size-b.size||a.worst-b.worst||a.mask-b.mask);
  report.shared=shared;
  report.selected=shared[0].mask;
  report.shared_minimum=[0,1,2,3,4,5,6].filter(t=>active(t).length<shared[0].size)
    .every(t=>both(t).some(v=>v.verdict==='excluded'));
  return report;
}
if(require.main===module){
  const result=run(...loadInputs(process.argv[2]||join(__dirname,'..')));
  process.stdout.write(JSON.stringify(result)+'\n');
}
