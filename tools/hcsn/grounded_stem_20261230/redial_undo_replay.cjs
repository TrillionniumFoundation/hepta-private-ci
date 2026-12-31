'use strict'
// Retrospective diagnostics on published count panels. No dialogue archive is read.
const fs=require('node:fs'),crypto=require('node:crypto'),a=require('node:assert/strict')
const {N,K,blank,table,pack,unpack,bank}=require('./redial_undo.cjs')
const {Q,bin,quote,tracker,logCharge}=require('./redial_undo_guard.cjs')
const pins={
  "redial_persistent.json": "7bd93325c07fc0b2f4d39f72c75a6cfea6e5c2cd7304ed58f6f38f2432bf6cbd",
  "redial_result.json": "7e1576c1c6944eb8aa11a37d63276fad152f6e4b95609b7b1f269367869367af",
  "abc_fit.json": "de48f07f63e86779585762795913ebfe961074c4c27dbfb2e00075483ce27cee",
  "cross_train.json": "fc39345e44cab55f0ef722c80f385bfd5f8cffa49954ac347aa03c1745b87bdf",
  "redial_fit.json": "eda982f3279a37e07a4b66085d65158cc9fae4eaa73e2b20bf26f77004ebff32"
}
const sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const sum=v=>v.reduce((s,x)=>s+x,0)
const count=T=>sum(T.map(r=>r[0]))
const digits=t=>t.flatMap(x=>make(4,i=>(x>>4*i)&15))
const touches=(T,V)=>sum(T.map((t,i)=>{
  const d=digits(V[i]);return digits(t).filter((x,j)=>x!==d[j]).length
}))
function rejected(f){
  let ok=false
  try{f()}catch(e){if(!(e instanceof RangeError))throw e;ok=true}
  a(ok)
}
function evidence(){
  const R={}
  for(const [k,h] of Object.entries(pins)){
    const s=fs.readFileSync(__dirname+'/'+k,'utf8')
    a.equal(sha(s),h,k);R[k]=JSON.parse(s)
  }
  const {bank:B,linked,port}=R['redial_persistent.json'],L=R['redial_result.json'].rows.linked
  for(const k of ['n','dialogs','moved','predictions','peakTicks','exact'])a.deepEqual(linked[k],L[k])
  a.equal(B.commits,B.restored);a.equal(B.commits,L.dialogs)
  a.equal(B.hia.proposals,B.exposures);a.equal(B.exposures,L.n)
  a.equal(B.hia.denied,0);a.equal(port.edits,L.moved);a.equal(port.restored,L.moved)
  const A=R['redial_fit.json'].main.forecasts.fixed8
  a.equal(sha(JSON.stringify(A)),linked.base)
  const seed=B.digits.map(d=>{
    a.equal(d.length,12)
    const r=make(3,j=>d.slice(4*j,4*j+4).reduceRight((v,x)=>16*v+x,0))
    a.deepEqual(digits(r),d)
    return r
  })
  table(seed);a.equal(count(seed),B.exposures)
  const [abc,cross]=['abc_fit.json','cross_train.json'].map(f=>R[f].train.map(w=>w.full))
  abc.concat(cross).forEach(table)
  a.equal(sum(abc.map(count)),53272);a.equal(sum(cross.map(count)),42346)
  return {seed,A,abc,cross,summary:{source:'c29a09b3ef5a30ed91d1177df67a8ff421a6cd6b',positions:B.exposures,
    commits:B.commits,updates:B.hia.updates,oldDigitWrites:B.writes,active:seed.filter(t=>t[0]>0).length,
    totals:make(3,j=>sum(seed.map(t=>t[j]))),maxAddress:Math.max(...seed.map(t=>t[0])),
    terminal:B.trained,linkedDelta:L.delta,linkedUpperLL:L.exact.map(t=>Number(t[0])/Q)}}
}
function companion(){
  const rows=[]
  for(const old of [[0,0,0],[1547,23,0],[K-1,K-1,K-1],[K,K,K],[K,32769,32768],[K,0,0]]){
    for(const d of [[0,0,0],[1,1,0],[3784,3746,2046],[K-1,2,1],[K,K,K]])for(let age=0;age<=16;age++){
      const r=pack(old,d,age)
      a.deepEqual(unpack(r.after,d,age,r),old)
      rows.push([r.shift,r.residue,r.bits,...r.after])
      rejected(()=>unpack(r.after,d,age,{...r,residue:r.possibilities}))
    }
  }
  return {roundtrips:rows.length,denied:rows.length,sha256:sha(JSON.stringify(rows))}
}
function testUndo(){
  let enumerated=0,classes=0
  // Complete fibers for tiny high words of zero. In these cells q_n=0
  // itself excludes every old n >= 16 for all tested k, even at saturation.
  for(let age=0;age<=4;age++)for(const dn of [0,K-2,K-1,K]){
    const m=new Map(),delta=[dn,0,0]
    for(let n=0;n<16;n++)for(let x=0;x<=n;x++)for(let y=0;y<=x;y++){
      const old=[n,x,y],r=pack(old,delta,age)
      a.deepEqual(unpack(r.after,delta,age,r),old)
      enumerated++
      const k=JSON.stringify([r.shift,r.after])
      if(!m.has(k))m.set(k,new Set())
      a(!m.get(k).has(r.residue));m.get(k).add(r.residue)
      a(r.residue>=0&&r.residue<r.possibilities)
    }
    for(const [k,v] of m){
      const [shift,after]=JSON.parse(k)
      const {possibilities}=pack(unpack(after,delta,age,{shift,residue:0}),delta,age)
      a.equal(v.size,possibilities);classes++
    }
  }
  let z=71157
  const rng=()=>{z=(Math.imul(z,1664525)+1013904223)>>>0;return z>>>16}
  for(let i=0;i<2000;i++){
    const old=make(3,rng).sort((x,y)=>y-x),delta=make(3,rng).sort((x,y)=>y-x),age=rng()%17
    const r=pack(old,delta,age)
    a.deepEqual(unpack(r.after,delta,age,r),old)
    rejected(()=>unpack(r.after,delta,age,{...r,residue:r.possibilities}))
  }
  const full=[K,K,K],d=[1,1,1],almost=[K-1,K-1,K-1]
  const left=pack(almost,d,1),right=pack(full,d,1)
  a.deepEqual(left.after,right.after);a(left.residue!==right.residue)
  const tx=bank(),W=blank()
  W[0]=full;W[63]=[2,1,0]
  for(let j=0;j<N;j++)rejected(()=>tx.apply(0,W,0,j))
  a.deepEqual(tx.snapshot(),{revision:0,rows:blank()})
  const x=tx.apply(0,W),y=tx.apply(1,W)
  rejected(()=>tx.undo(2,x.id))
  tx.undo(2,y.id)
  rejected(()=>tx.apply(1,W))
  tx.undo(3,x.id)
  a.deepEqual(tx.snapshot().rows,blank())
  const invalid=blank();invalid[63]=[2,1,2]
  rejected(()=>tx.apply(4,invalid))
  a.equal(tx.snapshot().revision,4)
  return {enumerated,classes,large:2000,faults:N,collision:{before:[almost,full],
    after:left.after,residues:[left.residue,right.residue],bits:left.bits},
    fullDiscardBits:pack(full,full,16).bits,abaRejected:true}
}
function stress(seed){
  const B=bank(),history=[],stats={copies:64,perCopy:count(seed),firstOverflow:null,shifts:0,
    residueBits:0,shiftBits:0,naiveBits:0,sparseShiftBits:0,changedDigits:0}
  let H=blank()
  for(let i=0;i<stats.copies;i++){
    const r=B.apply(i,seed)
    history.push(r.id)
    if(r.forced&&!stats.firstOverflow)stats.firstOverflow=i+1
    stats.shifts+=r.forced
    stats.sparseShiftBits+=7+10*r.forced
    for(const k of ['shiftBits','naiveBits','residueBits'])stats[k]+=r[k]
    const fresh=B.snapshot().rows
    stats.changedDigits+=touches(H,fresh)
    H=fresh
  }
  stats.seen=stats.copies*stats.perCopy
  stats.retained=count(H)
  stats.terminal=sha(JSON.stringify(H))
  for(const id of history.reverse())B.undo(B.snapshot().revision,id)
  a.deepEqual(B.snapshot().rows,blank())
  a.equal(stats.firstOverflow,18)
  return {...stats,undone:stats.copies}
}
function paradox(){
  const A=make(N,()=>[3*Q/8,3*Q/8])
  const run=mode=>{
    const g=tracker(A,mode),T=blank(),legs=[]
    T[0]=[64,64,64]
    for(const row of [[24,24,24],[54,0,0]]){
      const Y=blank();Y[0]=row
      const {P,shift}=g.plan(T,Y.map(x=>x[0]))
      const cost=row[1]?row[0]*Math.log(A[0][0]/P[0][0]):
        row[0]*Math.log((Q-A[0][0])/(Q-P[0][0]))
      legs.push({shift,tick:P[0][0],nll:Number(cost.toFixed(9))})
      g.settle(Y)
      T[0]=pack(T[0],row).after
    }
    return {legs,...g.report()}
  }
  const p=run('prefix'),s=run('suffix')
  a(p.prefixOK&&!p.suffixOK&&s.prefixOK&&s.suffixOK)
  a(p.legs[1].nll>2&&s.legs[1].nll<1)
  return {prefix:p,suffix:s}
}
// Independent audit over all 3! x 3! within-block permutations. The reference
// enumerates events and intervals, without sign projection or suffix recurrence.
function auditIntervals(){
  const A=make(N,()=>[5*Q/8,3*Q/8])
  A[1]=[3*Q/8,Q/4]
  const R=tracker(A,'suffix')
  const periods=[
   [[0,1,1],[0,0,0],[1,1,0]],[[1,0,0],[0,1,1],[1,1,1]]
  ]
  const orders=[[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]]
  const costs=periods.map((events,j)=>{
    const T=blank(),Y=blank()
    T[j]=[100,100,100];T[1-j]=[100,0,0]
    for(const [i,x,y] of events)Y[i]=Y[i].map((v,k)=>v+[1,x,y][k])
    const {P}=R.plan(T,Y.map(r=>r[0]))
    rejected(()=>R.plan(T,Y.map(r=>r[0])))
    const tooMany=Y.map(t=>t.slice());tooMany[1][0]++
    rejected(()=>R.settle(tooMany))
    R.settle(Y)
    rejected(()=>R.settle(Y))
    return events.map(row=>make(2,h=>{
      const i=row[0],x=A[i][h],p=P[i][h],y=row[1+h]
      const cost=logCharge(y?x:Q-x,y?p:Q-p)
      return [cost,BigInt(p-y*Q)**2n-BigInt(x-y*Q)**2n,BigInt(p-x),bin(x)]
    }))
  })
  const prefix=make(2,()=>[0n,0n,0n]),suffix=make(2,()=>[0n,0n,0n])
  let ranges=0
  for(const l of orders)for(const r of orders){
    const all=l.map(i=>costs[0][i]).concat(r.map(i=>costs[1][i]))
    for(let i=0;i<all.length;i++)for(let j=i;j<all.length;j++){
      ranges++
      for(let h=0;h<2;h++){
        const z=[0n,0n,0n],d=Array(10).fill(0n)
        for(let k=i;k<=j;k++){
          const [u,v,w,b]=all[k][h]
          z[0]+=u;z[1]+=v;d[b]+=w
        }
        z[2]=d.reduce((s,x)=>s+(x>=0n?x:-x),0n)
        z.forEach((t,k)=>{
          if(t>suffix[h][k])suffix[h][k]=t
          if(!i&&t>prefix[h][k])prefix[h][k]=t
        })
      }
    }
  }
  const m=R.report()
  a.deepEqual(m.prefix,prefix.map(v=>v.map(String)))
  a.deepEqual(m.suffix,suffix.map(v=>v.map(String)))
  const S=tracker(A),limits=Array(N).fill(1),Y=blank()
  const frame=S.stream(Y,limits)
  rejected(()=>frame.emit(-1))
  a.deepEqual(frame.emit(0),A[0])
  rejected(()=>frame.emit(0))
  rejected(()=>S.settle(Y))
  Y[0]=[1,1,0];S.settle(Y)
  S.stream(Y,limits)
  rejected(()=>frame.emit(0));S.settle(blank())
  a(S.report().suffixOK)
  return {orders:36,ranges,matched:true,quotaControls:4}
}
function score(){
  const totals=make(2,()=>({l:0,r:0n,m:0,b:Array(10).fill(0n),p:Array(10).fill(0n)}))
  let n=0,moved=0
  function add(A,P,Y){
    for(let i=0;i<N;i++){
      const c=Y[i][0];n+=c
      if(A[i].some((a,h)=>a!==P[i][h]))moved+=c
      totals.forEach((t,h)=>{
        const a=A[i][h],p=P[i][h],x=Y[i][1+h]
        t.l+=x*Math.log(a/p)+(c-x)*Math.log((Q-a)/(Q-p))
        t.r+=BigInt(p-a)*BigInt(c*(p+a)-2*x*Q)
        t.m+=(Number(2*p>=Q)-Number(2*a>=Q))*(c-2*x)
        t.b[bin(a)]+=BigInt(c*a-x*Q)
        t.p[bin(p)]+=BigInt(c*p-x*Q)
      })
    }
  }
  const norm=v=>v.reduce((s,x)=>s+(x<0n?-x:x),0n)
  const rounded=x=>Number(x.toFixed(9))
  function report(){
    const delta=totals.map(t=>[rounded(t.l),rounded(Number(t.r)/Q**2),
      rounded(Number(norm(t.p)-norm(t.b))/Q),t.m])
    return {n,moved,delta}
  }
  return {add,report}
}
function trial(A,seed,W,mode,age,cap){
  const B=bank(seed),S=score(),D=score()
  const R=mode==='raw'?null:tracker(A,mode)
  const history=[],shifts=[]
  let changed=0,bits=0
  for(const [j,Y] of W.entries()){
    const {revision,rows}=B.snapshot()
    const caps=cap?Array(N).fill(cap):Y.map(r=>r[0])
    const {P,shift}=R?R.plan(rows,caps):{P:quote(A,rows),shift:0}
    shifts.push(shift)
    S.add(A,P,Y)
    if(j>=9)D.add(A,P,Y)
    if(R)R.settle(Y)
    const frame=B.apply(revision,Y,age)
    history.push(frame.id)
    bits+=frame.residueBits
    changed+=touches(rows,B.snapshot().rows)
  }
  const audit=R?R.report():null
  for(const id of history.reverse())B.undo(B.snapshot().revision,id)
  a.deepEqual(B.snapshot().rows,seed)
  if(mode==='suffix')a(audit.suffixOK&&audit.prefixOK)
  if(mode==='prefix')a(audit.prefixOK)
  return {...S.report(),second:D.report(),changed,bits,shifts,audit}
}
function run(){
  const {seed,A,abc,cross,summary}=evidence()
  const replay=W=>({
    cold:trial(A,blank(),W,'raw',0),coldAged:trial(A,blank(),W,'raw',1),persistent:trial(A,seed,W,'raw',0),
    aged:trial(A,seed,W,'raw',1),binOnly:trial(A,seed,W,'unlimited',1),
    prefix:trial(A,seed,W,'prefix',1),suffix:trial(A,seed,W,'suffix',1),
    cappedSuffix:trial(A,seed,W,'suffix',1,4096)})
  return {summary,companion:companion(),controls:testUndo(),stress:stress(seed),paradox:paradox(),intervals:auditIntervals(),
    abcThenCross:replay(abc.concat(cross)),crossThenAbc:replay(cross.concat(abc))}
}
module.exports={run,evidence,testUndo,stress,paradox,trial}
if(require.main===module)console.log(JSON.stringify(run()))
