'use strict'
// Synthetic inputs only. No corpus or saved result is used.
const a=require('node:assert/strict')
const legacy=require('./abc_score.cjs'), m=require('./abc_clipped.cjs')
const Q=2**32,q=BigInt(Q)
const wrap=full=>({full,distinct:full})
const blank=()=>Array.from({length:64},()=>[0,0,0])
const cuts=Array.from({length:9},(_,i)=>i===0?512:1024+Math.floor(4608*(i-1)/7))
function trial(make){
  const train=cuts.map((hi,j)=>({hi,...wrap(make(hi,cuts[j-1]||0))}))
  return {train,dev:[wrap(train[7].full),wrap(train[8].full)]}
}
function abort(f){
  let error=false
  try{f()}catch(e){error=true}
  a(error)
}
function clipping(){
  const d=trial((hi,lo)=>{
    const n=hi-lo,v=blank()
    v[48]=[n,n,0];v[50]=[2*n,n,0]
    return v
  })
  abort(()=>legacy.plan(d))
  const p=m.plan(d),clip=p.clipLog.map(r=>r.fixed8[1][0])
  a.deepEqual(clip,[0,0,0,0,0,0,0,1,1])
  a.equal(p.clipped,2);a.equal(p.trainEvents,16896)
  a.equal(p.forecasts.fixed8[50][1],1)
  a.equal(p.forecasts.carry[50][1],719)
  for(const P of Object.values(p.forecasts))for(const [u,v] of P)a(Q>u&&u>=v&&v>0)
  return {legacy:'aborts',events:p.trainEvents,clip,carry:719,fixed8:1}
}
function numeric(){
  const n=4501,T=blank()
  T[0]=T[2]=[n,n,n];T[4]=[n,0,0];T[10]=[2*n,2*n,0]
  const A=Array.from({length:64},()=>[Q/2,Q/2]),B=A.map(r=>r.slice())
  A[0]=[Q/4,Q/4];A[2]=[9*Q/16,9*Q/16]
  B[0]=B[2]=[3*Q/8,3*Q/8]
  const horizons=[0,1]
  const vals=P=>horizons.map(h=>m.metrics(T,P,h))
  const lik=P=>horizons.map(h=>m.likelihood(T,P,h))
  const x=vals(A),y=vals(B),u=lik(A),v=lik(B)
  a.deepEqual(u,v)
  for(const P of [A,B])for(const h of horizons)a.deepEqual(m.metrics(T,P,h),legacy.metrics(T,P,h))
  const decisions=m.compare(x,y,u,v)
  a(decisions.every(([s,b,e,r,reported,exact,tie])=>!s&&b&&e&&r&&!exact&&tie))
  // The reported floating-point ordering may be engine-specific. The exact
  // decision must be invariant. Preserve the actual v1 output for comparison.
  const U=blank();U[0]=[2,1,1]
  const one=k=>Array.from({length:64},()=>[Q/2+k,Q/2+k])
  const near=k=>m.metrics(U,one(k),0),L=k=>m.likelihood(U,one(k),0)
  a(near(1)[0]===near(0)[0]&&near(1)[1]===near(0)[1])
  a.equal(BigInt(near(1)[4])-BigInt(near(0)[4]),2n)
  a.equal(L(0)-L(1),1n);a.equal(L(0)-L(-1),1n)
  a.equal(near(1)[2],2/Q)
  const Z=one(0);Z[0]=[Q/2,0]
  abort(()=>m.metrics(U,Z,1));abort(()=>m.likelihood(U,Z,1))
  return {nll:[x[0][0],y[0][0]],legacyStrict:decisions.every(r=>r[4]),exactTie:true,
    singleTick:{brierNumerator:2,likelihoodNumerator:1,eceNumeratorQ32:2}}
}
function limits(){
  return [65535,65536,65537].map(N=>{
    const d=trial((hi,lo)=>{
      const T=blank(),n=Math.floor(N*hi/5632)-Math.floor(N*lo/5632)
      T[0]=[n,Math.floor(n/2),Math.floor(n/4)]
      return T
    })
    const p=m.plan(d)
    a.equal(p.trainEvents,N);a.equal(p.physicalCapacity,N<=65536)
    const T=blank();T[0]=[N,N,N]
    const perfect=Array.from({length:64},()=>[Q/2,Q/2])
    a.equal(m.likelihood(T,perfect,0),1n<<BigInt(31*N))
    return [N,p.physicalCapacity]
  })
}
function product(){
  let checked=0
  // Exhaustive nested hit counts at both extremes and either side of 0.5.
  for(const z of [1,2,Q/2-1,Q/2,Q/2+1,Q-1]){
    const P=Array.from({length:64},()=>[z,z])
    for(let n=0;n<=6;n++)for(let x=0;x<=n;x++)for(let y=0;y<=x;y++){
      const T=blank();T[0]=[n,x,y]
      for(const h of [0,1]){
        const successes=h?y:x,p=BigInt(z)
        let u=1n,b=0n
        for(let i=0;i<n;i++){
          u*=i<successes?p:q-p
          b+=(i<successes?q-p:p)**2n
        }
        const r=m.metrics(T,P,h)
        a.equal(m.likelihood(T,P,h),u)
        a.equal(BigInt(r[4]),b)
        a.equal(r[2],Math.abs(n*z-Q*successes)/Q)
        a.equal(r[3],z>=Q/2?n-successes:successes)
        checked++
      }
    }
  }
  return checked
}
function run(){
  return {selftest:m.selftest(),clipping:clipping(),numeric:numeric(),limits:limits(),extremes:product()}
}
module.exports=run
if(require.main===module)console.log(JSON.stringify(run()))
