'use strict'
// Serial, delayed two-horizon forecasting. All decisions use integers.
// Math.log is used only for descriptive scores after the dialogue closes.
const assert=require('node:assert/strict')
const Q=4294967296,Q2=Q*Q,q=4294967296n,S=q
const H=[1,3],steps=[16,8,4,2,1,0]
const modes=['linked','separate','raw','frozen']
const pair=f=>[f(0),f(1)],four=f=>[f(0),f(1),f(2),f(3)]
const zeros=()=>Array(10).fill(0n)
const bin=p=>Math.floor(10*p/Q)
const abs=x=>x<0n?-x:x
const max=(x,y)=>x>y?x:y
const max2=rows=>rows.reduce((a,b)=>a.map((t,j)=>max(t,b[j])))
const norm=v=>v.reduce((s,x)=>s+abs(x),0n)
const limits=[S,q*q,2n*q,2n]
const positive=n=>Number.isSafeInteger(n)&&n>=0
function valid(v){
  assert(Array.isArray(v)&&v.length===2&&v.every(Number.isSafeInteger)&&
    1<=v[1]&&v[1]<=v[0]&&v[0]<Q,'expected nested Q32')
}
// Outward integer bound on Q log(a/p). |(a-p)/(a+p)| <= 1/15.
// Four rounded terms and one tick cover the omitted tail.
const ceil=(n,d)=>n>0n?(n+d-1n)/d:n/d
function logUpper(a,p){
  if(p===a)return 0n
  const x=a-p,y=a+p
  assert(15n*abs(x)<=y)
  let u=x,v=y,s=1n
  for(let k=1n;k<=7n;k+=2n){
    s+=ceil(2n*S*u,v*k)
    u*=x*x;v*=y*y
  }
  return s
}
function charge(a,p,y){
  const old=BigInt(y?a:Q-a),now=BigInt(y?p:Q-p)
  const miss=Number((p>=Q/2)!==y)-Number((a>=Q/2)!==y)
  return {ll:logUpper(old,now),b:(q-now)**2n-(q-old)**2n,m:BigInt(miss)}
}
const blank=()=>pair(()=>({ll:0n,b:0n,m:0n,d:zeros()}))
function event(t,i,A,P){
  valid(P)
  const cells=pair(h=>{
    const a=A[h],p=P[h]
    assert(8*Math.abs(a-p)<=Math.min(a,Q-a))
    return {a,p,v:pair(y=>charge(a,p,Boolean(y)))}
  })
  return {t,i,P,cells}
}
function add(st,e,j){
  return pair(h=>{
    const old=st[h],{a,p,v}=e.cells[h],y=Number(j>=H[h]),c=v[y]
    const d=old.d.slice()
    d[bin(a)]-=BigInt(a-y*Q)
    d[bin(p)]+=BigInt(p-y*Q)
    return {ll:old.ll+c.ll,b:old.b+c.b,m:old.m+c.m,d}
  })
}
const risk=s=>[s.ll,s.b,norm(s.d),s.m]
const linked=B=>pair(h=>max2(B.map(v=>risk(v[h]))))
function advance(B,elapsed){
  return four(j=>B[Math.min(3,j+elapsed)])
}
// Exact L1 supremum for independent unknown cross-bin labels. For a
// pending 0 -> 1 transition, add Q at old bin and subtract Q at new bin.
function independentNorm(d,edges){
  if(!edges.length)return norm(d)
  if(edges.length<10){
    const z=d.slice()
    function walk(j){
      if(j===edges.length)return norm(z)
      const [a,b]=edges[j]
      const first=walk(j+1)
      z[a]+=q;z[b]-=q
      const second=walk(j+1)
      z[a]-=q;z[b]+=q
      return max(first,second)
    }
    return walk(0)
  }
  let best=0n
  for(let mask=0;mask<1024;mask++){
    const sign=b=>(mask>>b)&1
    let s=0n
    for(let b=0;b<10;b++)s+=sign(b)?d[b]:-d[b]
    for(const [a,b] of edges)if(sign(a)>sign(b))s+=2n*q
    best=max(best,s)
  }
  return best
}
function separate(zero,history,t){
  return pair(h=>{
    const s=zero[h],out=risk(s),edges=[]
    for(const e of history)if(t-e.t<H[h]){
      const {a,p,v}=e.cells[h]
      out[0]+=max(0n,v[1].ll-v[0].ll)
      out[1]+=max(0n,v[1].b-v[0].b)
      out[3]+=max(0n,v[1].m-v[0].m)
      if(bin(a)!==bin(p))edges.push([bin(a),bin(p)])
    }
    out[2]=independentNorm(s.d,edges)
    return out
  })
}
const feasible=r=>r.every(row=>row.every((v,j)=>v<=limits[j]))
function correct(A,row){
  const P=pair(h=>{
    const p=A[h],allow=Math.floor(Math.min(p,Q-p)/8)
    const raw=Number((16n*BigInt(p)+q*row[h+1])/(16n+row[0]))
    return Math.min(p+allow,Math.max(p-allow,raw))
  })
  valid(P)
  return P
}
const mix=(A,U,k)=>pair(h=>Math.floor(((16-k)*A[h]+k*U[h])/16))
const changed=(A,B)=>A[0]!==B[0]||A[1]!==B[1]
const book=()=>pair(()=>({N:0,B:0n,M:0n,D:zeros()}))
function score(v,p,y){
  v.N-=y?Math.log(p/Q):Math.log1p(-p/Q)
  const d=BigInt(p-(y?Q:0))
  v.B+=d*d;v.M+=BigInt(Number((p>=Q/2)!==y));v.D[bin(p)]+=d
}
const decimal=x=>Number(x.toFixed(9))
const display=r=>[decimal(Number(r[0])/Q),decimal(Number(r[1])/Q2),decimal(Number(r[2])/Q),Number(r[3])]
const summaryRow=s=>[decimal(s.N),decimal(Number(s.B)/Q2),decimal(Number(norm(s.D))/Q),Number(s.M)]
function create(table,mode='linked'){
  assert(modes.includes(mode)&&Array.isArray(table)&&table.length===64)
  const base=table.map(row=>{valid(row);return row.slice()})
  const counts=base.map(()=>[0n,0n,0n])
  let ledger=blank(),pending=null,B=null,prev=0,dialogs=0,n=0,offered=0,moved=0
  const before=book(),after=book(),peak=pair(()=>four(()=>0n))
  const histogram=Object.fromEntries(steps.map(k=>[k,0]))
  const switches=pair(()=>[0,0,0])
  function begin(){
    assert(pending===null,'unsettled dialogue')
    pending=[];B=four(()=>ledger);prev=0
  }
  function observe(t,i){
    assert(pending!==null&&positive(t)&&t>=prev&&positive(i)&&i<64,'invalid observation')
    const start=advance(B,t-prev),A=base[i]
    const U=mode==='frozen'?A:correct(A,counts[i])
    const active=changed(A,U)
    if(active)offered++
    for(const k of active?steps:[0]){
      const P=mix(A,U,k),e=event(t,i,A,P)
      const next=four(j=>add(start[j],e,j))
      const upper=mode==='separate'?separate(next[0],pending.concat(e),t):linked(next)
      if(mode!=='raw'&&!feasible(upper))continue
      for(let h=0;h<2;h++){
        peak[h]=max2([peak[h],upper[h]])
        switches[h][0]+=Number(P[h]!==A[h])
        switches[h][1]+=Number(bin(P[h])!==bin(A[h]))
        switches[h][2]+=Number((P[h]>=Q/2)!==(A[h]>=Q/2))
      }
      n++;histogram[k]++
      if(changed(A,P))moved++
      prev=t;B=next;pending.push(e)
      return P.slice()
    }
    throw Error('infeasible identity')
  }
  function end(R){
    assert(pending!==null&&positive(R)&&R>=prev,'invalid close')
    ledger=B[Math.min(3,R-prev)]
    for(const e of pending){
      const row=counts[e.i]
      row[0]++
      for(let h=0;h<2;h++){
        const y=R-e.t>=H[h]
        if(y)row[1+h]++
        score(before[h],base[e.i][h],y)
        score(after[h],e.P[h],y)
      }
    }
    for(let h=0;h<2;h++){
      const v=ledger[h]
      assert.equal(after[h].B-before[h].B,v.b)
      assert.equal(after[h].M-before[h].M,v.m)
      v.d.forEach((x,j)=>assert.equal(after[h].D[j]-before[h].D[j],x))
    }
    if(mode!=='raw')assert(feasible(ledger.map(risk)))
    dialogs++;pending=null;B=null
  }
  function summary(){
    assert(pending===null,'close first')
    const delta=pair(h=>{
      const a=before[h],b=after[h]
      return [decimal(b.N-a.N),decimal(Number(b.B-a.B)/Q2),
        decimal(Number(norm(b.D)-norm(a.D))/Q),Number(b.M-a.M)]
    })
    const exact=pair(h=>[String(ledger[h].ll),String(ledger[h].b),
      String(norm(after[h].D)-norm(before[h].D)),String(ledger[h].m)])
    return {mode,dialogs,n,offered,moved,histogram:{...histogram},changes:switches.map(v=>v.slice()),
      baseline:before.map(summaryRow),scores:after.map(summaryRow),delta,exact,peak:peak.map(display),
      peakTicks:peak.map(row=>row.map(String)),within:feasible(peak)}
  }
  return {begin,observe,end,summary}
}

function selftest(){
  function denied(fn){
    let ok=false
    try{fn()}catch(e){ok=true}
    assert(ok)
  }
  // Compare all four compact states with a direct rescan at every position.
  // Separately enumerate independent labels for unresolved positions.
  let prefixes=0,alternatives=0
  for(let pattern=0;pattern<32;pattern++){
    const history=[]
    let t=0,B=four(()=>blank())
    for(let i=0;i<6;i++){
      const dt=i===0?1:(pattern>>(i-1))&1
      t+=dt
      const p=Q/2+(i%2?1:-1)*Q/32
      const A=[p,p],P=[Q-p,Q-p]
      const adjusted=mix(A,P,8)
      if(i%2)adjusted[1]--
      else adjusted[0]++
      const e=event(t,i,A,adjusted)
      const prev=advance(B,dt)
      B=four(j=>add(prev[j],e,j))
      history.push(e);prefixes++
      const solo=separate(B[0],history,t)
      for(let h=0;h<2;h++){
        function rescan(label){
          const z=blank()[h]
          for(const [idx,r] of history.entries()){
            const y=label(r,idx),{a,p,v}=r.cells[h],x=v[Number(y)]
            z.ll+=x.ll;z.b+=x.b;z.m+=x.m
            z.d[bin(p)]+=BigInt(p)-BigInt(y)*q
            z.d[bin(a)]-=BigInt(a)-BigInt(y)*q
          }
          return z
        }
        for(let j=0;j<4;j++){
          const z=rescan(r=>t+j-r.t>=H[h])
          assert.deepEqual(B[j][h],z)
        }
        const all=[]
        for(let m=0;m<(1<<history.length);m++){
          all.push(risk(rescan((r,l)=>t-r.t>=H[h]||Boolean(m&(1<<l)))))
          alternatives++
        }
        assert.deepEqual(solo[h],max2(all))
        const correlated=linked(B)[h]
        assert(solo[h].every((v,k)=>v>=correlated[k]))
      }
    }
  }
  const edges=Array.from({length:10},(_,i)=>[i%5,5+i%5])
  assert.equal(independentNorm(zeros(),edges),20n*q)
  let checked=0
  for(let p=1n;p<128n;p++)for(let d=-16n;d<=16n;d++){
    if(8n*abs(d)>p||8n*abs(d)>128n-p)continue
    const amount=Number(logUpper(p,p+d))/Q
    const actual=Math.log(Number(p)/Number(p+d))
    assert(amount+1e-14>=actual&&amount-actual<6/Q)
    checked++
  }
  const A=Array.from({length:64},()=>[3*Q/4,Q/2])
  const g=create(A)
  denied(()=>g.observe(0,0));denied(()=>g.end(1));denied(()=>create(A,'other'))
  g.begin();denied(()=>g.begin());denied(()=>g.summary())
  g.observe(1,3);denied(()=>g.observe(0,0));denied(()=>g.observe(1,64));denied(()=>g.end(0))
  g.end(1);g.begin();g.end(1)
  assert.equal(g.summary().dialogs,2)
  return {synthetic:true,prefixes,alternatives,checked}
}
module.exports={create,selftest}
if(require.main===module)console.log(JSON.stringify(selftest()))
