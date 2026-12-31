'use strict'
// Integer-only replay. No checkpoint access, HIA invocation or physical edits.
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto')
const pins={
  "redial_train.json": "c32c71c914f83db2875541def829586c722979b1caee50af65a4bd13ba4988f1",
  "redial_fit.json": "eda982f3279a37e07a4b66085d65158cc9fae4eaa73e2b20bf26f77004ebff32",
  "star_isolated.json": "5ceb903889f1db7daf7efb9fc8299425e2dc0a56e344d608e3a22701b2d15e75",
  "timed_transfer.py": "7756ebd03aac2df5fbe6c198dc639f9a557571070db74bde6e7beae99f1f9f30",
  "timed_cell.py": "8724e64a334a072ba67e9fed26206cf2758170fb8963e44c30ed768e1689c93b",
  "star_bank.py": "62a1afb95a518230b53bf8e45d70c571a81e9817e4620a7f013e63ae88ae22da",
  "star_front.py": "d304aa04eb7ed51f9cd56e50da2561e1334863741c41301242530ebaad857c56",
  "star_field_vm.py": "fe8da0c212f9accba1c907d966b43eaef4befc52ffb6a5e9d24d7b1b5942a81e",
  "meta_vm.py": "f92d384b32de615f12e26e4cc29829a21f4879397b1d37fc2d07160ab8bade73",
  "meta_physical.py": "fa7e44a7902ce1601fd78daddc6aa772074827f1cd71faaa7ce3a52cd67fc832",
  "dogo_physical.py": "92c5f1004f48571dbda86848b8be0e5660c328bea18c1b0e51293281d53db72b",
  "dogo_native.py": "dd3d98a420adc0521c48934b38807aa874efe21b4ecc092e4d9b409458d1d82c",
  "abc_clipped.cjs": "7e9605c4fcceb18fbca8dd03edc527e5b045bb3ab719daf9ad62db9df128a0f1",
  "abc_fit.json": "de48f07f63e86779585762795913ebfe961074c4c27dbfb2e00075483ce27cee",
  "abc_transfer.json": "50603788c34fb74a44a623c32cdce4e636aca23bfcc9a8559d71814c764ce5ca"
}
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const digest=x=>sha(JSON.stringify(x))
const Q=1n<<32n,MAX=(1n<<63n)-1n,C=65536
const prior=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]]
const fields=['fixed24','fixed8','fixed72','carry']
const make=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const blank=()=>make(64,()=>[0,0,0])
const sum=v=>v.reduce((s,x)=>s+x,0)
const count=T=>sum(T.map(r=>r[0]))
const add=(r,s)=>r.map((v,j)=>v+s[j])
const vector=(v,n)=>Array.isArray(v)&&v.length===n&&make(n,i=>i in v).every(Boolean)
function valid(T){
  a(vector(T,64),'matrix')
  for(const row of T){
    a(vector(row,3)&&row.every(Number.isSafeInteger),'integer')
    const [n,x,y]=row
    a(n<=C&&n>=x&&x>=y&&y>=0,'row')
  }
}
const lowerParent=(c,N,m)=>Number((32n*Q*BigInt(prior[1][c]))/BigInt((16+N)*(24+m)))
// Encode through disjoint context partitions. Each old installable call
// receives at most C events. Combine by the original flat b,c,j address.
function encode(T){
  valid(T)
  const bins=Array(96).fill(0),contexts=[],pairs=[]
  for(let c=0;c<8;c++){
    const N=count(T.slice(8*c,8*c+8))
    a(N<=C,'context')
    contexts.push(N)
    for(let b=0;b<4;b++){
      const i=8*c+2*b,r=add(T[i],T[i+1])
      const [m,x,y]=r
      pairs.push(m)
      const triple=[m-x,x-y,y]
      for(let j=0;j<3;j++)bins[24*b+3*c+j]=triple[j]
    }
  }
  a.equal(sum(bins),count(T))
  return {contexts,pairs,bins}
}
function prefix(T){
  const {bins,contexts,pairs}=encode(T)
  const stats={points:count(T),context:Math.max(...contexts),pair:Math.max(...pairs),
    address:Math.max(...T.map(r=>r[0])),maxD:0,maxShift:0,maxChildNumerator:0,
    minSlack:Infinity,minAt:-1,minShapeSlack:Infinity,zeros:0,
    minParent:Number(Q),maxParent:0}
  const parents=make(32,i=>{
    const c=i>>2,b=i%4
    const by=make(4,j=>bins.slice(24*j+3*c,24*j+3*c+3))
    const N=sum(by.flat()),m=sum(by[b])
    a.equal(contexts[c],N)
    a.equal(pairs[i],m)
    const factor=12n*BigInt(16+N),D=factor*BigInt(24+m)
    a(D<=MAX)
    stats.maxD=Math.max(stats.maxD,Number(D))
    return make(2,h=>{
      const s=sum(by.flatMap(t=>t.slice(h+1))),p=sum(by[b].slice(h+1))
      const A=24n*(16n*BigInt(prior[h][c])+12n*BigInt(s))+factor*BigInt(p)
      a(A>=384n&&D-A>=384n,'two-sided donor')
      let r=A,v=0n
      for(const z of [11n,11n,10n]){
        const u=r<<z
        v=(v<<z)+u/D
        r=u%D
        a(u<=MAX&&v<=MAX)
        stats.maxShift=Math.max(stats.maxShift,Number(u))
      }
      a.equal(v,Q*A/D)
      a(v>=31n&&Q-v>=31n)
      stats.minParent=Math.min(stats.minParent,Number(v))
      stats.maxParent=Math.max(stats.maxParent,Number(v))
      return Number(v)
    })
  })
  const E=T.map(([n,x,y],i)=>{
    const P=parents[i>>1]
    const slack=Number(8n*BigInt(P[1])+Q*BigInt(y)-BigInt(n+8))
    const shape=8*lowerParent(i>>3,contexts[i>>3],pairs[i>>1])-n-8
    a(Number.isSafeInteger(slack)&&shape<=slack)
    if(slack<stats.minSlack){stats.minSlack=slack;stats.minAt=i}
    stats.minShapeSlack=Math.min(stats.minShapeSlack,shape)
    const row=[24,8,72,0].flatMap(m=>{
      const q=P.map((p,h)=>{
        if(!m)return p
        const U=BigInt(m*p)+Q*BigInt(h?y:x)
        a(U<=MAX)
        stats.maxChildNumerator=Math.max(stats.maxChildNumerator,Number(U))
        return Number(U/BigInt(n+m))
      })
      a(q[0]>=q[1]&&q[0]<Number(Q)&&q[1]>=0)
      return q
    })
    a.equal(row[3]>0,slack>=0)
    a.equal(row.every(x=>x>0),slack>=0)
    stats.zeros+=row.filter(x=>x===0).length
    return row
  })
  return {contexts,parents,E,stats}
}
// Within the stated nine-window contract, forecast prefixes are 2..9.
// Optionally require that the installed seed itself could also be served.
function audit(W,serveSeed=false){
  a(vector(W,9),'windows')
  let T=blank()
  return W.map((w,i)=>{
    valid(w)
    T=T.map((r,j)=>add(r,w[j]))
    const out=prefix(T)
    if(i||serveSeed)a(out.stats.minSlack>=0,'zero at '+(i+1))
    return {T,...out}
  })
}
function tune(E,w,Y){
  return w.map((row,c)=>{
    const truth=Y.slice(8*c,8*c+8)
    const loss=make(4,k=>make(2,h=>truth.reduce((s,r,j)=>{
      const p=BigInt(E[8*c+j][2*k+h]),x=BigInt(r[1+h])
      return s+(BigInt(r[0])-x)*p*p+x*(Q-p)**2n
    },0n)))
    const beats=(x,y)=>Number(x[0]<y[0]&&x[1]<y[1])
    return row.map((v,k)=>{
      const votes=count(truth)<16?0:sum(loss.map(t=>beats(loss[k],t)-beats(t,loss[k])))
      const next=(Math.trunc(3*v/4)||0)+2*votes
      a(Math.abs(next)<=24)
      return next
    })
  })
}
function digits(z,k){
  const d=make(k,j=>Math.floor(z/7**j)%7)
  a.equal(d.reduceRight((v,x)=>7*v+x,0),z)
  return d
}
function replay(W,initial){
  const frames=audit(W),folds=[],trace=[],steps=[]
  let w=make(8,()=>[0,0,0,0]),previous=initial,adaptive
  a(vector(previous,1216)&&previous.every(v=>Number.isInteger(v)&&v>=0&&v<=6))
  function record(i,tag){
    const next=frames[i].T.flat().flatMap(x=>digits(x,6))
      .concat(w.flat().flatMap(v=>digits(v+24,2)))
    a.equal(next.length,1216)
    steps.push({tag,writes:next.filter((v,j)=>previous[j]!==v).length})
    previous=next
  }
  record(0,'seed')
  for(let i=1;i<9;i++){
    const E=frames[i].E,picks=w.map(r=>r.indexOf(Math.max(...r)))
    trace.push({weights:w,picks})
    adaptive=E.map((e,j)=>e.slice(2*picks[j>>3],2*picks[j>>3]+2))
    record(i,'count'+i)
    folds.push(digest([adaptive,E]))
    if(i<8){
      w=tune(E,w,W[i+1])
      record(i,'votes'+i)
    }
  }
  const {E,contexts}=frames[8]
  const tables=Object.fromEntries(fields.map((name,k)=>[name,E.map(v=>v.slice(2*k,2*k+2))]))
  tables.adaptive=adaptive
  w=make(8,()=>[0,1,0,0])
  record(8,'fixed8')
  const forecasts=Object.fromEntries(Object.entries(tables).map(([k,P])=>[k,digest(P)]))
  const points=sum(contexts)
  const first=frames.findIndex(v=>v.stats.points>C)
  const data={points,contexts,originalTotalGuard:points<=C,firstOver:first<0?null:first+1,
    prefix:frames.map(v=>v.stats),
    oracle:{steps,wrote:sum(steps.map(v=>v.writes)),folds,trace:digest(trace),forecasts,readout:forecasts.fixed8}}
  return {data,tables,trace,hold:frames[0].E.map(v=>v.slice(6,8))}
}

// A logical oracle cannot itself establish physical execution or bit preservation.
// This comparator checks the supplied receipt against independent integer predictions.
function checkPhysical(r,data){
  const o=data.oracle
  a.equal(r.parent,'3d27fff5a036e58ecdd8817b25c5a637d6c813a1bf1448c8fdc223683d15f57c')
  a.equal(r.points,data.points)
  a.equal(r.restored,17)
  a.equal(r.protected,1017*1024)
  a.equal(r.controller.program,'f20cb143cc7535152a42ab82ae7fab68f77c74ab194079430b4f0133fc681427')
  a.equal(r.controller.good,1104)
  a.equal(r.controller.denied,12)
  a.equal(r.policy.sha256,'6702d2086796752e5362489445c562fddb1ad947f4e49b63d3456b05867cfc71')
  a.equal(r.policy.success,128)
  a.equal(r.policy.denied,0)
  a.equal(new Set(r.steps.map(s=>s.pin)).size,17)
  a(r.steps.every(s=>Number.isFinite(s.err)&&s.err>=0&&s.err<.25&&
    typeof s.pin==='string'&&/^[a-f0-9]{64}$/.test(s.pin)))
  a.deepEqual(r.steps.map(({tag,writes})=>({tag,writes})),o.steps)
  a.equal(r.wrote,o.wrote)
  a.deepEqual(r.folds,o.folds)
  a.equal(r.trace,o.trace)
  for(const k of Object.keys(o.forecasts))a.equal(r.forecasts[k],o.forecasts[k])
  a.equal(r.readout,o.readout)
  return {points:r.points,steps:r.steps.length,writes:r.wrote,folds:r.folds.length,readout:r.readout}
}
function fails(f,why){
  let caught=false
  try{f()}catch(e){caught=true;if(why)a(e.message.includes(why),e.message)}
  a(caught,'negative control unexpectedly passed')
}
function selftest(){
  const fit=require('./abc_clipped.cjs').fit
  const empty=()=>make(9,blank)
  const concentration=(c,n)=>{
    const T=blank()
    T[8*c]=[n,0,0]
    return T
  }
  const limits=make(8,c=>{
    let last=-1
    for(let n=0;n<=C;n++){
      if(8*lowerParent(c,n,n)>=n+8){a.equal(last,n-1);last=n}
    }
    a(prefix(concentration(c,last)).stats.minSlack>=0)
    a(prefix(concentration(c,last+1)).stats.minSlack<0)
    return last
  })
  a.equal(Math.min(...limits),10304)
  const tight=prefix(concentration(6,10304))
  a.equal(tight.stats.minSlack,0)
  a.equal(tight.E[48][3],1)
  const z=empty()
  z[1]=concentration(6,10305)
  const u=prefix(z[1])
  a.equal(u.parents[24][1],1289)
  a.equal(u.stats.minSlack,-1)
  a.equal(u.E[48][3],0)
  const old=fit(z)
  a.equal(old.forecasts.fixed8[48][1],1)
  a.equal(old.clipLog[1].fixed8[1][0],1)
  fails(()=>audit(z),'zero at 2')
  z[2][48]=[1,1,1]
  const last=prefix(z[1].map((v,i)=>add(v,z[2][i])))
  a(last.stats.minSlack>=0)
  fails(()=>audit(z),'zero at 2')
  const seed=empty()
  seed[0]=z[1];seed[1]=z[2]
  audit(seed)
  fails(()=>audit(seed,true),'zero at 1')
  const bad=empty()
  bad[2][0]=[32769,1,1];bad[2][2]=[32768,1,1]
  fails(()=>audit(bad),'context')
  const b=empty()
  for(const row of [[65537,0,0],[1,2,0],[1,0,1],[0,0,-1],['1',0,0],
    [true,0,0],[1.5,0,0],[NaN,0,0],[2**53,1,1],[1,1]]){
    b[0][3]=row
    fails(()=>audit(b))
  }
  fails(()=>audit([]),'windows')
  b[0]=blank().slice(1)
  fails(()=>audit(b),'matrix')
  const all=empty()
  for(let c=0;c<8;c++)all[1][8*c]=[C,C,C]
  const peak=audit(all)[8].stats
  a.equal(peak.points,C*8)
  a.equal(peak.maxD,12*(16+C)*(24+C))
  a(BigInt(peak.maxD)*2048n<=MAX)
  a(BigInt(peak.maxD)*Q>MAX)
  a(BigInt(65548)*(16n+65536n)*(24n+65536n)*2048n<=MAX)
  a(!Number.isSafeInteger(4*Number(Q)*peak.points))
  fails(()=>fit(all))
  all[1][0]=[C-1,C-1,C-1]
  a.equal(count(fit(all).state),C*8-1)
  all[1][0]=[C,C,C]
  all[2][2]=[1,0,0]
  fails(()=>audit(all),'context')
  return {allConcentrations:8*(C+1),limits,
    zero:{context:6,child:48,n:10305,parent:u.parents[24][1],
      fixed8:u.E[48][3],clipped:old.forecasts.fixed8[48][1],slack:u.stats.minSlack,
      recoveredFinal:last.stats.minSlack,invalidInterior:true,seedOnlyDistinguished:true},
    contextRejected:65537,malformedRejected:12,peakPoints:peak.points,peakD:peak.maxD,
    peakShiftBound:2048*peak.maxD,peakChildNumeratorBound:(C+72)*Number(Q),
    abcFitRejectsPeak:true}
}
function run(){
  const parsed={}
  for(const [f,id] of Object.entries(pins)){
    const src=fs.readFileSync(__dirname+'/'+f,'utf8')
    a.equal(sha(src),id,f)
    if(f.endsWith('.json'))parsed[f]=JSON.parse(src)
  }
  const initial=parsed['star_isolated.json'].manifest.digits
  const x=parsed['redial_train.json'],y=parsed['redial_fit.json']
  a.equal(y.train,pins['redial_train.json'])
  a.equal(y.pin,x.pin)
  const fit=require('./abc_clipped.cjs').fit
  function branch(key,name,dialogs){
    const windows=x[key],actual=y[name]
    let lo=0
    windows.forEach(({lo:start,hi},j)=>{
      a.equal(start,lo)
      lo=j<2?512*(j+1):1024+Math.floor((dialogs-1024)*(j-1)/7)
      a.equal(hi,lo)
    })
    const W=windows.map(w=>w.full)
    const {data,tables,trace,hold}=replay(W,initial)
    a.equal(actual.n,data.points)
    a.deepEqual(hold,actual.forecasts.hold)
    let A=blank()
    const negative=W.flatMap((w,i)=>{
      A=A.map(([n],j)=>[n+w[j][0],0,0])
      const s=prefix(A).stats
      a.equal(s.minSlack,data.prefix[i].minShapeSlack)
      return i&&s.zeros>0?[i+1]:[]
    })
    const old=fit(W)
    a.deepEqual(old.clipLog,actual.clips)
    a.equal(sum(actual.clips.flatMap(v=>Object.values(v).flat(2))),0)
    a.deepEqual(old.trace.map(({picks,weights})=>({weights,picks})),trace)
    for(const [k,P] of Object.entries(tables)){
      a.deepEqual(P,actual.forecasts[k])
      a.deepEqual(P,old.forecasts[k])
    }
    a.deepEqual(old.forecasts.hold,hold)
    a(data.prefix.every(v=>v.zeros===0))
    return {...data,dialogs,comparedTables:6,fitClips:0,zeroLabelShapeFailures:negative}
  }
  const abc=replay(parsed['abc_fit.json'].train.map(w=>w.full),initial).data
  const ref=parsed['abc_transfer.json']
  const abcControl=checkPhysical(ref,abc)
  fails(()=>checkPhysical({...ref,trace:ref.readout},abc))
  fails(()=>checkPhysical({...ref,folds:ref.folds.slice(1)},abc))
  fails(()=>checkPhysical({...ref,steps:ref.steps.map((v,i)=>i?v:{...v,err:.25})},abc))
  const main=branch('train','main',5632),extended=branch('extended','extended',10006)
  a.equal(main.points,49305);a.equal(extended.points,89680)
  a.equal(extended.firstOver,8)
  return {source:'32846f3eb9f4e7d24ddae80c8f732e16f101360e',selftest:selftest(),
    abcControl,main,extended}
}
module.exports={prefix,audit,replay,checkPhysical,selftest,run}
if(require.main===module)console.log(JSON.stringify(run()))
