'use strict'
// Standalone audit of the sealed ABCD forecast, two test panels and score table.
// No import of the fitting, source-processing or scoring implementations.
const assert=require('node:assert/strict')
const hash=s=>require('node:crypto').createHash('sha256').update(s).digest('hex')
const LOCK='5a8876fc232a2c647e86605e8d7ce8abd3469b686ba7a78584f2450d3086592c'
const protocol='ABCD-v1.1-dev-gate-Q32-clipped-exact-v2'
const fields=['full','distinct'],refs=['carry','fixed8','adaptive']
const experts=['fixed24','fixed8','fixed72','carry']
const pairs={coneAdaptive:['carry','adaptive'],coneFixed8:['carry','fixed8'],
  coneFrom8:['fixed8','adaptive'],proposal:['fixed8','adaptive']}
const names=experts.concat('hold','adaptive',Object.keys(pairs),'U')
const Q=4294967296,q=4294967296n,L=10n**30n,unit=L/1000000000n
const short=Number.isSafeInteger
const num=(n,l=0,r=524287)=>assert(short(n)&&n>=l&&n<=r,'out of range: '+n)
const array=(v,n)=>assert(Array.isArray(v)&&v.length===n,'array length '+n)
const keys=(v,list)=>assert.deepEqual(Object.keys(v).sort(),list.slice().sort())
const list=(n,fn)=>Array.from({length:n},(_,j)=>fn(j))
const digits=x=>assert(typeof x==='string'&&String(BigInt(x))===x)
const sum=a=>a.reduce((x,y)=>x+y,0)
const abs=x=>x<0n?-x:x
const different=(a,b)=>a[0]!==b[0]||a[1]!==b[1]
const legal=k=>Number.isInteger(k)&&k>0&&k<=4096&&(k&(k-1))===0
const memo=new Map()
// At most four ranks per horizon suffice, including ties. Enumerate all
// score rankings once to check each recorded vote increment is attainable.
function votes(){
  const out=new Set(),orders=list(256,i=>list(4,k=>(i>>(2*k))&3))
  for(const x of orders)for(const y of orders){
    const v=[0,0,0,0]
    for(let a=0;a<4;a++)for(let b=0;b<4;b++)if(x[a]<x[b]&&y[a]<y[b]){
      v[a]++;v[b]--
    }
    out.add(v.join(','))
  }
  return out
}
let increments
function checkPlan(p){
  assert.equal(p.protocol,protocol)
  assert(/^[0-9a-f]{64}$/.test(p.trainingDigest))
  array(p.hi,9);p.hi.forEach(x=>num(x,1,5632))
  assert.equal(p.hi[0],512);assert.equal(p.hi[1],1024)
  const widths=list(7,i=>p.hi[i+2]-p.hi[i+1])
  assert(Math.min(...widths)>0&&Math.max(...widths)-Math.min(...widths)<=1)
  array(p.train,9);array(p.dev,2)
  for(const panel of [...p.train,...p.dev]){
    keys(panel,fields);num(panel.full);num(panel.distinct,0,panel.full)
  }
  assert(p.train.every(r=>r.full>0))
  const count=sum(p.train.map(r=>r.full))
  num(count);assert.equal(count,p.trainEvents)
  assert.equal(count<=65536,p.physicalCapacity)
  assert.equal(p.capacityStatus,count<=65536?'counts-within-limit-only':'statistical-only-exceeds-65536')
  // Worst case at both endpoints uses min(successes,12-successes)=1.
  const margin=Number((32n*q)/((16n+BigInt(count))*(24n+BigInt(count))))
  array(p.clipLog,9)
  let clips=0
  for(const c of p.clipLog){
    keys(c,['parent','fixed8','fixed24','fixed72'])
    for(const [name,v] of Object.entries(c)){
      array(v,2)
      for(const row of v){
        array(row,2);row.forEach(t=>num(t,0,64));num(sum(row),0,name==='parent'?32:64)
        if(name==='parent'&&margin>=1)assert.equal(sum(row),0)
        clips+=sum(row)
      }
    }
  }
  assert.equal(p.clipped,clips)
  increments??=votes()
  array(p.trace,8)
  for(let j=0;j<8;j++){
    const {weights,picks}=p.trace[j]
    array(weights,8);array(picks,8)
    for(let i=0;i<8;i++){
      const w=weights[i]
      array(w,4);w.forEach(x=>num(x,-24,24))
      assert.equal(picks[i],w.indexOf(Math.max(...w)))
      if(!j)assert.deepEqual(w,[0,0,0,0])
      else{
        const prev=p.trace[j-1].weights[i]
        const v=w.map((u,k)=>(u-Math.trunc(.75*prev[k]))/2)
        assert(increments.has(v.join(',')),'unattainable two-horizon votes')
      }
    }
  }
  const F=p.forecasts
  keys(F,names)
  for(const table of Object.values(F)){
    array(table,64)
    for(const r of table){array(r,2);num(r[0],1,Q-1);num(r[1],1,r[0])}
  }
  for(let i=0;i<64;i++){
    const expert=experts[p.trace[7].picks[Math.floor(i/8)]]
    assert.deepEqual(F.adaptive[i],F[expert][i])
    for(const k of ['hold','carry']){
      assert.deepEqual(F[k][i],F[k][i^1])
      assert(F[k][i].every(x=>x>=margin&&Q-x>=margin))
    }
    for(const h of [0,1]){
      const sequence=['carry','fixed72','fixed24','fixed8'].map(k=>F[k][i][h])
      assert([1,-1].some(s=>sequence.every((x,j)=>!j||s*(x-sequence[j-1])>=0)))
    }
  }
  keys(p.selection,Object.keys(pairs))
  for(const [k,[base,goal]] of Object.entries(pairs)){
    const u=p.selection[k],A=F[base],B=F[goal]
    const available=sum(A.map((v,i)=>Number(different(v,B[i]))))
    num(u.offered,0,available);num(u.changed,0,u.offered)
    assert(u.common===0||legal(u.common))
    array(u.mixed,2);u.mixed.forEach(v=>num(v,0,10))
    array(u.steps,u.changed)
    const rebuilt=A.slice()
    let last=-1
    for(const step of u.steps){
      array(step,2)
      const [i,r]=step
      num(i,last+1,63);last=i
      assert(legal(r)&&r>=u.common)
      rebuilt[i]=A[i].map((x,h)=>x+Math.floor((B[i][h]-x)*r/4096))
      assert(different(rebuilt[i],A[i]))
    }
    assert.deepEqual(rebuilt,F[k])
    array(u.gains,2)
    for(const v of u.gains){
      array(v,4)
      for(const x of v){digits(x);assert(BigInt(x)>=0n);if(!u.changed)assert.equal(x,'0')}
    }
  }
  array(p.firstTick,2)
  for(const [h,row] of p.firstTick.entries()){
    for(const x of [row.cells,row.unsupported,row.exceptions])num(x,0,64)
    assert.equal(row.cells+row.unsupported,F.fixed8.filter((r,i)=>r[h]!==F.adaptive[i][h]).length)
    num(row.exceptions,0,row.cells)
    if(!row.cells)assert.equal(row.minimum,null)
    else{assert(short(row.minimum));assert.equal(row.minimum<=0,row.exceptions>0)}
  }
  const cert=p.carryCertificate
  array(cert.byRow,2)
  let negative=0
  for(const w of cert.byRow){
    array(w,2)
    for(const r of w){
      array(r,4);r.forEach(x=>{digits(x);if(BigInt(x)<0n)negative++})
    }
  }
  assert.equal(cert.ok,negative===0)
  const why=[]
  if(p.dev.some(x=>!x.full))why.push('empty-review-block')
  if(!p.selection.proposal.changed)why.push('identical-to-fixed8')
  if(negative)why.push('carry-not-certified')
  assert.deepEqual(p.reasons,why)
  assert.equal(p.accepted,why.length===0)
  assert.deepEqual(F.U,why.length?F.fixed8:F.proposal)
  return {trainingPositions:count,parentMinTicks:margin,clipped:clips,within65536:p.physicalCapacity,
    changedProposalRows:p.selection.proposal.changed,negativeCarryChecks:negative,
    accepted:p.accepted,reasons:why,choices:p.trace[7].picks.map(k=>experts[k])}
}

// Independent calculus check of the decimal NLL. For 0<=a/b<=1/3,
// sum the first 48 terms of 2 atanh(a/b) with outward rounding.
function series(a,b){
  if(!a)return [0n,0n]
  assert(a>0n&&a*3n<=b)
  let x=a,y=b,lo=0n
  for(let d=1n;d<97n;d+=2n){
    lo+=(2n*L*x)/(y*d)
    x*=a*a;y*=b*b
  }
  const tail=2n*L*x*b*b/(97n*y*(b*b-a*a))
  return [lo,lo+49n+tail]
}
const logTwo=series(1n,3n)
function surprisal(a){
  if(memo.has(a))return memo.get(a)
  num(a,1,Q-1)
  let b=BigInt(a),k=0n
  while(2n*b<=q){k++;b*=2n}
  const range=series(q-b,q+b).map((x,j)=>x+k*logTwo[j])
  memo.set(a,range)
  return range
}
function bucket(u){
  let b=0
  while(b<9&&u>=((BigInt(b+1)*q+9n)/10n))b++
  return b
}
function categories(row){
  array(row,3)
  const [m,n,l]=row
  num(m);num(n,0,m);num(l,0,n)
  return [m-n,n-l,l]
}
function testPanel(t){
  if(Object.hasOwn(t,'dialogs')){
    keys(t,['dialogs','duplicates','hi',...fields])
    num(t.dialogs);num(t.duplicates,0,t.dialogs);assert.equal(t.dialogs,t.hi)
  }else keys(t,fields)
  for(const k of fields){array(t[k],64);t[k].forEach(categories)}
  for(let i=0;i<64;i++)categories(t.full[i].map((v,h)=>v-t.distinct[i][h]))
  const pos={}
  for(const k of fields){pos[k]=sum(t[k].map(r=>r[0]));num(pos[k])}
  if(t.duplicates===0)assert.equal(pos.full,pos.distinct)
  return pos
}
function vector(T,F,h){
  const terms=new Map(),residual=Array(10).fill(0n)
  let square=0n,errors=0,compat=0
  for(let i=0;i<64;i++){
    const p=F[i][h],u=BigInt(p)
    num(p,1,Q-1)
    const counts=categories(T[i])
    for(let j=0;j<3;j++)if(counts[j]){
      const mult=BigInt(counts[j]),observed=j>h
      const delta=observed?u-q:u
      residual[bucket(u)]+=mult*delta
      square+=mult*delta*delta
      if((p>=2147483648)!==observed)errors+=counts[j]
      const mass=observed?p:Q-p
      terms.set(mass,(terms.get(mass)||0n)+mult)
    }
    // Compatibility only, never the sole basis for strict improvement.
    const yes=T[i][1+h],no=T[i][0]-yes
    compat-=yes*Math.log(p/Q)+no*Math.log1p(-p/Q)
  }
  const e=residual.reduce((s,x)=>s+abs(x),0n)
  let lo=0n,hi=0n,product=1n
  for(const [mass,count] of terms){
    const [l,r]=surprisal(mass)
    lo+=l*count;hi+=r*count
    product*=BigInt(mass)**count
  }
  const nearest=x=>(x+unit/2n)/unit
  const oracle=nearest(lo)===nearest(hi)?String(nearest(lo)):null
  const display=Number(compat.toFixed(9))
  const displayNano=String(BigInt(compat.toFixed(9).replace('.','')))
  const score=[display,Number(square)/2**64,Number(e)/Q,errors,String(square)]
  return {score,square,e,errors,product,oracle,displayNano,lo,hi}
}
function compare(x,y){
  const reported=x.score[0]<y.score[0],exact=x.product>y.product,tie=x.product===y.product
  if(x.hi<y.lo)assert(exact)
  if(y.hi<x.lo)assert(!exact&&!tie)
  if(tie)assert(x.hi>=y.lo&&y.hi>=x.lo)
  const b=x.square<y.square,c=x.e<=y.e,d=x.errors<=y.errors
  const quality=b&&c&&d
  return {main:[reported&&exact,b,c,d],nll:[reported,exact,tie],passes:quality&&reported&&exact,
    exactPasses:quality&&exact,reportedPasses:quality&&reported}
}
function calibratedShift(F,T,h){
  const rows=[],r=list(10,()=>0n),d=r.slice()
  for(let i=0;i<64;i++){
    const base=BigInt(F.fixed8[i][h]),u=BigInt(F.proposal[i][h])
    const a=bucket(base),b=bucket(u)
    const weight=BigInt(T[i][0]),obs=BigInt(T[i][1+h])*q
    r[a]+=weight*base-obs
    if(base===u)continue
    rows.push([i,T[i][0],T[i][1+h],Number(base),Number(u),a,b])
    d[a]-=weight*base-obs;d[b]+=weight*u-obs
  }
  const bins=[]
  for(let b=0;b<10;b++)if(d[b]!==0n){
    bins.push([b,String(r[b]),String(d[b]),String(abs(r[b]+d[b])-abs(r[b]))])
  }
  return {rows,bins}
}
// Post hoc impossibility witness on this specific sealed panel.
// Allow ANY independent far Q32 prediction in the endpoint interval at
// every supported address, dropping the fit and review constraints entirely.
function farEnvelope(F,T,carryECE){
  const nodes=[]
  for(let i=0;i<64;i++){
    const [n,,y]=T[i]
    if(!n)continue
    const p=F.fixed8[i][1],r=F.adaptive[i][1]
    const lo=BigInt(Math.min(p,r)),hi=BigInt(Math.max(p,r)),choices=[]
    for(let b=bucket(lo);b<=bucket(hi);b++){
      const from=(BigInt(b)*q+9n)/10n,to=(BigInt(b+1)*q+9n)/10n-1n
      const a=from>lo?from:lo,z=to<hi?to:hi
      assert(a<=z&&bucket(a)===b&&bucket(z)===b)
      choices.push({b,a,z})
    }
    nodes.push({i,n:BigInt(n),target:BigInt(y)*q,choices})
  }
  const cross=nodes.filter(r=>r.choices.length>1).map(r=>[r.i,r.choices.map(c=>c.b)])
  const cases=cross.reduce((n,r)=>n*r[1].length,1)
  // Explicit enumeration is intended for this panel's six cases only.
  if(cases>4096)return {cross,cases,verified:false}
  const combinations=[]
  let best=null,witness=null,intervals=null
  for(let j=0;j<cases;j++){
    const lower=Array(10).fill(0n),upper=lower.slice(),bins=[]
    let code=j
    const chosen=nodes.map(({choices,n,target})=>{
      const c=choices[code%choices.length]
      code=Math.floor(code/choices.length)
      if(choices.length>1)bins.push(c.b)
      lower[c.b]+=n*c.a-target
      upper[c.b]+=n*c.z-target
      return c
    })
    let bound=0n
    for(let b=0;b<10;b++){
      assert(lower[b]<=upper[b])
      if(lower[b]>0n)bound+=lower[b]
      if(upper[b]<0n)bound-=upper[b]
    }
    combinations.push([bins,String(bound)])
    if(best!==null&&best<=bound)continue
    best=bound
    intervals=lower.map((x,b)=>[String(x),String(upper[b])])
    const changes=[]
    let attainable=true
    const residual=Array(10).fill(0n)
    for(const [k,{i,n,target}] of nodes.entries()){
      const {a,z,b}=chosen[k],v=lower[b]>=0n?a:z
      residual[b]+=n*v-target
      if(v===BigInt(F.fixed8[i][1]))continue
      if(v!==BigInt(F.adaptive[i][1]))attainable=false
      changes.push(i)
    }
    witness=attainable&&residual.reduce((s,v)=>s+abs(v),0n)===bound?changes:null
  }
  if(witness){
    // One shared endpoint choice per address preserves the nested horizons.
    const W=F.fixed8.map((r,i)=>witness.includes(i)?F.adaptive[i]:r)
    assert.equal(vector(T,W,1).e,best)
  }
  return {verified:true,cross,cases,combinations,intervals,binaryWitness:witness,
    bound:String(best),carry:String(carryECE),excess:String(best-carryECE),impossible:best>carryECE}
}

function verifyPanel(F,T,given,label,audit){
  const passTypes=['passes','exactPasses','reportedPasses']
  keys(given,['scores','changes','nllChecks','mainChecks',...passTypes])
  for(const k of ['scores','changes','nllChecks',...passTypes])keys(given[k],names)
  keys(given.mainChecks,refs)
  const tables={}
  for(const k of names){
    tables[k]=list(2,h=>vector(T,F[k],h))
    array(given.scores[k],2)
    for(const [h,v] of tables[k].entries()){
      assert.deepEqual(given.scores[k][h],v.score,'score '+label+'/'+k+'/'+h)
      audit.vectors++
      if(v.oracle===null)audit.undecided.push([label,k,h])
      else if(v.oracle!==v.displayNano)audit.displayDifferences.push([label,k,h,v.displayNano,v.oracle])
      if(k==='U'||k==='proposal'||refs.includes(k)){
        audit.integerMetrics.push([label,k,h,v.oracle,String(v.square),String(v.e),v.errors])
      }
    }
  }
  audit.farEnvelope[label]=farEnvelope(F,T,tables.carry[1].e)
  for(const h of [0,1]){
    const shift=calibratedShift(F,T,h)
    const amount=shift.bins.reduce((v,r)=>v+BigInt(r[3]),0n)
    assert.equal(amount,tables.proposal[h].e-tables.fixed8[h].e)
    audit.proposalShift.push({label,h,...shift})
  }
  const result={}
  for(const k of names){
    result[k]={}
    for(const b of ['changes','nllChecks',...passTypes])keys(given[b][k],refs)
    for(const ref of refs){
      const cases=tables[k].map((v,h)=>compare(v,tables[ref][h]))
      audit.comparisons+=cases.length
      const diffs=list(2,h=>{
        let moved=0,flipped=0
        for(const [i,[n]] of T.entries()){
          const a=F[k][i][h],b=F[ref][i][h]
          if(a!==b)moved+=n
          if((a<Q/2)!==(b<Q/2))flipped+=n
        }
        return [moved,flipped]
      })
      assert.deepEqual(given.changes[k][ref],diffs)
      assert.deepEqual(given.nllChecks[k][ref],cases.map(u=>u.nll))
      if(k==='U')assert.deepEqual(given.mainChecks[ref],cases.map(u=>u.main))
      const totals={}
      for(const type of passTypes){
        totals[type]=cases.every(v=>v[type])
        assert.equal(given[type][k][ref],totals[type])
      }
      result[k][ref]=totals
      if(k==='U'||k==='proposal'||k==='adaptive'){
        for(const [h,v] of cases.entries()){
          const x=tables[k][h],y=tables[ref][h]
          audit.contrasts.push([label,k,ref,h,diffs[h],v.main,
            x.oracle!==null&&y.oracle!==null?String(BigInt(x.oracle)-BigInt(y.oracle)):null,
            String(x.square-y.square),String(x.e-y.e),x.errors-y.errors])
        }
      }
    }
  }
  return result
}
function verify(planBytes,testBytes,scoreBytes,expected){
  assert.equal(hash(planBytes),expected,'different sealed plan')
  const p=JSON.parse(planBytes),plan=checkPlan(p)
  const t=JSON.parse(testBytes),z=JSON.parse(scoreBytes)
  keys(z,['protocol','planSha256','physicalCapacity','accepted','reasons','clipped',
    'positions','panels','passed','alsoBeatsAdaptive','reportedPassed','exactPassed'])
  for(const k of ['protocol','physicalCapacity','accepted','reasons','clipped'])assert.deepEqual(z[k],p[k])
  assert.equal(z.planSha256,expected)
  const positions=testPanel(t)
  keys(z.positions,fields);keys(z.panels,fields)
  const stats={vectors:0,comparisons:0,undecided:[],displayDifferences:[],integerMetrics:[],contrasts:[],proposalShift:[],farEnvelope:{}}
  const checked=[]
  for(const k of fields){
    assert.equal(z.positions[k],positions[k])
    if(positions[k])checked.push(verifyPanel(p.forecasts,t[k],z.panels[k],k,stats))
    else assert.equal(z.panels[k],null)
  }
  const sweeps={}
  for(const ref of refs)sweeps[ref]=names.filter(k=>checked.length===2&&checked.every(row=>row[k][ref].passes))
  sweeps.joint=sweeps.carry.filter(k=>sweeps.fixed8.includes(k))
  const both=(type,ref)=>checked.length===2&&checked.every(row=>row.U[ref][type])
  const accept=type=>p.accepted&&both(type,'fixed8')&&both(type,'carry')
  const passed=accept('passes')
  const flags={passed,alsoBeatsAdaptive:passed&&both('passes','adaptive'),
    reportedPassed:accept('reportedPasses'),exactPassed:accept('exactPasses')}
  for(const k in flags)assert.equal(z[k],flags[k])
  const inputHashes={abc_fit_plan:expected,abc_test:hash(testBytes),abc_scores:hash(scoreBytes)}
  return {protocol,inputHashes,plan,positions,flags,sweeps,...stats}
}

// Synthetic counterexamples. No access to the ABCD files in this mode.
function selftest(){
  const expectFailure=f=>{
    let failed=false
    try{f()}catch(e){failed=true}
    assert(failed)
  }
  for(let j=1;j<=9;j++){
    const point=(BigInt(j)*q+9n)/10n
    assert.equal(bucket(point-1n),j-1);assert.equal(bucket(point),j)
  }
  assert.equal(bucket(1n),0);assert.equal(bucket(q-1n),9)
  const empty=()=>list(64,()=>[0,0,0]),half=()=>list(64,()=>[Q/2,Q/2])
  const T=empty(),A=half(),B=half(),n=4501
  A[0]=[Q/4,Q/4];A[2]=[9*Q/16,9*Q/16]
  B[0]=B[2]=[3*Q/8,3*Q/8]
  T[0]=T[2]=[n,n,n];T[4]=[n,0,0];T[10]=[2*n,2*n,0]
  const x=vector(T,A,0),y=vector(T,B,0)
  assert.equal(x.product,y.product)
  assert.equal(x.oracle,'18188991314713')
  assert.equal(x.oracle,y.oracle)
  assert(!compare(x,y).passes&&!compare(y,x).passes)
  const two=empty(),middle=half(),off=half()
  two[0]=[2,1,1]
  off[0]=[Q/2+1,Q/2-1]
  for(const h of [0,1]){
    const z=vector(two,middle,h),w=vector(two,off,h)
    assert.equal(z.errors,1)
    assert.equal(z.product-w.product,1n)
    assert.equal(w.square-z.square,2n)
    assert.equal(z.score[1],w.score[1])
    assert.equal(z.oracle,w.oracle)
    const check=compare(z,w)
    assert(check.exactPasses&&!check.passes)
  }
  const extremes=half()
  extremes[0]=[Q-1,1]
  for(const h of [0,1])assert.equal(vector(two,extremes,h).product,q-1n)
  for(const p of [0,Q,-1,1.5]){
    const invalid=half();invalid[0]=[p,p]
    expectFailure(()=>vector(two,invalid,0))
  }
  for(const r of [[1,2,1],[3,1,2],[2,0,-1],[1.25,1,0]])expectFailure(()=>categories(r))
  const bad=empty();bad[0]=[1,1,0]
  expectFailure(()=>testPanel({full:two,distinct:bad}))
  const bound=n=>Number((32n*q)/((16n+BigInt(n))*(24n+BigInt(n))))
  assert.equal(bound(65536),31)
  assert.equal(bound(370707),1)
  assert.equal(bound(370708),0)
  return {synthetic:true,binEdges:18,exactTieNllNano:x.oracle,
    tinyLikelihoodDifference:1,tinyBrierDifference:2,parentLowerAt65536:31,
    firstPossibleParentZero:370708}
}
module.exports={verify,selftest}
if(require.main===module){
  const fs=require('node:fs'),args=process.argv.slice(2)
  const read=k=>fs.readFileSync(__dirname+'/'+k+'.json','utf8')
  if(args.length===1&&args[0]==='selftest')console.log(JSON.stringify(selftest()))
  else if(!args.length){
    const s=read('abc_fit_plan')
    assert.equal(hash(s),LOCK)
    const result=verify(s,read('abc_test'),read('abc_scores'),LOCK)
    console.log(JSON.stringify({selftest:selftest(),...result}))
  }else throw Error('node abc_independent.cjs [selftest]')
}
