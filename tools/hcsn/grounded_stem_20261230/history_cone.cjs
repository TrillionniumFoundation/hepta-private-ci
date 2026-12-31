'use strict'
// A training-only projection. All decisions are integers. No test table is an input.
const a=require('node:assert/strict')
const Q=2**32,q=BigInt(Q),S=1n<<48n,K=4096
const indices=Array.from({length:64},(_,i)=>i)
const pair=f=>[f(0),f(1)],zeros=()=>Array(10).fill(0)
const sum=z=>z.reduce((s,x)=>s+x,0),size=W=>sum(W.map(r=>r[0]))
const abs=Math.abs,norm=z=>sum(z.map(abs)),bin=p=>Math.floor(p*10/Q)
const round=x=>Number(x.toFixed(9))
const floor=(x,d)=>x>=0n?x/d:-((-x+d-1n)/d)
const plus=(A,B)=>A.map((r,i)=>r.map((x,h)=>x+B[i][h]))
const minus=(A,B)=>A.map((r,i)=>r.map((x,h)=>x-B[i][h]))
const sign=x=>2*x>=Q
function check(T){
  a(T.length===64&&Number.isSafeInteger(4*Q*size(T)))
  for(const [n,x,y] of T)a([n,x,y].every(Number.isSafeInteger)&&n>=x&&x>=y&&y>=0)
}
function valid(p){
  return p.length===2&&p.every(Number.isSafeInteger)&&p[0]<Q&&p[0]>=p[1]&&p[1]>0
}
function anchors(W,base){
  const M=W.map(T=>{
    check(T)
    return pair(h=>{
      const r=zeros()
      for(const [i,[n]] of T.entries()){
        const p=base[i][h]
        r[bin(p)]+=n*p-Q*T[i][h+1]
      }
      return r
    })
  })
  const mixed=pair(h=>zeros().map((_,b)=>M.some(r=>r[h][b]>0)&&M.some(r=>r[h][b]<0)))
  return {W,M,mixed,base}
}
function validTable(T){a(T.length===64&&T.every(valid))}
// A common per-window upper bound on a mixture's calibration increment.
// A mixed reference bin is charged its displacement, not its observed gain.
function detail(env,P,abort=false){
  const {W,M,mixed,base}=env
  validTable(P)
  const actions=pair(h=>indices.flatMap(i=>{
    const p=P[i][h],u=base[i][h],d=BigInt(p-u)
    if(!d)return []
    const t=BigInt(p)
    return [{i,p,u,d,den:t*(q-t),sp:BigInt(u+p),from:bin(u),to:bin(p)}]
  }))
  let ok=true
  const byRow=[]
  for(let j=0;j<W.length;j++){
    const out=[]
    for(let h=0;h<2;h++){
      const D=zeros()
      let br=0n,log=0n,miss=0
      for(const {i,p,u,d,den,sp,from,to} of actions[h]){
        const r=W[j][i],n=r[0],x=r[1+h]
        if(!n)continue
        const y=BigInt(x)*q
        br+=d*(2n*y-BigInt(n)*sp)
        log+=floor(S*d*(y-BigInt(n*p)),den)
        miss+=(Number(sign(p))-Number(sign(u)))*(2*x-n)
        D[from]-=n*u-Q*x;D[to]+=n*p-Q*x
      }
      const R=M[j][h]
      let ece=0
      for(let b=0;b<10;b++)ece+=mixed[h][b]?abs(D[b]):abs(R[b]+D[b])-abs(R[b])
      if(log<0n||br<0n||miss<0||ece>0){
        if(abort)return false
        ok=false
      }
      out.push([log,br,BigInt(-ece),BigInt(miss)])
    }
    byRow.push(out)
  }
  return abort?true:{ok,byRow}
}
const grid=Array.from({length:13},(_,j)=>K>>j)
// First try a common step, then extend one address at a time, in index order.
// Both horizons use the same interpolation fraction. The grid is not a binary search.
function project(train,A,R,method){
  a(train.length>=(method==='omit'?2:1)&&['pool','omit','cone'].includes(method))
  validTable(A);validTable(R);train.forEach(check)
  const T=train.reduce(plus)
  const W=method==='pool'?[T]:method==='omit'?train.map(Z=>minus(T,Z)):train
  const env=anchors(W,A)
  const offered=indices.filter(i=>T[i][0]&&R[i].some((p,h)=>p!==A[i][h]))
  const steps=indices.map(()=>0),P=A.slice()
  const trial=(ids,k)=>{
    const t=P.slice()
    for(const i of ids)t[i]=pair(h=>Math.floor(((K-k)*A[i][h]+k*R[i][h])/K))
    if(!detail(env,t,true))return false
    for(const i of ids){steps[i]=k;P[i]=t[i]}
    return true
  }
  let common=0
  if(offered.length)for(const k of grid)if(trial(offered,k)){common=k;break}
  for(const i of offered)for(const k of grid){
    if(k<=common||trial([i],k))break
  }
  const cert=detail(env,P)
  a(cert.ok)
  const changed=offered.filter(i=>P[i].some((p,h)=>p!==A[i][h]))
  const gains=pair(h=>[0,1,2,3].map(l=>String(cert.byRow.map(r=>r[h][l]).reduce((x,y)=>x<y?x:y))))
  return {P,plan:{common,offered:offered.length,changed:changed.length,
    steps:changed.map(i=>[i,steps[i]]),mixed:env.mixed.map(v=>v.filter(Boolean).length),gains}}
}

const star=require('./star_score.cjs')
function build(train,raw){
  let state=train[0],w=Array.from({length:8},()=>[0,0,0,0]),t
  for(let i=1;i<train.length;i++){
    if(i>1)w=star.tune(t,w,train[i])
    state=plus(state,train[i]);t=star.experts(state)
  }
  const picks=w.map(z=>z.indexOf(Math.max(...z)))
  const num=x=>x.map(r=>r.map(Number))
  const v={adaptive:num(t[0].map((_,i)=>t[picks[i>>3]][i])),fixed8:num(t[1]),carry:num(t[3])}
  if(raw)v.transfer=raw.map((r,i)=>pair(h=>Number((24n*BigInt(r[h])+q*BigInt(state[i][1+h]))/(24n+BigInt(state[i][0])))))
  return v
}
function score(W,P,h){
  let log=0,br=0n,miss=0
  const b=zeros()
  for(const [i,[n]] of W.entries()){
    const x=W[i][1+h],p=P[i][h],u=BigInt(p)
    log-=x*Math.log(p/Q)+(n-x)*Math.log1p(-p/Q)
    br+=BigInt(n-x)*u*u+BigInt(x)*(q-u)**2n
    miss+=sign(p)?n-x:x
    b[bin(p)]+=n*p-Q*x
  }
  return {log,br,miss,ece:norm(b)}
}
function evaluate(W,A,P){
  check(W)
  const positions=size(W)
  let ok=positions>0,strict=ok
  const delta=pair(h=>{
    const u=score(W,A,h),v=score(W,P,h)
    ok=ok&&v.log<=u.log&&v.br<=u.br&&v.ece<=u.ece&&v.miss<=u.miss
    strict=strict&&v.log<u.log&&v.br<u.br
    return [round(v.log-u.log),round(Number(v.br-u.br)/Q**2),round((v.ece-u.ece)/Q),v.miss-u.miss]
  })
  const changed=pair(h=>sum(W.map(([n],i)=>P[i][h]===A[i][h]?0:n)))
  const flips=pair(h=>sum(W.map(([n],i)=>sign(P[i][h])===sign(A[i][h])?0:n)))
  const changedAny=sum(W.map(([n],i)=>P[i].some((v,h)=>v!==A[i][h])?n:0))
  return {positions,changed,changedAny,flips,delta,ok,strict:ok&&strict}
}
function methods(train,raw){
  const v=build(train,raw),out={}
  const cases=[['adaptive','fixed8'],['adaptive','carry'],['fixed8','carry']]
  if(raw)cases.push(['transfer','fixed8'])
  for(const [candidate,reference] of cases){
    const A=v[reference],R=v[candidate],id=candidate+'-'+reference
    const points={raw:{P:R}}
    for(const key of ['pool','omit','cone'])points[key]=project(train,A,R,key)
    out[id]={A,points}
  }
  return {v,out}
}
function summarize(run,panels){
  const rows={}
  for(const [id,{A,points}] of Object.entries(run.out)){
    rows[id]={}
    for(const [k,{P,plan}] of Object.entries(points)){
      rows[id][k]={...(plan?{plan}:{}),eval:Object.fromEntries(Object.entries(panels).map(([m,t])=>[m,evaluate(t,A,P)]))}
    }
  }
  return rows
}
function source(key){
  const vectors=require('./star_vectors.json')
  if(key==='doc2'){
    const d=require('./doc2_expand.cjs')()
    const docs=d.documents.filter(g=>g.domain!=='dmv')
    const panel=rows=>rows.map(x=>x.full).reduce(plus)
    const panels={primary:panel(docs),unseen:panel(docs.filter(x=>!x.seen)),overlap:panel(docs.filter(x=>x.seen))}
    for(const name of [...new Set(docs.map(g=>g.domain))].sort())panels[name]=panel(docs.filter(x=>x.domain===name))
    return {train:d.train.map(z=>z.full),raw:vectors.full.adaptive,panels,
      verify:require('./doc2_score.cjs').predict(d.train).predictions}
  }
  const d=require('./star_'+key+'.json')
  return {train:[d.initial,d.feedback,...d.windows.slice(0,-1).map(z=>z.all)],panels:{tail:d.windows.at(-1).all},verify:vectors[key]}
}

function split(train,raw,n){
  const fit=train.slice(0,-n),audit=train.slice(-n)
  a(fit.length>=2)
  const v=build(fit,raw),out={}
  const cases=[['adaptive','fixed8'],['adaptive','carry'],['fixed8','carry']]
  if(raw)cases.push(['transfer','fixed8'])
  for(const [candidate,reference] of cases){
    const A=v[reference],R=v[candidate]
    out[candidate+'-'+reference]={A,points:{raw:{P:R},cone:project(audit,A,R,'cone')}}
  }
  return {v,out}
}
function obstruction(train,v){
  const total=train.reduce(plus)
  return pair(h=>{
    let cells=0,touched=0,minimum=Infinity,unsupported=0,exceptions=0
    for(const [i,r] of total.entries()){
      const n=r[0],x=r[h+1],b=v.fixed8[i][h],s=Math.sign(v.adaptive[i][h]-b)
      if(!s)continue
      if(!n){unsupported++;continue}
      const penalty=n+2*s*(n*b-Q*x)
      a(Number.isSafeInteger(penalty))
      cells++;touched+=n;minimum=Math.min(minimum,penalty)
      if(penalty<=0)exceptions++
    }
    return {cells,touched,minimum:cells?minimum:null,unsupported,exceptions}
  })
}
function dist(train,W){
  const freq=T=>T.flatMap(([n,x,y])=>[n-x,x-y,y].map(z=>z/size(T)))
  const v=freq(W),family=train.map(freq)
  const gap=sum(v.map((x,i)=>Math.max(0,x-Math.max(...family.map(u=>u[i])))))
  return round(gap)
}
function threshold(A,P,train){
  // Radius in total variation derived from supporting witnesses. A uniform
  // floor on ECE margin survives loss of at most four times this TV radius.
  if(A.every((u,i)=>u.every((v,h)=>v===P[i][h])))return null
  const r=detail(anchors(train,A),P)
  a(r.ok)
  return pair(h=>Math.min(...r.byRow.map((z,i)=>Number(z[h][2])/(4*Q*size(train[i])))))
}
function final(key){
  const {train,raw,panels,verify}=source(key)
  const r=methods(train,raw)
  for(const [name,t] of Object.entries(r.v))a.deepEqual(t,verify[name])
  const obstructionAt=obstruction(train,r.v)
  a(obstructionAt.every(h=>h.exceptions===0&&h.unsupported===0&&h.cells>0))
  const report=summarize(r,panels)
  for(const [name,{A,points}] of Object.entries(r.out)){
    report[name].cone.radius=threshold(A,points.cone.P,train)
  }
  const outside=Object.fromEntries(Object.entries(panels).map(([n,t])=>[n,dist(train,t)]))
  const one=split(train,raw,1),two=split(train,raw,2)
  return {obstruction:obstructionAt,outside,reuse:report,
    separateOne:summarize(one,panels),separateTwo:summarize(two,panels)}
}

function trial(key){
  const {train,raw}=source(key)
  const out={}
  function entry(tag,policy,j){
    for(const [id,{A,points}] of Object.entries(policy.out)){
      const rows=(out[id]??={})
      for(const [name,{P}] of Object.entries(points)){
        const k=tag+'_'+name
        const v=evaluate(train[j],A,P)
        const t=(rows[k]??={rounds:0,positions:0,changed:0,strict:0,accepted:0,harm:0,
          lostPass:0,newPass:0,extraMiss:[0,0],worse:[0,0]})
        const original=evaluate(train[j],A,points.raw.P)
        t.rounds++
        t.positions+=v.positions
        t.changed+=v.changedAny
        t.accepted+=Number(v.changedAny>0)
        t.strict+=Number(v.strict)
        t.harm+=Number(!v.ok)
        t.lostPass+=Number(original.strict&&!v.strict)
        t.newPass+=Number(!original.strict&&v.strict)
        t.extraMiss=pair(h=>t.extraMiss[h]+v.delta[h][3])
        t.worse=pair(h=>t.worse[h]+Number(v.delta[h][2]>0))
      }
    }
  }
  for(let j=2;j<train.length;j++){
    const closed=train.slice(0,j)
    entry('reuse',methods(closed,raw),j)
    if(j>=3)entry('one',split(closed,raw,1),j)
    if(j>=4)entry('two',split(closed,raw,2),j)
  }
  return out
}
// Two generators are individually better, but mixture calibration is worse.
function synthetic(){
  const tab=()=>indices.map(()=>[0,0,0])
  const b=indices.map(()=>[9*Q/16,Q/4]),P=b.map(r=>r.slice())
  P[0][0]=17*Q/32;P[1][0]=37*Q/64
  const v=tab(),u=tab()
  v[0]=[16,8,4];u[1]=[16,10,4]
  const separate=[v,u].map(M=>evaluate(M,b,P).delta[0])
  const combined=evaluate(plus(v,u),b,P).delta[0]
  a(separate.every(r=>r[0]<0&&r[1]<0&&r[2]<0&&r[3]===0))
  a.equal(combined[2],0.25)
  a.equal(detail(anchors([v,u],b),P).ok,false)
  const gate=project([v,u],b,P,'cone')
  a.deepEqual(gate.P,b)
  return {separate,combined,veto:true}
}

function verifyMixtures(key){
  const {train,raw}=source(key)
  const cases=[methods(train,raw),split(train,raw,1),split(train,raw,2)]
  let checks=0,nontrivial=0
  for(const [k,entry] of cases.entries())for(const {A,points} of Object.values(entry.out)){
    for(const [name,{P}] of Object.entries(points)){
      if(name==='raw')continue
      const W=k?train.slice(-k):name==='cone'?train:name==='omit'?train.map(w=>minus(train.reduce(plus),w)):[train.reduce(plus)]
      const env=anchors(W,A),stats=detail(env,P)
      a(stats.ok)
      for(let s=0;s<8;s++){
        const r=W.map((_,i)=>name==='omit'?Number(i===s%W.length||(3*i+7*s)%9<4):1+((i+7)*(s+11)*13+i*i)%5)
        const T=W.map((t,i)=>t.map(z=>z.map(x=>x*r[i]))).reduce(plus)
        check(T)
        for(let h=0;h<2;h++){
          const u=score(T,A,h),v=score(T,P,h)
          const bound=l=>stats.byRow.reduce((z,row,i)=>z+BigInt(r[i])*row[h][l],0n)
          a(u.log-v.log>=Number(bound(0))/Number(S)-1e-7)
          a.equal(u.br-v.br,bound(1));a(BigInt(u.ece-v.ece)>=bound(2))
          a.equal(BigInt(u.miss-v.miss),bound(3))
          checks++;nontrivial+=Number(u.br>v.br)
        }
      }
    }
  }
  return {checks,nontrivial}
}
function run(){
  const out={synthetic:synthetic()}
  for(const key of ['full','finished','doc2'])out[key]={...final(key),online:trial(key),mixtures:verifyMixtures(key)}
  return out
}
module.exports={project,build,run}
if(require.main===module)console.log(JSON.stringify(run()))
