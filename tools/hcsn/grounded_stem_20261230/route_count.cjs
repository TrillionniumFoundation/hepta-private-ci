#!/usr/bin/env node
'use strict';
// Import only these functions from the unmodified, digest-pinned R3 solver.
const {join}=require('node:path');
const {readFileSync}=require('node:fs');
const {createHash}=require('node:crypto');
const src=readFileSync(join(__dirname,'route_belief.cjs'),'utf8').replace(/\r\n/g,'\n');
const digest=createHash('sha256').update(src).digest('hex');
if(digest!=='d83d2f743b331c7205c7acc8b8fd1c86c4eea04c1d4316be3e2fb6436422428a')
  throw Error('route_belief.cjs source mismatch');
const {loadInputs,check,z,B,B2,abs,add,name,posterior,design,problem,
       solve,lower,witness}=Function('require','module',src.slice(src.indexOf('\n'))+
  '\nreturn Object.freeze({loadInputs,check,z,B,B2,abs,add,name,posterior,design,problem,solve,lower,witness});'
)(require,Object.freeze({}));

function grid(rows,priors,reach) {
  const plans=[];
  for(const p of [0.6,0.75,0.9]) for(const h of [0,0.02,0.1,0.3])
    plans.push({key:'p'+Math.round(100*p)+'h'+Math.round(100*h),
                f:r=>posterior(r.observations,[p],[h]),grid:true});
  plans.push({key:'count',f:r=>staticBelief(count(r.observations))},
    {key:'raw',f:r=>count(r.observations)/64},
    {key:'majority',f:r=>Math.sign(count(r.observations))},
    {key:'clip4',f:r=>Math.max(-1,Math.min(1,count(r.observations)/4))},
    {key:'softsign',f:r=>count(r.observations)/(Math.abs(count(r.observations))+1)});
  const records=[];
  for(const plan of plans) {
    const scored=rows.map(r=>({...r,scores:{unknown_bayes:plan.f(r)}}));
    for(const rep of ['hcsn','ewma']) {
      const prior=priors[rep], probe=reach.probes[rep];
      for(const mask of plan.grid?[32,512,65535]:[65535]) {
        const terms=add.filter((_,j)=>mask&(1<<j));
        const {H,scale}=design(scored,rep,terms,'bank');
        const {A,rhs,w,mu}=problem(rows,rep,H,scale,prior,probe);
        const {dual,edit}=solve(A,rhs,scale);
        const W=w.map((v,j)=>Math.fround((v+edit[j])/2));
        const bound=lower(A,mu,w,scale,dual);
        const stored=witness(H,rows,probe,W,w,scale);
        check(stored.in_budget!==bound.excludes4);
        records.push({rep,key:plan.key,mask,...bound,...stored,
          positive_f32:W.flatMap((x,j)=>x?[[j,x]]:[]),
          dual:dual.flatMap((x,i)=>x>0?[[i,x]]:[])});
      }
    }
  }
  return records;
}
function count(xs) {
  let v=0;
  for(let c of xs) v+=c==='+'?1:-1;
  return v;
}
function staticBelief(s) {
  const a=3n**BigInt(Math.abs(s)), b=2n**BigInt(Math.abs(s));
  return Math.sign(s)*Number(a-b)/Number(a+b);
}
function search(rows,priors,reach) {
  const scored=rows.map(r=>({...r,scores:{unknown_bayes:staticBelief(count(r.observations))}}));
  const base={};
  for(const rep of ['hcsn','ewma']) {
    const probe=reach.probes[rep];
    const {H,scale}=design(scored,rep,add,'bank');
    base[rep]={H,...problem(rows,rep,H,scale,priors[rep],probe),probe};
  }
  function clause(b,dual) {
    const {A,mu,w,scale}=b;
    const proj=w.map(()=>0n);
    let obj=0n, mask=0;
    for(let i=0;i<dual.length;i++) {
      const v=z(dual[i]);
      if(v===0n) continue;
      let d=z(mu[i])*B;
      for(let j=0;j<w.length;j++) {
        const x=z(A[i][j]);
        proj[j]+=x*v;
        d-=x*z(w[j]);
      }
      obj+=v*d;
    }
    if(obj<=4n*B2*B) return -1;
    for(let j=0;j<w.length;j++) if(4n*abs(proj[j])*B2>=obj*z(scale[j])) {
      if(j<24)return -1;
      mask|=1<<(j-24);
    }
    return mask;
  }
  const masks=Array.from({length:65536},(_,i)=>i),pop=x=>x.toString(2).split('1').length-1;
  masks.sort((u,v)=>pop(u)-pop(v)||u-v);
  const proofs=[],uncertain=[];
  let lp=0;
  for(const mask of masks) {
    if(proofs.some(p=>!(p.cut&mask))) continue;
    const accepted=[];
    let failed=false;
    for(const rep of ['ewma','hcsn']) {
      const b=base[rep];
      const project=x=>x.filter((_,j)=>j<24||mask&(1<<(j-24)));
      const A=b.A.map(project),scale=project(b.scale),w=project(b.w);
      let complete=false;
      for(const factor of [1.1,1.001]) {
        lp++;
        const rhs=A.map((a,i)=>factor*b.mu[i]-a[0]*w[0]);
        const {dual,edit}=solve(A,rhs,scale);
        const cut=clause(b,dual);
        if(cut>=0 && !(cut&mask)) {
          proofs.push({rep,mask,cut,factor,dual:dual.flatMap((x,i)=>x>0?[[i,x]]:[])});
          failed=true;
          break;
        }
        const W=w.map((v,j)=>Math.fround((v+edit[j])/2));
        if(W.reduce((s,x,j)=>s+Math.abs(x*2-w[j])*scale[j],0)>4) continue;
        const stored=witness(b.H.map(project),rows,b.probe,W,w,scale);
        if(stored.in_budget) {
          accepted.push({rep,mask,factor,...stored,positive_f32:W.flatMap((x,j)=>x?[[j,x]]:[])});
          complete=true;
          break;
        }
      }
      if(failed) break;
      if(!complete) uncertain.push({rep,mask});
    }
    check(lp<=300,'candidate budget');
    if(accepted.length===2) {
      check(uncertain.length===0 && mask===4107);
      // Reduce the proof for all smaller masks to a covering set of cuts.
      const cover=[], unmet=new Set(masks.filter(m=>pop(m)<pop(mask)));
      const challenged=unmet.size;
      while(unmet.size) {
        const [p,set]=proofs.map(p=>[p,[...unmet].filter(m=>!(m&p.cut))])
          .sort((a,b)=>b[1].length-a[1].length)[0];
        check(set.length>0);
        for(const m of set) unmet.delete(m);
        cover.push(p);
      }
      return {lp,raw_cuts:proofs.length,challenged,cover,accepted,mask,
        terms:add.filter((_,j)=>mask&(1<<j)).map(name)};
    }
  }
}
function countReport(rows,priors,reach) {
  check(rows.every(r=>r.observations.length===64));
  return {schema:'hepta.r3.count.train.v1',terms:add.map(name),
    grid:grid(rows,priors,reach),shared:search(rows,priors,reach)};
}
if(require.main===module) {
  const root=process.argv[2]||join(__dirname,'..');
  process.stdout.write(JSON.stringify(countReport(...loadInputs(root)))+'\n');
}
