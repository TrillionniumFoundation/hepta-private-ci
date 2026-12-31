'use strict'
// Independent panel audit. Only published aggregate counts enter this module.
const assert=require('node:assert/strict')
const Q=2**32,q=BigInt(Q),bins=()=>Array(10).fill(0)
const pair=f=>[f(0),f(1)]
const sum=v=>v.reduce((s,x)=>s+x,0),abs=Math.abs
const round=x=>Number(x.toFixed(10)),norm=v=>sum(v.map(abs))
const targets={source:['sourceParent','source8'],adaptive:['hold','carry','fixed8'],
  transfer:['source','carry','fixed8','adaptive','transfer8']}
const keys=Object.entries(targets).flatMap(([a,v])=>v.map(b=>[a,b]))
function verifyTable(t){
  assert.equal(t.length,64)
  for(const v of t){
    const [n,x,y]=v
    assert(v.length===3&&v.every(Number.isSafeInteger)&&n>=x&&x>=y&&y>=0)
  }
}
function residual(P,h,t){
  const r=bins(),m=bins()
  for(let i=0;i<64;i++){
    const p=P[i][h],n=t[i][0],x=t[i][h+1],b=Math.floor(p*10/Q)
    assert(P[i].every(Number.isSafeInteger)&&Q>P[i][0]&&P[i][0]>=P[i][1]&&P[i][1]>0)
    r[b]+=p*n-Q*x;m[b]+=n
  }
  return {r,m}
}
function state(rows){
  const total=bins()
  for(const g of rows)for(let b=0;b<10;b++)total[b]+=g.r[b]
  return {total,rows,p:norm(total)}
}
function witness(st,N){
  let w=0,unstable=0
  for(const {r} of st.rows){
    let changed=false
    for(let b=0;b<10;b++){
      const sign=Math.sign(st.total[b]-r[b])
      w+=r[b]*sign
      if(sign!==Math.sign(st.total[b]))changed=true
    }
    if(changed)unstable++
  }
  assert(w<=st.p&&Number.isSafeInteger(w))
  const noise=sum(bins().map((_,b)=>Math.sqrt(sum(st.rows.map(v=>v.m[b]**2)))))/(2*N)
  return {plugin:round(st.p/Q/N),leaveSign:round(w/Q/N),gap:round((st.p-w)/Q/N),
    unstable,conditionalBiasLimit:round(noise)}
}
function drop(A,B,ids){
  let d=0
  for(let b=0;b<10;b++){
    let u=A.total[b],v=B.total[b]
    for(const i of ids){u-=A.rows[i].r[b];v-=B.rows[i].r[b]}
    d+=abs(u)-abs(v)
  }
  return d
}
// Exact signs and extrema of the leave-one-document-out event-weighted gap.
// No jackknife independence claim. A missing event cannot be used as a zero.
function leave(A,B,sizes){
  const N=sum(sizes),G=sizes.length
  if(G<2)return null
  const signs=[0,0,0]
  let lo=null,hi=null
  const less=(x,y)=>BigInt(x[0])*BigInt(y[1])<BigInt(y[0])*BigInt(x[1])
  for(let i=0;i<G;i++){
    const r=[drop(A,B,[i]),N-sizes[i]]
    signs[1+Math.sign(r[0])]++
    if(!lo||less(r,lo))lo=r
    if(!hi||less(hi,r))hi=r
  }
  const value=x=>round(x[0]/Q/x[1])
  return {range:[value(lo),value(hi)],signs}
}
// Extremal signed difference of ECE NUMERATORS after deleting up to k groups.
// Two comparator witnesses per candidate direction. Never treat an upper bound
// as an attained reversal. Leave at least one nonempty document.
function upper(A,B,K){
  const G=A.rows.length
  assert(G>K&&K>0)
  let upper=-Infinity,lower=A.p-B.p
  const fixed=B.total.map(Math.sign)
  const dot=(s,x)=>{let a=0;for(let b=0;b<10;b++)a+=s[b]*x[b];return a}
  const old=B.rows.map(v=>dot(fixed,v.r))
  const active=bins().map((_,i)=>i).filter(b=>A.rows.some(v=>v.r[b]!==0))
  const s=bins()
  for(let mask=0;mask<(1<<active.length);mask++){
    active.forEach((b,j)=>{s[b]=(mask>>j)&1?1:-1})
    const row=A.rows.map(v=>dot(s,v.r))
    let best=Infinity
    for(let mode=0;mode<2;mode++){
      let bound=0
      const ids=[],values=[]
      for(let g=0;g<G;g++){
        const v=row[g]-(mode?dot(s,B.rows[g].r):old[g])
        bound+=v
        if(v>=0||ids.length===K&&v>=values[K-1])continue
        let i=0
        while(i<ids.length&&v>=values[i])i++
        values.splice(i,0,v);ids.splice(i,0,g)
        if(ids.length>K){ids.pop();values.pop()}
      }
      best=Math.min(best,bound-sum(values))
      lower=Math.max(lower,drop(A,B,ids))
    }
    upper=Math.max(upper,best)
  }
  assert(lower<=upper&&Number.isSafeInteger(upper))
  return [lower,upper]
}
function profile(A,B,sizes){
  const d=A.p-B.p,N=sum(sizes),k=Math.min(5,sizes.length-1)
  const a={delta:round(d/Q/N),q32:d,leave:leave(A,B,sizes)}
  if(k){
    const [l,u]=upper(A,B,k),[r,v]=upper(B,A,k)
    a.delete={k,minQ:[-v,-r],maxQ:[l,u]}
  }
  return a
}

// Jointly remove the same subset from every prediction. Only aggregate
// sign counts and extremal differences are kept; there are no document IDs.
function exhaustive(all,sizes,K,pairs){
  const G=sizes.length
  assert(G>K)
  const states=Object.values(all).flat().map(x=>({...x,v:x.total.slice(),norm:x.p}))
  const ids=Object.keys(all)
  const work=keys.flatMap(([a,b])=>pair(h=>{
    const t=pairs[a+'-'+b][h],x=states[2*ids.indexOf(a)+h],y=states[2*ids.indexOf(b)+h]
    t.exact={signs:Array.from({length:K+1},()=>[0,0,0]),minQ:t.q32,maxQ:t.q32}
    return {x,y,t}
  }))
  let count=0
  const pass=Object.fromEntries(Object.keys(targets).map(k=>[k,Array(K+1).fill(0)]))
  function step(start,d){
    count++
    for(const z of states)z.norm=norm(z.v)
    for(const {x,y,t} of work){
      const delta=x.norm-y.norm,u=t.exact
      u.signs[d][Math.sign(delta)+1]++
      u.minQ=Math.min(u.minQ,delta)
      u.maxQ=Math.max(u.maxQ,delta)
    }
    for(const [a,others] of Object.entries(targets)){
      const x=2*ids.indexOf(a)
      if(others.every(b=>{
        const y=2*ids.indexOf(b)
        return states[x].norm<=states[y].norm&&states[x+1].norm<=states[y+1].norm
      }))pass[a][d]++
    }
    if(d===K)return
    for(let i=start;i<G;i++){
      for(const z of states)for(let j=0;j<10;j++)z.v[j]-=z.rows[i].r[j]
      step(i+1,d+1)
      for(const z of states)for(let j=0;j<10;j++)z.v[j]+=z.rows[i].r[j]
    }
  }
  step(0,0)
  let ways=1,C=1
  for(let i=1;i<=K;i++){C=C*(G+1-i)/i;ways+=C}
  assert.equal(ways,count)
  for(const {t} of work){
    const {maxQ,minQ,signs}=t.exact
    assert.deepEqual(signs[1],t.leave.signs)
    assert(minQ>=t.delete.minQ[0]&&maxQ<=t.delete.maxQ[1])
    if(K===t.delete.k)assert(minQ<=t.delete.minQ[1]&&maxQ>=t.delete.maxQ[0])
  }
  return {K,count,eceOnlyPass:pass}
}

function makePanel(docs,field,tables,expected,detail){
  const n=docs.map(d=>sum(d[field].map(v=>v[0]))),N=sum(n),sizes=n.filter(Boolean)
  assert.equal(expected[field],N)
  if(!N){assert(!expected.scores[field]);return null}
  // An exact integer bound covers every signed projection, subtraction and removal.
  assert(Number.isSafeInteger(4*N*Q))
  const t=Array.from({length:64},(_,i)=>[0,1,2].map(h=>sum(docs.map(g=>g[field][i][h]))))
  const all={},profiles={}
  for(const [model,P] of Object.entries(tables)){
    all[model]=pair(h=>{
      const v=state(docs.filter((_,i)=>n[i]).map(g=>residual(P,h,g[field])))
      const check=residual(P,h,t)
      assert.deepEqual(v.total,check.r)
      let B=0n,miss=0,ll=0
      for(const [i,r] of t.entries()){
        const m=r[0],x=r[h+1],z=BigInt(P[i][h]),u=Number(z)/Q
        B+=BigInt(x)*(q-z)**2n+BigInt(m-x)*z*z
        miss+=u>=0.5?m-x:x
        ll-=x*Math.log(u)+(m-x)*Math.log1p(-u)
      }
      assert.deepEqual([Number(ll.toFixed(9)),Number(B)/(Q*Q),v.p/Q,miss],expected.scores[field][model][h])
      return v
    })
    if(detail)profiles[model]=all[model].map(x=>witness(x,N))
  }
  const out={N,nonempty:sizes.length,maxGroup:Math.max(...sizes),
    effectiveWeightCount:round(N*N/sum(sizes.map(x=>x*x)))}
  if(detail){
    out.models=profiles
    out.pairs=Object.fromEntries(keys.map(([x,y])=>[x+'-'+y,pair(h=>profile(all[x][h],all[y][h],sizes))]))
    if(sizes.length>=2)out.enumeration=exhaustive(all,sizes,Math.min(sizes.length-1,sizes.length<=25?5:2),out.pairs)
  }
  return out
}
function groups(data){
  const v=data.documents,p=v.filter(x=>x.domain!=='dmv')
  const g={primary:p,unseen:p.filter(x=>!x.seen),overlap:p.filter(x=>x.seen),all:v}
  for(const domain of [...new Set(v.map(x=>x.domain))].sort())g['domain_'+domain]=v.filter(x=>x.domain===domain)
  return g
}
function run(data,scored){
  const {predict}=require('./doc2_score.cjs')
  const {predictions,trace}=predict(data.train)
  assert.deepEqual(trace,scored.trace)
  assert.deepEqual(data.counts,[3474,661])
  const g=groups(data)
  assert.equal(sum(g.all.map(d=>d.n)),661)
  assert.equal(g.all.filter(d=>d.seen).length,data.common_docs)
  for(const d of g.all){
    verifyTable(d.full);verifyTable(d.unique)
    verifyTable(d.full.map((r,i)=>r.map((x,h)=>x-d.unique[i][h])))
  }
  const partitions={}
  let scores=0
  for(const [name,docs] of Object.entries(g)){
    const old=scored.partitions[name],detail=name==='primary'||name==='unseen'
    assert.equal(old.docs,docs.length)
    assert.equal(old.dialogs,sum(docs.map(g=>g.n)))
    const same=docs.every(v=>v.full.every((r,i)=>r.every((x,j)=>x===v.unique[i][j])))
    const full=makePanel(docs,'full',predictions,old,detail)
    const dedup=makePanel(docs,'unique',predictions,old,detail&&!same)
    if(same)assert.deepEqual(old.scores.full,old.scores.unique)
    scores+=Number(!!full)+Number(!!dedup)
    partitions[name]={docs:docs.length,dialogs:old.dialogs,full,unique:same&&full?'same':dedup}
  }
  return {comparisons:keys.length,checkedVectors:scores*Object.keys(predictions).length*2,partitions}
}
function test(){
  // Exact enumeration with dependent labels inside a document. One opportunity
  // per dialogue; the two near-horizon indicators are complements.
  let m=1n,total=0n,loss=0n,wrong=0n
  for(let i=0;i<=100;i++){
    const w=m*3n**BigInt(100-i),error=BigInt(abs(i-25))
    total+=w;loss+=w*error
    if(64n*error>100n)wrong+=w
    m=m*BigInt(100-i)/BigInt(i+1)
  }
  assert.equal(total,4n**100n)
  const example={groups:100,population:[0,1/64],pluginMean:[round(Number(loss)/Number(total)/100),1/64],
    oppositeRanking:round(Number(wrong)/Number(total))}
  // Artificial ten-bin residual tables, not a simulation of the source.
  let enumerated=0,tight=0
  for(let seed=1;seed<=15;seed++){
    let z=seed
    function sample(){
      z=(Math.imul(1664525,z)+1013904223)>>>0;return z
    }
    const docs=Array.from({length:7},()=>Array.from({length:4},()=>sample()>>>31))
    const make=()=>{const p=Array.from({length:4},()=>1+sample()%(Q-1))
      return state(docs.map(y=>{const r=bins(),m=bins()
        y.forEach((v,i)=>{const b=Math.floor(10*p[i]/Q);r[b]+=p[i]-v*Q;m[b]++})
        return {r,m}}))}
    const A=make(),B=seed===1?A:make()
    for(const v of [A,B])witness(v,28)
    for(let k=1;k<=5;k++)for(const [a,b] of [[A,B],[B,A]]){
      const [l,u]=upper(a,b,k)
      let exact=-Infinity
      for(let i=0;i<128;i++){
        const ids=[]
        for(let j=0;j<7;j++)if((i>>j)&1)ids.push(j)
        if(ids.length<=k){exact=Math.max(exact,drop(a,b,ids));enumerated++}
      }
      assert(l<=exact&&exact<=u)
      tight+=Number(l===u)
    }
  }
  assert(tight>0&&tight<150)
  return {example,enumerated,certificates:150,tight}
}
module.exports={test,run}
if(require.main===module){
  const t=test()
  if(process.argv[2]==='--selftest')console.log(JSON.stringify(t))
  else{
    const d=require('./doc2_expand.cjs')(),results=require('./doc2_scores.json')
    console.log(JSON.stringify({test:t,...run(d,results)}))
  }
}
