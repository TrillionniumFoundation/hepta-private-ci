"use strict"
// One high-volume address per source, horizon and window. The second
// coordinate stays fixed on that address; any joint action stays nested.
const assert=require("node:assert/strict")
const D=require("./budget_dual.cjs")
const {L,init,propose,teach}=require("./meta_choice.cjs")
const {Q,S}=D
const near=q=>2n*q>=Q
const bin=x=>Number(10n*x/Q)
const pair=f=>[f(0),f(1)]
const round=x=>Number(x.toFixed(9))
function pick(A,R,feed,caps,h){
  let selected=null
  for(let i=0;i<32;i++){
    const a=A[i][h],p=near(a)?Q/2n-1n:Q/2n,n=feed[i][0],m=caps[i]
    if(m<=32||near(a)===near(R[i][h]))continue
    if(h===0?p<A[i][1]:p>A[i][0])continue
    const merit=(2*feed[i][h+1]-n)*(near(p)?1:-1)
    if(merit<=0)continue
    const score=m*merit
    if(!selected||score*selected.count>selected.score*n)selected={i,a,p,m,score,count:n}
  }
  return selected
}
function offers(d){
  const A=L.table(d.initial).map(row=>row.map(BigInt))
  let state=d.initial,w=init(),f=d.feedback
  return d.windows.map((z,j)=>{
    const caps=f.map(r=>j?r[0]:Math.floor(r[0]/2))
    const proposal=propose(state,f,w)
    const R=proposal.q.map(row=>row.map(BigInt))
    const chosen=pair(h=>pick(A,R,f,caps,h))
    if(chosen.every(Boolean))assert(chosen[0].i!==chosen[1].i)
    assert.deepEqual(caps,z.caps)
    const out=chosen.map((u,h)=>{
      if(!u)return null
      const {i}=u,n=z.first[i][0],x=z.first[i][h+1]
      assert(n===Math.min(caps[i],z.all[i][0])&&n>=x&&x>=0)
      const P=A[i].slice();P[h]=u.p
      assert(P[0]>=P[1]&&P[1]>0n&&P[0]<Q)
      return {...u,n,x,j,A:A[i],P,h}
    })
    if(j<6){w=teach(state,f,w,z.all).after;state=proposal.next;f=z.all}
    return out
  })
}

const abs=x=>x<0n?-x:x
const norm=v=>v.reduce((a,x)=>a+abs(x),0n)
const floor=(x,y)=>x>=0n?x/y:-((-x+y-1n)/y)
const zero=()=>({d:Array(10).fill(0n),nll:0n,brier:0n,t:0,saved:0,natural:0})
function edge(o){
  const {a,p}=o,i=bin(a),j=bin(p),v=p-a
  assert(i!==j&&near(p)!==near(a)&&a>0n&&a<Q&&p>0n&&p<Q)
  const n=[floor(-S*v,Q-p),floor(S*v,p)],b=[-v*(a+p),v*(2n*Q-a-p)]
  const signs=[]
  for(const r of [-1n,1n])for(const s of [-1n,1n]){
    const c0=s*p-r*a,c1=c0+Q*(r-s)
    signs.push({r,s,c:c0>c1?c0:c1})
  }
  return {...o,i0:i,i1:j,ncredit:n,bcredit:b,signs,dir:p>a?1:-1,
    weight:[Math.log(Number(Q-a)/Number(Q-p)),Math.log(Number(a)/Number(p))]}
}
function book(g,e,t,x){
  assert(0<=x&&x<=t&&Number.isSafeInteger(t)&&Number.isSafeInteger(x))
  const T=BigInt(t),X=BigInt(x),d=g.d.slice()
  d[e.i0]+=Q*X-T*e.a;d[e.i1]+=T*e.p-Q*X
  const credit=r=>(T-X)*r[0]+X*r[1]
  return {d,nll:g.nll+credit(e.ncredit),brier:g.brier+credit(e.bcredit),
    t:g.t+t,saved:g.saved+e.dir*(2*x-t),
    natural:g.natural+(t-x)*e.weight[0]+x*e.weight[1]}
}
function capacity(g,e,B=32n){
  const o=g.d[e.i0],v=g.d[e.i1],rest=norm(g.d)-abs(o)-abs(v)
  let k=B
  function limit(left,cost){
    assert(left>=0n)
    if(cost>0n&&left/cost<k)k=left/cost
  }
  for(const {r,s,c} of e.signs)limit(B*Q-rest-r*o-s*v,c)
  for(const x of e.ncredit)limit(256n*S+g.nll,-x)
  for(const x of e.bcredit)limit(32n*Q*Q+g.brier,-x)
  if(e.lossCap!==undefined)limit(BigInt(e.lossCap+g.saved),1n)
  return Number(k)
}
function choose(n,x){
  if(x<0||x>n)return 0n
  let y=1n
  for(let i=1;i<=Math.min(x,n-x);i++)y=y*BigInt(n-i+1)/BigInt(i)
  return y
}
function newPath(g){return {g,w:1n,b:0n,lo:0,hi:0,stop:false}}
function join(m,key,r){
  const old=m.get(key)
  if(!old){m.set(key,r);return}
  assert(Math.abs(old.g.natural-r.g.natural)<1e-9)
  old.w+=r.w;old.b+=r.b
  old.lo=Math.min(old.lo,r.lo);old.hi=Math.max(old.hi,r.hi)
}
const key=r=>[r.stop,r.g.t,r.g.saved,r.g.nll,r.g.brier,...r.g.d].join(",")
function mult(r,c){return {...r,w:r.w*c,b:r.b*c}}
function follow(r,q){
  return {g:q.g,w:r.w*q.w,b:r.b*q.w+q.b*r.w,lo:r.lo+q.lo,hi:r.hi+q.hi,stop:q.stop}
}
const total=r=>r.reduce((a,z)=>a+z.w,0n)
// First-arrival aggregate is an evaluation constraint, never an input to capacity.
// mode 0 = settle only once per window. mode -1 = old whole address rule.
function segment(g,e,mode,B=32n){
  const {m,n,x}=e,rows=Array.from({length:n+1},()=>new Map()),ends=[]
  assert(n<=m&&x<=n&&x>=0)
  rows[0].set(0,newPath(g))
  let visited=0,maxWidth=0
  for(let t=0;t<=n;t++){
    const row=rows[t]
    assert(row.size<=Number(B)+1)
    maxWidth=Math.max(maxWidth,row.size)
    for(const [y,r] of row){
      visited++
      const k=capacity(r.g,e,B)
      let allow=Math.min(m-t,k)
      if(mode>0)allow=Math.min(allow,mode)
      else if(t>0||mode<0&&k<m)allow=0
      if(t===n||allow===0){
        const z=mult(r,choose(n-t,x-y))
        z.stop=mode>0&&t<n
        assert(z.w>0n)
        ends.push(z);continue
      }
      const d=Math.min(n-t,allow),lo=Math.max(0,x-y-(n-t-d)),hi=Math.min(d,x-y)
      for(let u=lo;u<=hi;u++){
        const c=choose(d,u)
        join(rows[t+d],y+u,{g:book(g,e,t+d,y+u),w:r.w*c,b:(r.b+r.w)*c,
          lo:r.lo+1,hi:r.hi+1,stop:false})
      }
    }
    rows[t]=null
  }
  assert.equal(total(ends),choose(n,x))
  return {ends,visited,maxWidth}
}
function lane(es,mode){
  let paths=[newPath(zero())],count=1n,visited=0,maxWidth=0
  const trace=[]
  for(const e of es){
    const merged=new Map(),C=choose(e.n,e.x)
    const begin=paths.filter(r=>!r.stop)
    if(mode>0)assert(begin.length<=1)
    for(const r of paths){
      if(r.stop){join(merged,key(r),mult(r,C));continue}
      const o=segment(r.g,e,mode)
      visited+=o.visited;maxWidth=Math.max(maxWidth,o.maxWidth)
      for(const z of o.ends)join(merged,key(z),follow(r,z))
    }
    count*=C;paths=[...merged.values()]
    assert.equal(total(paths),count)
    if(mode>0)trace.push([e.j+1,begin.length?capacity(begin[0].g,e):null,
      ratio(total(paths.filter(r=>!r.stop)),count)])
  }
  return {paths,trace,visited,maxWidth}
}
function ratio(x,y){return Number(x*(10n**16n)/y)*1e-16}

function profile(result,base){
  const {paths,visited,maxWidth,trace}=result
  const count=total(paths),summary={}
  for(const r of paths){
    const g=r.g
    const ece=norm(base.map((x,i)=>x+g.d[i]))-norm(base)
    assert(ece<=norm(g.d)&&norm(g.d)<=32n*Q)
    assert(g.nll>=-256n*S&&g.brier>=-32n*Q*Q)
    assert(g.natural<=-Number(g.nll)/Number(S)+1e-9)
    r.metrics={changed:g.t,errors:-g.saved,nll:g.natural,
      brier:-Number(g.brier)/Number(Q*Q),ece:Number(ece)/Number(Q),
      logBound:-Number(g.nll)/Number(S),eceBound:Number(norm(g.d))/Number(Q)}
  }
  for(const k of Object.keys(paths[0].metrics)){
    const vals=paths.map(r=>r.metrics[k])
    const avg=paths.reduce((s,r)=>s+ratio(r.w,count)*r.metrics[k],0)
    summary[k]=[Math.min(...vals),Math.max(...vals),avg].map(round)
  }
  summary.batches=[Math.min(...paths.map(r=>r.lo)),Math.max(...paths.map(r=>r.hi)),
    round(ratio(paths.reduce((s,r)=>s+r.b,0n),count))]
  return {summary,trace,visited,maxWidth,terminals:paths.length}
}
function residual(d,h){
  const A=L.table(d.initial)
  const v=zero().d
  for(const z of d.windows)z.all.forEach((r,i)=>{
    const a=BigInt(A[i][h])
    v[bin(a)]+=a*BigInt(r[0])-Q*BigInt(r[h+1])
  })
  return v
}
function equivalent(a,b){
  const hist=x=>x.paths.map(r=>key(r)+":"+r.w).sort()
  assert.deepEqual(hist(a),hist(b))
}
function run(data,verify=true){
  const byDomain={},all=[]
  for(const [name,d] of Object.entries(data)){
    const o=offers(d)
    byDomain[name]=pair(h=>{
      const es=o.map(z=>z[h]).filter(Boolean).map(edge),base=residual(d,h)
      const selected=es.map(e=>[e.j+1,e.i,e.m,e.n,e.x,Number(e.a),Number(e.p)])
      const rules={}
      const repeated=lane(es,32)
      for(const [name,mode] of Object.entries({whole:-1,once:0,serial:1,eight:8,adaptive:32})){
        const v=mode===32?repeated:lane(es,mode)
        if(mode===1||mode===8)equivalent(v,repeated)
        rules[name]=profile(v,base)
      }
      for(const lossCap of [1,4,8,16]){
        const v=lane(es.map(e=>({...e,lossCap})),32)
        rules["cap"+lossCap]=profile(v,base)
        assert(rules["cap"+lossCap].summary.errors[1]<=lossCap)
        const one=lane(es.map(e=>({...e,lossCap})),0)
        rules["onceCap"+lossCap]=profile(one,base)
        assert(rules["onceCap"+lossCap].summary.errors[1]<=lossCap)
      }
      if(verify)checkLedger(es)
      assert.deepEqual(rules.whole.summary.changed,[0,0,0])
      const out={selected,rules}
      all.push({h,...out})
      return out
    })
  }
  const byHorizon=pair(h=>{
    const rows=all.filter(a=>a.h===h)
    const selected=rows.flatMap(r=>r.selected)
    const out={offers:selected.length,first:selected.reduce((s,r)=>s+r[3],0)}
    for(const k of Object.keys(rows[0].rules)){
      const entries=rows.map(r=>r.rules[k].summary),v={}
      for(const m of Object.keys(entries[0]))v[m]=[0,1,2].map(i=>round(entries.reduce((s,r)=>s+r[m][i],0)))
      out[k]=v
    }
    return out
  })
  return {byHorizon,byDomain}
}

// Replay a canonical feasible order against the old 1024-sign, two-horizon ledger.
// This is a test order, not a recovered conversation order.
function checkLedger(es){
  const f=x=>[x,x]
  const a=D.ledger({nll:f(256n*S),brier:f(32n*Q*Q),ece:f(32n*Q)})
  let g=zero()
  for(const e of es){
    let t=0
    while(t<e.n){
      const c=capacity(g,e)
      assert.equal(BigInt(c),a.maxCount(e.A,e.P,1000n))
      if(!c)return
      const k=Math.min(c,e.m-t),d=Math.min(k,e.n-t)
      const hits=Math.floor(e.x*(t+d)/e.n)-Math.floor(e.x*t/e.n)
      // A nested hit pair with the selected marginal. The untouched coordinate
      // contributes zero regardless of the other marginal.
      const batch=a.open([e.A],[e.P],[k])
      const ticket=batch.take(0,d)
      batch.close()
      ticket.settle(hits,hits)
      g=book(g,e,d,hits);t+=d
      const v=a.snapshot().available
      assert.equal(v.nll[e.h],256n*S+g.nll)
      assert.equal(v.brier[e.h],32n*Q*Q+g.brier)
      assert.equal(v.ece[e.h],32n*Q-norm(g.d))
    }
  }
}
// Independent enumeration: for each prefix count k, all hit counts 0..k
// are feasible adversarial continuations.
function brute(g,e,B){
  for(let k=1;k<=Number(B)+1;k++){
    for(let y=0;y<=k;y++){
      const z=book(g,e,k,y)
      if(norm(z.d)>B*Q||z.nll< -256n*S||z.brier< -32n*Q*Q||
          e.lossCap!==undefined&&z.saved< -e.lossCap)return k-1
    }
  }
  throw Error("cross-bin ceiling")
}
function walk(e,bits,width,B,check=false){
  let g=zero(),t=0,b=0
  while(t<bits.length){
    const k=capacity(g,e,B)
    if(check)assert.equal(brute(g,e,B),k)
    if(!k)break
    const d=Math.min(width,k,bits.length-t)
    let y=0
    for(let i=0;i<d;i++)y+=bits[t+i]
    g=book(g,e,d,y)
    t+=d;b++
  }
  return {...newPath(g),b:BigInt(b),lo:b,hi:b,stop:t<bits.length}
}
function test(){
  const up={a:Q/2n-1n,p:Q/2n},down={p:up.a,a:5n*Q/8n}
  let count=0
  for(const o of [up,down])for(const B of [1n,2n,4n])for(const lossCap of [undefined,1,3]){
    const n=9,e=edge({...o,n,m:100,lossCap})
    const bruteEnds=Array.from({length:n+1},()=>new Map())
    for(let i=0;i<(1<<n);i++){
      const bits=Array.from({length:n},(_,k)=>i>>k&1)
      const y=bits.reduce((a,v)=>a+v,0)
      const a=walk(e,bits,32,B,true),b=walk(e,bits,1,B)
      assert.equal(key(a),key(b))
      join(bruteEnds[y],key(a),a)
      count++
    }
    for(let x=0;x<=n;x++){
      const z=segment(zero(),{...e,x},32,B)
      assert.deepEqual([...bruteEnds[x].values()].map(r=>[key(r),r.w,r.b,r.lo,r.hi].join(";")).sort(),
        z.ends.map(r=>[key(r),r.w,r.b,r.lo,r.hi].join(";")).sort())
    }
  }
  const e=edge(up),n=4096,pattern=f=>Array.from({length:n},(_,i)=>f(i))
  const worlds=[pattern(i=>i%2),pattern(i=>+(i<n/2)),pattern(i=>+(i>=n/2))]
  const examples=worlds.map(bits=>{
    const z=walk(e,bits,32,32n)
    return [z.g.t,-z.g.saved,z.lo]
  })
  assert.equal(examples[0][0],n)
  assert.equal(examples[1][0],31)
  assert.equal(capacity(zero(),edge({...up,lossCap:0})),0)
  // Test artificial near-exhaustion independently for each of the other ledgers.
  for(const field of ["nll","brier"]){
    const g=zero(),f=field==="nll"?S:Q*Q
    g[field]=-(field==="nll"?256n:32n)*f
    assert.equal(capacity(g,e),0)
    assert.equal(brute(g,e,32n),0)
  }
  return {exhaustive:count,examples}
}
module.exports={run,test,capacity,edge,zero,book,offers}
if(require.main===module)console.log(JSON.stringify({test:test(),...run(require("./budget_counts.json"))}))
