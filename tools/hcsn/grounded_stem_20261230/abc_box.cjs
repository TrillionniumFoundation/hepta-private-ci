'use strict'
// Post hoc feasibility study. Never feeds the sealed ABCD forecasts.
const a=require('node:assert/strict')
const digest=s=>require('node:crypto').createHash('sha256').update(s).digest('hex')
const q=4294967296n,Q=4294967296
const ids=Array.from({length:64},(_,j)=>j)
const H=[0,1],abs=x=>x<0n?-x:x,bin=x=>Number(x*10n/q)
const min=(x,y)=>x<y?x:y,max=(x,y)=>x>y?x:y
const down=(x,y)=>x>=0n?x/y:-((-x+y-1n)/y)
const up=(x,y)=>-down(-x,y)
const FROZEN={
  abc_fit:'de48f07f63e86779585762795913ebfe961074c4c27dbfb2e00075483ce27cee',
  abc_fit_plan:'5a8876fc232a2c647e86605e8d7ce8abd3469b686ba7a78584f2450d3086592c',
  abc_test:'cfc5d0efced106e3c179e0b5f020e4b2d5af0850c5f65d0710b20d9dd0226f9f'
}
function inputs(name,s){
  a.equal(digest(s),FROZEN[name])
  return JSON.parse(s)
}
function checkT(T){
  a.equal(T.length,64)
  for(const r of T){
    a(r.length===3&&r.every(Number.isSafeInteger))
    a(r[0]>=r[1]&&r[1]>=r[2]&&r[2]>=0)
  }
  a(T.reduce((s,r)=>s+r[0],0)>0)
}
function checkP(P){
  a.equal(P.length,64)
  for(const r of P)a(r.length===2&&r.every(Number.isSafeInteger)&&r[1]>0&&r[1]<=r[0]&&r[0]<Q)
}
function point(T,A,h){
  const R=Array(10).fill(0n)
  let S=0n,L=1n,M=0,z=0
  for(const i of ids){
    const n=BigInt(T[i][0]),x=BigInt(T[i][1+h]),p=BigInt(A[i][h])
    if(!n)continue
    R[bin(p)]+=n*p-q*x
    S+=x*(q-p)**2n+(n-x)*p*p
    L*=p**x*(q-p)**(n-x)
    M+=Number(p>=q/2n?n-x:x)
    z-=Number(x)*Math.log(Number(p)/Q)+Number(n-x)*Math.log1p(-Number(p)/Q)
  }
  return {R,S,L,M,E:R.reduce((s,t)=>s+abs(t),0n),N:BigInt(z.toFixed(9).replace('.',''))}
}
const pair=(P,A,B)=>H.map(h=>[point(A,P,h),point(B,P,h)])
const l1=r=>r.reduce((s,x)=>s+abs(x),0n)
const mix=(m,u,v)=>m[0].R.map((x,i)=>x*u+v*m[1].R[i])
function knots(reference,interior){
  const weights=[[1n,0n],[0n,1n]]
  if(interior)reference[0].R.forEach((x,b)=>{
    const y=reference[1].R[b]
    if(x*y<0n)weights.push([abs(y),abs(x)])
  })
  return weights
}
function prepare(A,B,base,foils,interior=true){
  checkT(A);checkT(B);checkP(base);foils.forEach(checkP)
  const stats=pair(base,A,B),all=[stats,...foils.map(P=>pair(P,A,B))]
  const problems=H.map(h=>{
    const cuts=all.flatMap(s=>knots(s[h],interior).map(([u,v])=>{
      const ref=mix(s[h],u,v),origin=mix(stats[h],u,v)
      return {u,v,origin,gap:l1(origin)-l1(ref)}
    }))
    const rows=[A,B].map((T,w)=>{
      const b=stats[h][w],others=all.map(s=>s[h][w])
      return {T,b,need:others.map(s=>s.S).reduce(min),record:others.map(s=>s.L).reduce(max),
        errorExcess:b.M-Math.min(...others.map(s=>s.M))}
    })
    return {cuts,rows}
  })
  return {problems,base}
}
// Intersect with a strictly improving NLL or Brier sublevel set.
// Unimodality around the empirical rate makes both boundary searches exact.
function intersect(lo,hi,empirical,ok){
  if(lo>hi)return null
  const clip=x=>max(lo,min(hi,x))
  let peak=clip(empirical)
  if(!ok(peak)){
    peak=clip(empirical+1n)
    if(!ok(peak))return null
  }
  let l=lo-1n,r=peak
  while(l+1n<r){const m=(l+r)/2n;if(ok(m))r=m;else l=m}
  const left=r
  l=peak;r=hi+1n
  while(l+1n<r){const m=(l+r)/2n;if(ok(m))l=m;else r=m}
  return [left,l]
}
function interval(problem,index,p){
  const {rows,cuts}=problem,b=bin(p)
  let lo=max(1n,up(BigInt(b)*q,10n)),hi=min(q-1n,up(BigInt(b+1)*q,10n)-1n)
  const support=rows.map(({T})=>BigInt(T[index][0]))
  if(support.includes(0n))return 'support'
  for(const {u,v,origin,gap} of cuts){
    const n=u*support[0]+v*support[1],r=origin[b],limit=abs(r)-gap
    if(limit<0n)return 'calibration'
    lo=max(lo,p+up(-limit-r,n))
    hi=min(hi,p+down(limit-r,n))
    if(lo>hi)return 'calibration'
  }
  // Clear the entire two-block Brier test before trying likelihood powers.
  for(const mode of ['brier','likelihood'])for(const {T,b:base,need,record} of rows){
    const n=BigInt(T[index][0]),x=BigInt(T[index][1+problem.h]),empirical=q*x/n
    let ok
    if(mode==='brier'){
      ok=v=>base.S+(v-p)*(n*(p+v)-2n*q*x)<need
    }else{
      const old=p**x*(q-p)**(n-x)
      // Replace a large comparison by an equivalent threshold on the cell factor.
      const cutoff=record/(base.L/old)
      ok=v=>v**x*(q-v)**(n-x)>cutoff
    }
    const range=intersect(lo,hi,empirical,ok)
    if(!range)return mode
    lo=range[0];hi=range[1]
  }
  return [lo,hi]
}
// Same-bin movement at a single address. Keep both horizons in the same
// closed integer boxes. Their monotone projection preserves near >= far.
function solve(A,B,base,foils,interior=true){
  const {problems}=prepare(A,B,base,foils,interior)
  problems.forEach((r,h)=>{r.h=h})
  const errorExcess=problems.map(c=>c.rows.map(r=>r.errorExcess))
  const blocked=errorExcess.flat().some(v=>v>0)
  const cuts=problems.map(c=>c.cuts.length)
  const stages={},witnesses=[]
  for(const i of ids){
    const old=base[i].map(BigInt)
    const ranges=H.map(h=>interval(problems[h],i,old[h]))
    const tag=ranges.map(v=>typeof v==='string'?v:'ok').join('/')
    stages[tag]=(stages[tag]||0)+1
    if(tag!=='ok/ok')continue
    const [[l,b],[c,d]]=ranges
    if(c>b)continue
    // The feasible coordinate hulls are [max(l,c),b] and [c,min(b,d)].
    // Ordered old values project to an ordered pair of marginal minimizers.
    const near=min(b,max(old[0],max(l,c))),far=max(c,min(old[1],min(b,d)))
    a(near>=far)
    const delta=[near-old[0],far-old[1]].map(Number)
    witnesses.push({i,delta,maximum:Math.max(...delta.map(Math.abs)),
      ranges:ranges.map(r=>r.map(Number)),values:[Number(near),Number(far)]})
  }
  witnesses.sort((a,b)=>a.maximum-b.maximum||Math.abs(a.delta[0])+Math.abs(a.delta[1])
    -Math.abs(b.delta[0])-Math.abs(b.delta[1])||a.i-b.i)
  return {errorExcess,blocked,cuts,stages,otherwise:witnesses,feasible:blocked?0:witnesses.length}
}

function replace(base,i,delta){
  const P=base.slice()
  P[i]=base[i].map((u,h)=>u+delta[h])
  checkP(P)
  a(P[i].every((p,h)=>bin(BigInt(p))===bin(BigInt(base[i][h]))))
  return P
}
function compare(T,U,foils){
  return H.map(h=>{
    const x=point(T,U,h)
    return foils.map(P=>{
      const y=point(T,P,h)
      return {pass:x.L>y.L&&x.N<y.N&&x.S<y.S&&x.E<=y.E&&x.M<=y.M,
        likelihood:x.L>y.L?1:x.L===y.L?0:-1,nanoNLL:Number(x.N-y.N),
        brier:String(x.S-y.S),ece:String(x.E-y.E),mistakes:x.M-y.M}
    })
  })
}
function selftest(){
  // Distinct synthetic review blocks. At each endpoint the candidate wins
  // versus both comparators, but the reference cancels on a mixture.
  const row=p=>[p*2**24,p*2**24]
  const base=ids.map(()=>row(144)),ref=base.slice(),candidate=base.slice()
  const A=ids.map(()=>[0,0,0]),B=ids.map(()=>[0,0,0])
  A[0]=[100,50,50];A[2]=[100,60,60]
  B[0]=[100,50,50];B[4]=[100,60,60]
  ref[0]=ref[1]=row(146);ref[2]=ref[3]=row(128);ref[4]=ref[5]=row(152)
  candidate[0]=row(140)
  for(const block of [A,B])a(compare(block,candidate,[base,ref]).flat().every(x=>x.pass))
  const mid=A.map((r,i)=>r.map((n,j)=>41*n+19*B[i][j]))
  const gap=point(mid,candidate,0).E-point(mid,ref,0).E
  a.equal(gap,225n*q/4n)
  const endpoints=solve(A,B,base,[ref],false),whole=solve(A,B,base,[ref])
  a.equal(endpoints.feasible,1);a.equal(whole.feasible,0)
  // Integer interval engine against exhaustively enumerated tiny alphabets.
  let count=0
  for(let l=1;l<8;l++)for(let u=l;u<=9;u++)for(let k=0;k<=10;k++){
    for(let direction=-1;direction<=1;direction++)for(let d=0;d<12;d++){
      const ok=x=>Math.abs(3*Number(x)-3*k-direction)<d
      const found=intersect(BigInt(l),BigInt(u),BigInt(Math.floor(k+direction/3)),ok)
      const valid=[]
      for(let i=l;i<=u;i++)if(ok(BigInt(i)))valid.push(i)
      a.deepEqual(found===null?null:found.map(Number),valid.length?[valid[0],valid[valid.length-1]]:null)
      count++
    }
  }
  return {synthetic:true,intervalChecks:count,endpointOnly:endpoints.feasible,
    allMixtures:whole.feasible,mixture:[41,19],candidateExcessScaledBy60:String(gap)}
}
function unrestrictedNoGo(A,B,p,carry){
  // Any single-address improvement on block B must flip one near label.
  const required=point(B,p,0).M-point(B,carry,0).M
  const farGap=point(A,p,1).E-point(A,carry,1).E
  const options=[]
  for(const i of ids){
    const direction=p[i][0]<Q/2?1:-1
    const gains=[A,B].map(T=>direction*(2*T[i][1]-T[i][0]))
    if(gains[1]<required)continue
    const residuals=[A,B].map(T=>BigInt(T[i][0])*BigInt(p[i][1])-q*BigInt(T[i][2]))
    options.push({i,gains,residuals:residuals.map(String),opposed:residuals[0]*residuals[1]<0n})
  }
  return {required,farGap:String(farGap),options,
    impossible:required>0&&farGap>0n&&options.every(entry=>entry.opposed)}
}
function devOnly(fit,plan){
  // No test argument or use of the test panel here.
  const [A,B]=fit.dev.map(v=>v.full)
  a.equal(fit.dev[1].hi-fit.dev[0].hi,fit.dev[1].dialogs)
  a.equal(plan.trainingDigest,digest(JSON.stringify({hi:fit.train.map(v=>v.hi),
    T:fit.train.map(v=>v.full),audit:[A,B]})+'\n'))
  const F=plan.forecasts,p=F.fixed8
  const strict=solve(A,B,p,[F.carry])
  const endpointOnly=solve(A,B,p,[F.carry],false)
  const ablation=solve(A,B,p,[])
  const rates=[A,B].map(T=>({nearErrors:[p,F.carry].map(P=>point(T,P,0).M),
    farExcess:String(point(T,p,1).E-point(T,F.carry,1).E)}))
  const deletedComparator=ablation.otherwise[0]
  const shadow=deletedComparator?replace(p,deletedComparator.i,deletedComparator.delta):p
  const shadowDev=[A,B].map(t=>compare(t,shadow,[p,F.carry]))
  const noGo=unrestrictedNoGo(A,B,p,F.carry)
  a(noGo.impossible)
  return {strict,endpointOnly,ablation,rates,shadowDev,noGo}
}
function seals(F,T,review){
  const p=F.fixed8,refs=[p,F.carry,F.adaptive]
  const two=solve(T,T,p,[F.carry]),three=solve(T,T,p,[F.carry,F.adaptive])
  a(!two.blocked&&!three.blocked)
  const assess=({i,delta})=>compare(T,replace(p,i,delta),refs)
  const primary=two.otherwise[0],stronger=three.otherwise[0]
  a(primary&&stronger)
  const candidates=two.otherwise.map(w=>({i:w.i,pass:assess(w).every(row=>row.slice(0,2).every(r=>r.pass))}))
  a(candidates.every(w=>w.pass))
  const twoStats=assess(primary),threeStats=assess(stronger)
  a(threeStats.flat().every(r=>r.pass))
  const symmetricPower={i:stronger.i,delta:[-(2**25),2**25]}
  const dyadicStats=assess(symmetricPower)
  a(dyadicStats.flat().every(r=>r.pass))
  const shadow=review.ablation.otherwise[0]
  const shadowTest=shadow?assess(shadow):null
  const farGap=point(T,p,1).E-point(T,F.carry,1).E
  const maxRow=Math.max(...T.map(r=>r[0]))
  a.equal(Number(up(farGap,BigInt(maxRow))),primary.maximum)
  // Verify failure of the preceding tick in each horizon of the stronger witness.
  const previous=H.map(h=>{
    const delta=stronger.delta.slice()
    delta[h]-=Math.sign(delta[h])
    const r=assess({i:stronger.i,delta})[h][2]
    a(!r.pass)
    return r
  })
  return {two,three,candidates,primary:twoStats,stronger:threeStats,previous,
    farGap:String(farGap),maxRow,symmetricPower,dyadicStats,shadowTest}
}

function review(read){
  const plan=inputs('abc_fit_plan',read('abc_fit_plan'))
  const fit=inputs('abc_fit',read('abc_fit'))
  const dev=devOnly(fit,plan)
  return {plan,dev}
}
function run(read){
  const {plan,dev}=review(read)
  const test=inputs('abc_test',read('abc_test'))
  a.deepEqual(test.full,test.distinct)
  const retrospective=seals(plan.forecasts,test.full,dev)
  return {historicalOnly:true,hashes:FROZEN,selftest:selftest(),dev,retrospective}
}
module.exports={solve,review,run,selftest}
if(require.main===module){
  const fs=require('node:fs')
  const read=n=>fs.readFileSync(__dirname+'/'+n+'.json','utf8')
  const args=process.argv.slice(2)
  let out
  if(!args.length)out=run(read)
  else if(args.length===1&&args[0]==='review')out=review(read).dev
  else if(args.length===1&&args[0]==='selftest')out=selftest()
  else throw Error('node abc_box.cjs [review|selftest]')
  console.log(JSON.stringify(out))
}
