'use strict'
// Optional whole-window dyadic steps. Prices use only the fixed base and completed rows.
// A cap is an upper bound on exposures at this address during the window.
// The next step cannot reuse a ledger after a bank undo as if old losses never occurred.
const {K,N,table}=require('./redial_undo.cjs')
const Q=2**32,q=BigInt(Q),abs=x=>x<0n?-x:x
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const pair=f=>make(2,f)
const bins=()=>Array(10).fill(0)
const zeros=()=>Array(1024).fill(0)
const max=(a,b)=>a>b?a:b
function need(c,s){if(!c)throw new RangeError(s)}
function check(A){
  need(Array.isArray(A)&&A.length===N,'addresses')
  for(const v of A)need(Array.isArray(v)&&v.length===2&&v.every(Number.isSafeInteger)&&Q>v[0]&&v[0]>=v[1]&&v[1]>=1,'Q32')
}
const bin=x=>Math.floor(10*x/Q)
function quote(A,T){
  check(A);table(T)
  const U=A.map((v,i)=>v.map((a,h)=>{
    const p=Number((16n*BigInt(a)+q*BigInt(T[i][1+h]))/BigInt(16+T[i][0]))
    const r=Math.floor(Math.min(a,Q-a)/8)
    return Math.max(a-r,Math.min(a+r,p))
  }))
  check(U)
  return U
}
function mix(A,U,k){
  const P=A.map((v,i)=>v.map((a,h)=>{
    const b=bin(a)
    const p=a+Math.floor((U[i][h]-a)/2**k)
    return Math.max(Math.ceil(b*Q/10),Math.min(Math.ceil((b+1)*Q/10)-1,p))
  }))
  check(P)
  return P
}
// Same outward rounding as redial_guard.cjs. All signed divisions round up.
function logCharge(a,p){
  if(a===p)return 0n
  const x=BigInt(a-p),y=BigInt(a+p)
  need(15n*abs(x)<=y,'radius')
  let z=1n
  for(const k of [1n,3n,5n,7n]){
    const u=2n*q*x**k,d=k*y**k
    z+=u>0n?(u+d-1n)/d:u/d
  }
  return z
}
function costs(a,p){
  need(bin(a)===bin(p)&&8*Math.abs(a-p)<=Math.min(a,Q-a),'movement')
  return pair(y=>{
    const u=y?a:Q-a,v=y?p:Q-p
    return [logCharge(u,v),BigInt(a-p)*BigInt(2*Q*y-p-a)]
  })
}
const initial=()=>({ll:0n,br:0n,cal:zeros()})
// totals T and positive parts P in each signed projection.
// With known horizon marginals, worst partial-window positive mass is attainable
// over unconstrained permutations. With caps, maximize independently over labels.
function ledger(A,P,h,counts,unknown){
  const t=initial(),u=initial(),up=bins(),down=bins()
  for(let i=0;i<N;i++){
    const a=A[i][h],p=P[i][h],n=unknown?counts[i]:counts[i][0]
    if(!n||p===a)continue
    const c=costs(a,p),b=bin(a)
    if(unknown){
      u.ll+=BigInt(n)*max(0n,max(c[0][0],c[1][0]))
      u.br+=BigInt(n)*max(0n,max(c[0][1],c[1][1]))
    }else{
      const x=counts[i][1+h]
      for(let y=0;y<2;y++){
        const k=BigInt(y?x:n-x)
        t.ll+=k*c[y][0];t.br+=k*c[y][1]
        u.ll+=k*max(c[y][0],0n);u.br+=k*max(c[y][1],0n)
      }
    }
    const amount=n*(p-a)
    if(amount>0)up[b]+=amount
    else down[b]-=amount
  }
  // Sum signed positive parts by doubling the set of sign patterns per bin.
  for(let j=0;j<10;j++){
    const offset=1<<j
    for(let m=0;m<offset;m++){
      u.cal[m+offset]=u.cal[m]+up[j]
      u.cal[m]+=down[j]
    }
  }
  if(!unknown)for(let m=0;m<1024;m++)t.cal[m]=u.cal[m]-u.cal[1023-m]
  return {t,u}
}
function envelope(s,u){
  let c=0
  for(let i=0;i<1024;i++)c=Math.max(c,s.cal[i]+u.cal[i])
  need(Number.isSafeInteger(c),'tick range')
  return [s.ll+u.ll,s.br+u.br,BigInt(c)]
}
function next(s,{t,u},suffix){
  const merge=(prev,total,positive)=>suffix?max(prev+total,positive):prev+total
  const cal=s.cal.map((v,j)=>merge(v,t.cal[j],u.cal[j]))
  need(cal.every(Number.isSafeInteger),'tick range')
  return {ll:merge(s.ll,t.ll,u.ll),br:merge(s.br,t.br,u.br),cal}
}
const limits=[q,q*q,2n*q]
const within=r=>r.every((v,j)=>v<=limits[j])
function tracker(A,mode='suffix'){
  check(A)
  A=A.map(v=>v.slice())
  need(['prefix','suffix','unlimited'].includes(mode),'policy')
  let state=pair(()=>({prefix:initial(),suffix:initial()}))
  const peaks=pair(()=>({prefix:[0n,0n,0n],suffix:[0n,0n,0n]}))
  let open=null,closed=0
  function plan(T,caps){
    need(!open,'settle first')
    need(Array.isArray(caps)&&caps.length===N&&make(N,i=>Number.isInteger(caps[i])&&caps[i]>=0&&caps[i]<=K).every(Boolean),'caps')
    const U=quote(A,T)
    for(let k=0;k<=31;k++){
      const P=mix(A,U,k)
      if(mode==='unlimited'||state.every((s,h)=>within(envelope(s[mode],ledger(A,P,h,caps,true).u)))){
        open={P,caps:caps.slice()}
        return {P:P.map(v=>v.slice()),shift:k}
      }
    }
    open={P:A,caps:caps.slice()}
    return {P:A.map(v=>v.slice()),shift:null}
  }
  // Convenience for an actual ordered stream. Enforce each cap BEFORE delivery.
  // An over-cap input must stop the stream, never disappear from its evaluation.
  function stream(T,caps){
    const {shift}=plan(T,caps)
    const used=Array(N).fill(0)
    open.used=used
    function emit(i){
      need(open&&open.used===used,'stale stream')
      need(Number.isInteger(i)&&0<=i&&i<N,'address')
      need(used[i]<open.caps[i],'cap exhausted')
      used[i]++
      return open.P[i].slice()
    }
    return {shift,emit}
  }
  function settle(Y){
    need(open,'no plan')
    table(Y)
    need(Y.every(([n],i)=>n<=open.caps[i]),'cap exceeded')
    if(open.used)need(Y.every(([n],i)=>n===open.used[i]),'usage mismatch')
    const values=pair(h=>ledger(A,open.P,h,Y,false))
    const proposed=pair(h=>{
      const s=state[h],v=values[h]
      if(mode!=='unlimited')need(within(envelope(s[mode],v.u)),'risk')
      return {prefix:next(s.prefix,v,false),suffix:next(s.suffix,v,true)}
    })
    for(let h=0;h<2;h++)for(const k of ['prefix','suffix']){
      const r=envelope(state[h][k],values[h].u)
      peaks[h][k]=r.map((v,j)=>max(v,peaks[h][k][j]))
    }
    state=proposed;open=null;closed++
  }
  function report(){
    need(!open,'unsettled')
    return {closed,prefix:peaks.map(x=>x.prefix.map(String)),suffix:peaks.map(x=>x.suffix.map(String)),
      prefixOK:peaks.every(x=>within(x.prefix)),suffixOK:peaks.every(x=>within(x.suffix))}
  }
  return {plan,stream,settle,report}
}
module.exports={Q,quote,mix,bin,tracker,logCharge}
