'use strict'
// CrossWOZ aggregate protocol. No text, corpus loader or prior trained table.
const a=require('node:assert/strict')
const crypto=require('node:crypto'),fs=require('node:fs')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const dependency='7e9605c4fcceb18fbca8dd03edc527e5b045bb3ab719daf9ad62db9df128a0f1'
a.equal(sha(fs.readFileSync(__dirname+'/abc_clipped.cjs')),dependency)
const fixed=require('./abc_clipped.cjs')
const id='CrossWOZ-Q32-ordered-residual-v1'
const q=4294967296n,Q=Number(q)
const targets=['fixed8','carry'],references=[...targets,'adaptive']
const models=['fixed24','fixed8','fixed72','carry','hold','adaptive','pooled','proposal']
const fields=['full','distinct']
const pair=f=>[f(0),f(1)],ten=f=>Array.from({length:10},(_,b)=>f(b))
const abs=x=>x<0n?-x:x,min=(a,b)=>a<b?a:b
const bucket=p=>Number(10n*BigInt(p)/q)
const positions=T=>T.reduce((s,r)=>s+r[0],0)
const blank=()=>Array.from({length:64},()=>[0,0,0])
const keys=(v,expected)=>a.deepEqual(Object.keys(v).sort(),expected.slice().sort())
const tick=d=>Number(d<1n?1n:d>=q?q-1n:d)
const encode=v=>JSON.stringify(v)+'\n'
const caps=[0,512,...Array.from({length:8},(_,j)=>1024+Math.floor(3988*j/7))]
const cuts={train:caps,dev:[0,250,500],test:[0,500]}
function checkP(P){
  a(Array.isArray(P)&&P.length===64)
  for(const r of P)a(Array.isArray(r)&&r.length===2&&r.every(Number.isSafeInteger)&&
    r[0]<Q&&r[0]>=r[1]&&r[1]>0,'invalid nested probabilities')
}
function checkT(T){
  a(Array.isArray(T)&&T.length===64)
  for(const r of T)a(Array.isArray(r)&&r.length===3&&r.every(Number.isSafeInteger)&&
    r[0]<=65536&&r[0]>=r[1]&&r[1]>=r[2]&&r[2]>=0,'invalid counts')
  a(positions(T)<=65536)
}
function split(bytes,kind){
  const d=JSON.parse(bytes)
  keys(d,['metadata',kind])
  a(d.metadata&&typeof d.metadata==='object'&&!Array.isArray(d.metadata))
  const v=kind==='test'?[d.test]:d[kind],c=cuts[kind]
  a(Array.isArray(v)&&v.length===c.length-1)
  for(const [j,w] of v.entries()){
    keys(w,['lo','hi','dialogs','positions','full','distinct'])
    a.equal(w.lo,c[j]);a.equal(w.hi,c[j+1]);a.equal(w.dialogs,w.hi-w.lo)
    checkT(w.full);checkT(w.distinct)
    checkT(w.full.map((r,i)=>r.map((x,h)=>x-w.distinct[i][h])))
    a.equal(w.positions,positions(w.full))
  }
  return v
}
const summary=({lo,hi,dialogs,positions:n,distinct})=>({lo,hi,dialogs,full:n,distinct:positions(distinct)})
const emptyBins=()=>pair(()=>ten(()=>({n:0,r:0})))
function amounts(early,late,pooled){
  const cap=q/32n
  const signed=x=>Number(x<-cap?-cap:x>cap?cap:x)
  return pair(h=>ten(b=>{
    const A=early[h][b],B=late[h][b]
    if(pooled)return signed(BigInt(A.r+B.r)/BigInt(128+A.n+B.n))
    const x=BigInt(A.r)/BigInt(A.n+64),y=BigInt(B.r)/BigInt(B.n+64)
    if(x*y<=0n)return 0
    return signed(abs(x)<=abs(y)?x:y)
  }))
}
function patch(P,C,D){
  const trace={touched:0,projected:0,clipped:0,unsupported:0}
  const weights=P.map((v,i)=>{
    if(!C[i][0]){trace.unsupported++;return v.slice()}
    let next=v.map((p,h)=>{
      const t=BigInt(p+D[h][bucket(p)])
      const clipped=tick(t)
      if(BigInt(clipped)!==t)trace.clipped++
      return clipped
    })
    if(next[1]>next[0]){
      const mid=Math.floor((next[1]+next[0])/2)
      next=[mid,mid];trace.projected++
    }
    if(next[0]!==v[0]||next[1]!==v[1])trace.touched++
    for(let h=0;h<2;h++)a(Math.abs(next[h]-v[h])<=Q/32)
    return next
  })
  checkP(weights)
  return {weights,trace}
}
// Padding uses zero-count windows to reuse the locked nine-window routine.
// Its fixed8 table depends only on cumulative state, never on decayed votes.
function prefix(T,j){
  a(j>=2&&j<=9)
  const padded=T.slice(0,j)
  while(padded.length<9)padded.push(blank())
  return fixed.fit(padded).forecasts.fixed8
}
function residual(T){
  const bins=[emptyBins(),emptyBins()],prefixDigests=[]
  for(let j=2;j<9;j++){
    const old=prefix(T,j)
    prefixDigests.push(sha(encode(old)))
    for(const [i,[n,x,y]] of T[j].entries()){
      if(!n)continue
      for(const h of [0,1]){
        const p=old[i][h],z=bins[j<5?0:1][h][bucket(p)]
        z.n+=n;z.r+=Q*(h?y:x)-n*p
        a(Number.isSafeInteger(z.r))
      }
    }
  }
  return {bins,prefixDigests}
}
function fit(bytes){
  const rows=split(bytes,'train'),T=rows.map(w=>w.full)
  a(T.every(t=>positions(t)>0),'empty training window')
  const total=rows.reduce((s,w)=>s+w.positions,0)
  a(total<=65536,'capacity exceeded')
  const {bins,prefixDigests}=residual(T)
  const {state,forecasts,clipLog,trace}=fixed.fit(T)
  a.equal(positions(state),total)
  const corrections={}
  for(const k of ['pooled','proposal']){
    const D=amounts(bins[0],bins[1],k==='pooled')
    const result=patch(forecasts.fixed8,state,D)
    forecasts[k]=result.weights
    corrections[k]={D,...result.trace}
  }
  keys(forecasts,models)
  Object.values(forecasts).forEach(checkP)
  return {protocol:id,stage:'fit',dependency,source:sha(bytes),windows:rows.map(summary),
    trainEvents:total,clipLog,trace,bins,prefixDigests,corrections,forecasts}
}

const passes=checks=>checks.every(row=>row.slice(0,4).every(Boolean))
function evaluation(T,F,k){
  const n=positions(T)
  if(!n)return null
  const scores={},products={},checks={},changes={}
  for(const [name,P] of Object.entries(F)){
    scores[name]=pair(h=>fixed.metrics(T,P,h))
    products[name]=pair(h=>fixed.likelihood(T,P,h))
  }
  for(const name of Object.keys(F)){
    checks[name]={}
    for(const t of references)checks[name][t]=fixed.compare(scores[name],scores[t],products[name],products[t])
  }
  for(const t of references){
    changes[t]=pair(h=>{
      let edited=0,crossed=0,flipped=0
      for(const [i,[count]] of T.entries()){
        const p=F[k][i][h],b=F[t][i][h]
        if(p!==b)edited+=count
        if(bucket(p)!==bucket(b))crossed+=count
        if((p>=Q/2)!==(b>=Q/2))flipped+=count
      }
      return [edited,crossed,flipped]
    })
  }
  return {n,scores,checks,changes,pass:targets.every(t=>passes(checks[k][t]))}
}
function vector(T,P,h){
  const r=Array(10).fill(0n)
  for(const [i,[n]] of T.entries()){
    const b=bucket(P[i][h])
    r[b]+=BigInt(n)*BigInt(P[i][h])-q*BigInt(T[i][h+1])
  }
  return r
}
function gcd(a,b){while(b)[a,b]=[b,a%b];return a}
function norm(R,w,z){return R[0].reduce((s,r,b)=>s+abs(w*r+z*R[1][b]),0n)}
function envelope(blocks,P,R,h){
  const x=blocks.map(T=>vector(T,P,h)),b=blocks.map(T=>vector(T,R,h))
  const weights=[[1n,0n],[0n,1n]]
  for(let i=0;i<10;i++){
    const u=b[0][i],v=b[1][i]
    if(u*v<0n){
      const d=gcd(abs(u),abs(v))
      weights.push([abs(v)/d,abs(u)/d])
    }
  }
  const checks=weights.map(([u,v])=>[u,v,norm(x,u,v)-norm(b,u,v)])
  return {pass:checks.every(c=>c[2]<=0n),checks:checks.map(c=>c.map(String))}
}
function inspect(blocks,F){
  const g={proposal:F.proposal,fixed8:F.fixed8,carry:F.carry,adaptive:F.adaptive}
  const endpoints=blocks.map(T=>evaluation(T,g,'proposal'))
  if(endpoints.some(v=>!v))return {endpoints,envelopes:null,pass:false,reason:'empty'}
  const envelopes={}
  for(const k of references)envelopes[k]=pair(h=>envelope(blocks,F.proposal,F[k],h))
  const end=endpoints.every(v=>v.pass)
  const whole=targets.every(t=>envelopes[t].every(v=>v.pass))
  return {endpoints,envelopes,pass:end&&whole,reason:end?(whole?null:'interior'):'endpoint'}
}
function bind(bytes,expected,stage){
  a(typeof expected==='string'&&/^[0-9a-f]{64}$/.test(expected))
  a.equal(sha(bytes),expected,'seal mismatch')
  const p=JSON.parse(bytes)
  a.equal(p.protocol,id);a.equal(p.stage,stage);a.equal(p.dependency,dependency)
  const F=p.forecasts
  keys(F,stage==='fit'?models:[...models,'U'])
  Object.values(F).forEach(checkP)
  if(stage==='review'){
    a.equal(p.accepted,fields.every(k=>p.audit[k].pass))
    a.deepEqual(F.U,p.accepted?F.proposal:F.fixed8)
  }
  return p
}
// The callback opening the next split runs only after checking the prior seal.
function review(bytes,digest,open){
  const p=bind(bytes,digest,'fit')
  const raw=open(),rows=split(raw,'dev'),audit={},F=p.forecasts
  for(const k of fields)audit[k]=inspect(rows.map(w=>w[k]),F)
  const accepted=fields.every(k=>audit[k].pass)
  F.U=accepted?F.proposal:F.fixed8
  return {protocol:id,stage:'review',dependency,fitSeal:digest,source:sha(raw),
    windows:rows.map(summary),audit,accepted,forecasts:F}
}
function score(bytes,digest,open){
  const p=bind(bytes,digest,'review')
  const raw=open(),[test]=split(raw,'test'),panels={}
  for(const k of fields)panels[k]=evaluation(test[k],p.forecasts,'U')
  const sweeps={}
  for(const t of references)sweeps[t]=[...models,'U'].filter(k=>
    fields.every(field=>panels[field]&&passes(panels[field].checks[k][t])))
  const passed=p.accepted&&fields.every(k=>panels[k]&&panels[k].pass)
  return {protocol:id,stage:'test',dependency,fitSeal:p.fitSeal,reviewSeal:digest,source:sha(raw),
    window:summary(test),accepted:p.accepted,panels,sweeps,passed,
    alsoBeatsAdaptive:passed&&sweeps.adaptive.includes('U')}
}

function selftest(){
  function reject(f){
    let failed=false
    try{f()}catch(e){failed=true}
    a(failed)
  }
  const window=(T,lo,hi)=>({lo,hi,dialogs:hi-lo,positions:positions(T),full:T,distinct:T})
  const train=caps.slice(1).map((hi,i)=>window(blank().map((_,k)=>
    [40,25+i+(k%2)*2,9+i+(k%2)*3]),caps[i],hi))
  const packet=d=>encode({metadata:{synthetic:true},...d})
  const raw=packet({train}),f=fit(raw),s=encode(f),lock=sha(s)
  a.deepEqual(caps,[0,512,1024,1593,2163,2733,3302,3872,4442,5012])
  let opened=0
  reject(()=>review(s+' ',lock,()=>{opened++}))
  reject(()=>fit(packet({train,test:{}})))
  a.equal(opened,0)
  // Replacing this and all later panels cannot change old prefix tables.
  const T=train.map(w=>w.full)
  for(let i=2;i<9;i++){
    const changed=T.map((t,j)=>j<i?t:t.map(r=>[r[0],0,0]))
    a.equal(sha(encode(prefix(changed,i))),f.prefixDigests[i-2])
  }
  for(const model of ['fixed8','proposal']){
    const expected=model==='proposal'
    const t=f.forecasts[model].map(r=>[40,...r.map(x=>Math.round(40*x/Q))])
    const dev=packet({dev:[window(t,0,250),window(t,250,500)]})
    const test=window(t,0,500)
    const v=review(s,lock,()=>dev),w=encode(v),seal=sha(w)
    a.equal(v.accepted,expected)
    a.deepEqual(v.forecasts.U,f.forecasts[expected?'proposal':'fixed8'])
    reject(()=>score(w,lock,()=>{opened++}))
    a.equal(opened,0)
    const result=score(w,seal,()=>packet({test}))
    a.equal(result.passed,expected)
    const empty=score(w,seal,()=>packet({test:{...test,distinct:blank()}}))
    a(!empty.passed)
    const bad=test.full.map(r=>[r[0],0,0])
    reject(()=>score(w,seal,()=>packet({test:{...test,distinct:bad}})))
    reject(()=>score(w,seal,()=>packet({test:{...test,hi:501}})))
  }
  const row=p=>[p*2**24,p*2**24]
  const ref=blank().map(()=>row(144)),u=ref.slice()
  ref[0]=row(146);ref[2]=row(128);ref[4]=row(152);u[0]=row(140)
  const A=blank(),B=blank()
  A[0]=B[0]=[100,50,50];A[2]=B[4]=[100,60,60]
  const e=envelope([A,B],u,ref,0)
  a(!e.pass);a(e.checks.slice(0,2).every(r=>BigInt(r[2])<0n))
  a.deepEqual(e.checks[2],['41','19','241591910400'])
  const early=emptyBins(),late=emptyBins()
  early[0][4]={n:100,r:500};late[0][4]={n:100,r:-200}
  early[0][5]={n:100,r:-500};late[0][5]={n:100,r:-200}
  const d=amounts(early,late,false)
  a.equal(d[0][4],0);a.equal(d[0][5],-1)
  const half=blank().map(()=>[Q/2,Q/2]),counts=blank()
  counts[0]=[1,1,0]
  d[0][5]=-17;d[1][5]=10
  const projected=patch(half,counts,d)
  a.deepEqual(projected.weights[0],[Q/2-4,Q/2-4])
  a.deepEqual(projected.weights[1],half[1])
  a.equal(projected.trace.projected,1)
  a.equal(projected.trace.unsupported,63)
  const overweight=train.map(w=>window(w.full.map(r=>r.map(x=>3*x)),w.lo,w.hi))
  reject(()=>fit(packet({train:overweight})))
  return {protocol:id,synthetic:true,prefixChecks:7,acceptedAndRefused:true,
    boundaryChecks:true,interiorViolation:e.checks[2]}
}
module.exports={fit,review,score,selftest}
if(require.main===module){
  const [cmd,...args]=process.argv.slice(2)
  const read=file=>fs.readFileSync(file,'utf8')
  let out
  if(cmd==='selftest'&&!args.length)out=selftest()
  else if(cmd==='fit'&&args.length===1)out=fit(read(args[0]))
  else if((cmd==='review'||cmd==='score')&&args.length===3){
    const [file,digest,next]=args
    out=(cmd==='review'?review:score)(read(file),digest,()=>read(next))
  }else throw Error('selftest | fit train.json | review fit.json fitSHA dev.json | score review.json reviewSHA test.json')
  console.log(JSON.stringify(out))
}
