'use strict'
// ABCD v1.1: no upstream data files, learned weights or external modules.
// Only preaggregated train and dev tables are accepted by plan().
const crypto=require('node:crypto')
const protocol='ABCD-v1.1-dev-gate-Q32-clipped-exact-v2'
const sha=x=>crypto.createHash('sha256').update(x).digest('hex')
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
  for(const v of T){
    const [n,x,y]=v
    a(Array.isArray(v)&&v.length===3&&v.every(Number.isSafeInteger)&&n>=x&&x>=y&&y>=0)
  }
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

// Eight lexical contexts, four progress ranges, two child cues.
// This is the hand-specified prior only. No fitted patch is imported.
const successes=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]]
const names=['fixed24','fixed8','fixed72','carry']
function clipCount(){
  return Object.fromEntries(['parent',...names.slice(0,3)].map(k=>[k,pair(()=>[0,0])]))
}
function clip(v,h,c){
  if(v<1){c[h][0]++;return 1}
  if(v>=Q){c[h][1]++;return Q-1}
  return v
}
function parent(T,c){
  check(T)
  const rows=Array.from({length:32},(_,i)=>T[2*i].map((x,h)=>x+T[2*i+1][h]))
  return rows.map(([m,x,y],i)=>{
    const c=i>>2,group=rows.slice(c*4,c*4+4),n=size(group)
    const prior=12n
    const v=pair(h=>{
      const initial=BigInt(successes[h][c]),g=BigInt(sum(group.map(r=>r[h+1])))
      const numerator=24n*(16n*initial+prior*g)+BigInt(h?y:x)*prior*BigInt(16+n)
      const denominator=prior*BigInt(16+n)*BigInt(24+m)
      return clip(Number((q*numerator)/denominator),h,c.parent)
    })
    a(valid(v))
    return v
  })
}
function experts(T,c){
  const P=parent(T,c)
  return [24n,8n,72n,0n].map((m,k)=>T.map(([n,x,y],i)=>{
    const p=P[i>>1]
    const v=m?pair(h=>clip(Number((m*BigInt(p[h])+q*BigInt(h?y:x))/(m+BigInt(n))),h,c[names[k]])):p
    a(valid(v))
    return v
  }))
}
const newWeights=()=>Array.from({length:8},()=>[0,0,0,0])
function tune(E,w,T){
  return w.map((row,c)=>{
    const ids=indices.slice(8*c,8*c+8)
    const n=sum(ids.map(i=>T[i][0]))
    const cost=E.map(P=>pair(h=>ids.reduce((v,i)=>{
      const p=BigInt(P[i][h]),m=BigInt(T[i][0]),x=BigInt(T[i][h+1])
      return v+(m-x)*p*p+x*(q-p)**2n
    },0n)))
    const beats=(x,y)=>Number(x[0]<y[0]&&x[1]<y[1])
    return row.map((x,k)=>{
      const votes=n<16?0:sum(cost.map(r=>beats(cost[k],r)-beats(r,cost[k])))
      const y=(Math.trunc(3*x/4)||0)+2*votes
      a(abs(y)<=24)
      return y
    })
  })
}
function fit(T){
  a.equal(T.length,9)
  const clipLog=T.map(()=>clipCount())
  // Construct all four initial alternatives just as v1 did. Only carry is used.
  const held=experts(T[0],clipLog[0])[3]
  let state=T[0],w=newWeights(),tables,picks
  const trace=[]
  for(let j=1;j<9;j++){
    if(j>1)w=tune(tables,w,T[j])
    state=plus(state,T[j]);tables=experts(state,clipLog[j])
    picks=w.map(v=>v.indexOf(Math.max(...v)))
    trace.push({picks,weights:w})
  }
  const forecasts=Object.fromEntries(names.map((k,i)=>[k,tables[i]]))
  forecasts.hold=held
  forecasts.adaptive=indices.map(i=>tables[picks[i>>3]][i])
  return {forecasts,trace,state,clipLog}
}
function firstTick(T,A,P){
  return pair(h=>{
    let minimum=Infinity,cells=0,exceptions=0,unsupported=0
    for(const [i,r] of T.entries()){
      const b=A[i][h],dir=Math.sign(P[i][h]-b)
      if(!dir)continue
      if(!r[0]){unsupported++;continue}
      const fee=r[0]+2*dir*(r[0]*b-Q*r[h+1])
      a(Number.isSafeInteger(fee))
      cells++;minimum=Math.min(minimum,fee)
      exceptions+=Number(fee<=0)
    }
    return {cells,minimum:cells?minimum:null,exceptions,unsupported}
  })
}
function inputPanel(t){
  check(t.full);check(t.distinct);check(minus(t.full,t.distinct))
  return {full:size(t.full),distinct:size(t.distinct)}
}
function verifyCuts(train){
  a(Array.isArray(train)&&train.length===9)
  const hi=train.map(t=>t.hi)
  a(hi.every(Number.isSafeInteger)&&hi[0]===512&&hi[1]===1024&&hi[8]<=5632)
  const widths=hi.slice(2).map((v,j)=>v-hi[j+1])
  a(Math.min(...widths)>0&&Math.max(...widths)-Math.min(...widths)<=1)
  return hi
}
const extra=['coneAdaptive','coneFixed8','coneFrom8','proposal','U']
function plan(d){
  a.deepEqual(Object.keys(d).sort(),['dev','train'])
  const hi=verifyCuts(d.train)
  a(Array.isArray(d.dev)&&d.dev.length===2)
  const train=d.train.map(inputPanel),dev=d.dev.map(inputPanel)
  a(train.every(x=>x.full>0))
  const T=d.train.map(t=>t.full),audit=d.dev.map(t=>t.full)
  const {forecasts:F,trace,state,clipLog}=fit(T)
  const basis={coneAdaptive:[F.carry,F.adaptive],coneFixed8:[F.carry,F.fixed8],
    coneFrom8:[F.fixed8,F.adaptive],proposal:[F.fixed8,F.adaptive]}
  const selection={}
  for(const [k,[A,P]] of Object.entries(basis)){
    const r=project(k==='proposal'?audit:T,A,P,'cone')
    F[k]=r.P;selection[k]=r.plan
  }
  const proof=detail(anchors(audit,F.carry),F.proposal)
  const reasons=[]
  if(!dev.every(v=>v.full>0))reasons.push('empty-review-block')
  if(!selection.proposal.changed)reasons.push('identical-to-fixed8')
  if(!proof.ok)reasons.push('carry-not-certified')
  const accepted=!reasons.length
  F.U=accepted?F.proposal:F.fixed8
  const physicalCapacity=size(state)<=65536
  const trainingDigest=sha(JSON.stringify({hi,T,audit})+'\n')
  const clipped=sum(clipLog.map(c=>sum(Object.values(c).flat(2))))
  return {protocol,trainingDigest,hi,train,dev,trainEvents:size(state),physicalCapacity,clipped,clipLog,
    capacityStatus:physicalCapacity?'counts-within-limit-only':'statistical-only-exceeds-65536',
    trace,selection,firstTick:firstTick(state,F.fixed8,F.adaptive),
    carryCertificate:{ok:proof.ok,byRow:proof.byRow.map(r=>r.map(v=>v.map(String)))},
    accepted,reasons,forecasts:F}
}

const targets=['carry','fixed8','adaptive']
function bind(bytes,digest){
  a(typeof digest==='string'&&/^[0-9a-f]{64}$/.test(digest),'expected sealed plan SHA-256')
  a.equal(sha(bytes),digest,'plan digest mismatch')
  const p=JSON.parse(bytes.toString('utf8'))
  a.equal(p.protocol,protocol)
  const f=p.forecasts
  a.deepEqual(Object.keys(f).sort(),[...names,'adaptive','hold',...extra].sort())
  Object.values(f).forEach(validTable)
  a.equal(typeof p.accepted,'boolean')
  a.equal(p.accepted,p.reasons.length===0)
  a.equal(p.accepted,p.dev.every(v=>v.full>0)&&p.selection.proposal.changed>0&&p.carryCertificate.ok)
  a.deepEqual(f.U,p.accepted?f.proposal:f.fixed8)
  return p
}
function metrics(T,P,h){
  check(T);validTable(P);a(h===0||h===1)
  let log=0,brier=0n,miss=0
  const bins=zeros()
  for(const [i,[n]] of T.entries()){
    const x=T[i][1+h],p=P[i][h],u=BigInt(p)
    log-=x*Math.log(p/Q)+(n-x)*Math.log1p(-p/Q)
    brier+=BigInt(n-x)*u*u+BigInt(x)*(q-u)**2n
    miss+=sign(p)?n-x:x
    bins[bin(p)]+=n*p-Q*x
  }
  return [round(log),Number(brier)/(Q*Q),norm(bins)/Q,miss,String(brier)]
}
// Integer numerator of the likelihood. On one fixed panel every denominator
// is Q^N, so comparisons are exact. Products are local and never serialized.
function likelihood(T,P,h){
  check(T);validTable(P);a(h===0||h===1)
  let terms=[]
  for(const [i,[n]] of T.entries()){
    const x=T[i][1+h],p=BigInt(P[i][h])
    if(x>0)terms.push(p**BigInt(x))
    if(x<n)terms.push((q-p)**BigInt(n-x))
  }
  while(terms.length>1){
    const next=[]
    for(let j=0;j<terms.length;j+=2)next.push(terms[j]*(terms[j+1]??1n))
    terms=next
  }
  return terms[0]??1n
}
// Retain the displayed v1 comparison and also require the exact likelihood.
function compare(A,B,LA,LB){
  return A.map((r,h)=>{
    const reported=r[0]<B[h][0],exact=LA[h]>LB[h]
    return [reported&&exact,BigInt(r[4])<BigInt(B[h][4]),r[2]<=B[h][2],r[3]<=B[h][3],
      reported,exact,LA[h]===LB[h]]
  })
}
function evaluate(p,test,digest){
  const positions=inputPanel(test),panels={}
  for(const field of ['full','distinct']){
    const T=test[field],pred=p.forecasts,scores={},changes={},passes={},likelihoods={}
    const checks={},reportedPasses={},exactPasses={}
    if(!positions[field]){panels[field]=null;continue}
    for(const [k,P] of Object.entries(pred)){
      scores[k]=pair(h=>metrics(T,P,h))
      likelihoods[k]=pair(h=>likelihood(T,P,h))
      changes[k]=Object.fromEntries(targets.map(t=>[t,pair(h=>[
        sum(T.map(([n],i)=>P[i][h]!==pred[t][i][h]?n:0)),
        sum(T.map(([n],i)=>sign(P[i][h])!==sign(pred[t][i][h])?n:0))
      ])]))
    }
    for(const [k,v] of Object.entries(scores)){
      checks[k]=Object.fromEntries(targets.map(t=>[t,compare(v,scores[t],likelihoods[k],likelihoods[t])]))
      const decision=i=>Object.fromEntries(targets.map(t=>[t,checks[k][t].every(r=>r[i]&&r[1]&&r[2]&&r[3])]))
      passes[k]=decision(0);reportedPasses[k]=decision(4);exactPasses[k]=decision(5)
    }
    panels[field]={scores,changes,passes,reportedPasses,exactPasses,
      mainChecks:Object.fromEntries(targets.map(t=>[t,checks.U[t].map(r=>r.slice(0,4))])),
      nllChecks:Object.fromEntries(Object.entries(checks).map(([k,m])=>[k,
        Object.fromEntries(targets.map(t=>[t,m[t].map(r=>r.slice(4))]))]))}
  }
  const both=(t,key='passes')=>Object.values(panels).every(v=>v!==null&&v[key].U[t])
  const validFor=key=>p.accepted&&both('carry',key)&&both('fixed8',key)
  const passed=validFor('passes')
  return {protocol,planSha256:digest,physicalCapacity:p.physicalCapacity,accepted:p.accepted,
    reasons:p.reasons,clipped:p.clipped,positions,panels,passed,alsoBeatsAdaptive:passed&&both('adaptive'),
    reportedPassed:validFor('reportedPasses'),exactPassed:validFor('exactPasses')}
}
function score(bytes,test,digest){return evaluate(bind(bytes,digest),test,digest)}

// Stand-alone aggregate-only fixtures, with both accepted and refused proposals.
// All generated records are synthetic. Tests do not load any ABCD split.
function selftest(){
  function reject(f){
    let blocked=false
    try{f()}catch(e){blocked=true}
    a(blocked)
  }
  const make=()=>indices.map(i=>[1,Number(i%4>0),Number(i%4>2)])
  const empty=indices.map(()=>[0,0,0])
  const wrap=t=>({full:t,distinct:t})
  const train=Array.from({length:9},(_,i)=>({
    ...wrap(make()),hi:i===0?512:1024+Math.floor((i-1)*4608/7)}))
  const f=fit(train.map(t=>t.full)).forecasts
  const pattern=P=>P.map(r=>[300,...r.map(t=>Math.round(300*t/Q))])
  const submit=T=>plan({train,dev:[wrap(T),wrap(T)]})
  const v=pattern(f.fixed8),permit=submit(v),deny=submit(pattern(f.carry))
  a(permit.accepted&&!deny.accepted)
  a(deny.reasons.includes('carry-not-certified'));a.deepEqual(deny.forecasts.U,deny.forecasts.fixed8)
  const encode=x=>JSON.stringify(x)+'\n'
  const good=encode(permit),bad=encode(deny)
  a(score(good,wrap(v),sha(good)).passed)
  a(!score(good,{full:v,distinct:empty},sha(good)).passed)
  a(!score(bad,wrap(v),sha(bad)).passed)
  reject(()=>score(good+' ',wrap(v),sha(good)))
  reject(()=>plan({train,dev:[wrap(v),wrap(v)],test:wrap(v)}))
  reject(()=>score(good,{full:empty,distinct:v},sha(good)))
  const large=make().map(r=>r.map(x=>x*120))
  const over=plan({train:train.map(r=>({...wrap(large),hi:r.hi})),dev:[wrap(v),wrap(v)]})
  a(!over.physicalCapacity&&over.trainEvents>65536)
  // Individually improved calibration can deteriorate on a nonnegative mixture.
  const A=indices.map(()=>[9*Q/16,Q/4]),R=A.map(r=>r.slice())
  R[0][0]=17*Q/32;R[1][0]=37*Q/64
  const s=empty.slice(),t=empty.slice();s[0]=[16,8,4];t[1]=[16,10,4]
  for(const block of [s,t])a(metrics(block,R,0)[2]<metrics(block,A,0)[2])
  a(metrics(plus(s,t),R,0)[2]>metrics(plus(s,t),A,0)[2])
  a.deepEqual(project([s,t],A,R,'cone').P,A)
  return {synthetic:true,pass:true,program:protocol}
}
module.exports={plan,score,project,fit,metrics,likelihood,compare,detail,anchors,selftest}
if(require.main===module){
  const fs=require('node:fs')
  const [mode,...args]=process.argv.slice(2)
  const read=f=>JSON.parse(fs.readFileSync(f,'utf8'))
  if(mode==='selftest'&&!args.length){
    console.log(JSON.stringify(selftest()))
  }else if(mode==='plan'&&args.length===1){
    console.log(JSON.stringify(plan(read(args[0]))))
  }else if(mode==='score'&&args.length===3){
    const [file,testFile,digest]=args
    // Refuse a wrong plan before opening any test file.
    const p=bind(fs.readFileSync(file),digest)
    console.log(JSON.stringify(evaluate(p,read(testFile),digest)))
  }else throw Error('plan train_dev.json | score plan.json test.json expected_plan_sha256')
}
