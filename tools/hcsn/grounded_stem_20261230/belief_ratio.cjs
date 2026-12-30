"use strict"
// Projective, positive, finite state filter. No device actions.
// Values are native BigInts. This is a separate arithmetic interface from Fraction.
const Q=1n<<48n, MAX=(1n<<64n)-1n
function need(x,m){if(!x)throw Error(m)}
const sum=x=>x.reduce((a,b)=>a+b,0n)
const bits=x=>x===0n?0:x.toString(2).length
const nonneg=x=>typeof x==='bigint'&&x>=0n
function total(x,max){
  need(Array.isArray(x)&&x.length>=1&&x.length<=8,'dimension')
  for(let i=0;i<x.length;i++) need(nonneg(x[i])&&bits(x[i])<=max,'mass')
  return sum(x)
}
function gcd(a,b){while(b){const r=a%b;a=b;b=r}return a}
function reduced(x){
  const g=x.reduce(gcd,0n)
  need(g>0n,'zero normalization')
  return g===1n?x:x.map(t=>t/g)
}
function tv(p,q){
  const a=sum(p), b=sum(q)
  need(a>0n&&b>0n&&p.length===q.length,'TV')
  const d=p.map((x,i)=>x*b-q[i]*a)
  return [sum(d.filter(x=>x>0n)),a*b]
}
function bounds(m,e,span){
  need(Number.isInteger(m)&&m>=2&&m<=56&&Number.isInteger(e)&&e>=2&&e<=16&&m+e<=64,'layout')
  need(Number.isInteger(span)&&span>=0&&span<=4096,'budget')
  return {m,e,span,cap:Math.min(span,2**e-1)}
}
function validate(cfg){
  const c=bounds(cfg.m,cfg.e,cfg.span)
  need(c.cap===cfg.cap,'bad cap')
}
function unpack(words,cfg){
  validate(cfg)
  const mask=(1n<<BigInt(cfg.m))-1n
  need(Array.isArray(words)&&words.length>=1&&words.length<=8,'word count')
  let hasZeroExponent=false
  const masses=[]
  for(let i=0;i<words.length;i++){
    const w=words[i]
    need(nonneg(w)&&bits(w)<=cfg.e+cfg.m,'word')
    if(!w){masses.push(0n);continue}
    const x=w&mask, shift=Number(w>>BigInt(cfg.m))
    need(bits(x)===cfg.m&&shift<=cfg.cap,'not normalized')
    if(!shift)hasZeroExponent=true
    masses.push(x<<BigInt(shift))
  }
  need(hasZeroExponent,'missing origin')
  return masses
}
function pack(u,cfg,previous=Q){
  validate(cfg)
  need(typeof previous==='bigint'&&previous>=Q&&previous<=MAX,'certificate')
  need(total(u,cfg.cap+cfg.m+68)>0n,'impossible')
  let origin=Infinity
  const raw=u.map(x=>{
    if(!x)return null
    let shift=bits(x)-cfg.m
    let m=shift>0?(x+(1n<<BigInt(shift-1)))>>BigInt(shift):x<<BigInt(-shift)
    if(bits(m)>cfg.m){m>>=1n;shift++}
    origin=Math.min(origin,shift)
    return [m,shift]
  })
  const words=raw.map(t=>{
    if(!t)return 0n
    const exp=t[1]-origin
    need(exp<=cfg.cap,'exponent span')
    return t[0]|(BigInt(exp)<<BigInt(cfg.m))
  })
  const q=unpack(words,cfg)
  let lo=-1,hi=-1
  for(let i=0;i<u.length;i++){
    need((u[i]===0n)===(q[i]===0n),'lost support')
    if(!u[i])continue
    if(lo<0||q[i]*u[lo]<q[lo]*u[i])lo=i
    if(hi<0||q[i]*u[hi]>q[hi]*u[i])hi=i
  }
  const n=q[hi]*u[lo],d=q[lo]*u[hi],s=1n<<BigInt(cfg.m)
  need(n>=d&&n*(s-1n)<=d*(s+1n),'rounding envelope')
  const certificate=(previous*n+d-1n)/d
  need(certificate<=MAX,'certificate budget')
  return {words,certificate}
}
function checkK(kernel,n){
  need(Array.isArray(kernel)&&kernel.length===n,'kernel height')
  let rowSum=null
  for(let i=0;i<n;i++){
    const row=kernel[i]
    need(Array.isArray(row)&&row.length>=1&&row.length<=16,'joint row')
    if(i)need(row.length===kernel[0].length,'observations')
    let d=0n
    for(let j=0;j<row.length;j++){
      need(Array.isArray(row[j])&&row[j].length===n,'next states')
      d+=total(row[j],64)
    }
    need(d>0n&&bits(d)<=64&&(i===0||rowSum===d),'common row total')
    rowSum=d
  }
}
function propagate(x,k,y){
  need(Number.isInteger(y)&&y>=0&&y<k[0].length,'observation')
  return x.map((_,j)=>sum(x.map((p,i)=>p*k[i][y][j])))
}
function contractedBound(u,k,y,s,c){
  // Given one observation, each reachable successor is a convex combination
  // over old state likelihood ratios. Compute the exact diameter of those weights.
  let a=0n,b=1n
  for(let j=0;j<u.length;j++) if(s[j]) for(let h=0;h<j;h++) if(s[h]){
    let t=0n
    for(let i=0;i<u.length;i++){
      const z=u[i]*(k[i][y][j]*s[h]-k[i][y][h]*s[j])
      if(z>0n)t+=z
    }
    const d=s[j]*s[h]
    need(t<=d,'contraction')
    if(t*b>a*d){a=t;b=d}
  }
  return Q+((c-Q)*a+b-1n)/b
}
function advance(state,cfg,k,y,tight=true){
  const u=unpack(state.words,cfg)
  need(typeof state.certificate==='bigint'&&state.certificate>=Q&&state.certificate<=MAX,'certificate')
  checkK(k,u.length)
  const projected=propagate(u,k,y)
  if(!sum(projected))return {status:'unsupported'}
  const c=tight?contractedBound(u,k,y,projected,state.certificate):state.certificate
  return {status:'updated',...pack(projected,cfg,c)}
}
function within(c,num,den){
  need(typeof c==='bigint'&&c>=Q&&c<=MAX,'certificate')
  need(nonneg(num)&&typeof den==='bigint'&&den>0n&&num<=den,'tolerance')
  return c*(den-num)**2n<=Q*(den+num)**2n
}
function checkPoint(x,s,cfg){
  const q=unpack(s.words,cfg)
  need(q.length===x.length&&q.every((t,i)=>!!t===!!x[i]),'support')
  let lo=-1,hi=-1
  for(let i=0;i<q.length;i++)if(q[i]){
    if(lo<0||q[i]*x[lo]<q[lo]*x[i])lo=i
    if(hi<0||q[i]*x[hi]>q[hi]*x[i])hi=i
  }
  need(Q*q[hi]*x[lo]<=s.certificate*q[lo]*x[hi],'true ratio')
  const [n,d]=tv(x,q)
  need(Q*(d+n)**2n<=s.certificate*(d-n)**2n,'TV envelope')
  return [n,d]
}
function stationary(hits,den){
  return hits.map((p,i)=>[p,den-p].map(w=>hits.map((_,j)=>i===j?w:0n)))
}
function label(n,d){let g=gcd(n,d);return [String(n/g),String(d/g)]}

function tuples(n,s){
  if(n===1)return [[BigInt(s)]]
  const r=[]
  for(let i=0;i<=s;i++)for(let t of tuples(n-1,s-i))r.push([BigInt(i),...t])
  return r
}
function enumerateCases(){
  const rows=tuples(4,3).map(v=>[v.slice(0,2),v.slice(2)])
  const priors=tuples(2,13)
  const reports=[]
  for(const precision of [3,8,24]){
    const cfg=bounds(precision,8,120)
    let maxN=0n,maxD=1n,maxC=0n,steps=0,dead=0,alive=0,changed=0,exact=0
    function visit(x,s,k,depth){
      for(let a=0;a<2;a++){
        const next=propagate(x,k,a)
        const u=advance(s,cfg,k,a)
        steps++
        if(!sum(next)){
          need(u.status==='unsupported'&&!u.words,'infeasible')
          dead++
          continue
        }
        need(u.status==='updated','live')
        const [n,d]=checkPoint(next,u,cfg)
        if(n*maxD>d*maxN){maxN=n;maxD=d}
        if(u.certificate>maxC)maxC=u.certificate
        if(!n)exact++
        else changed++
        alive++
        if(depth>1)visit(next,u,k,depth-1)
      }
    }
    for(let a of rows)for(let b of rows)for(let p of priors){
      const s=pack(p,cfg)
      checkPoint(p,s,cfg)
      visit(p,s,[a,b],2)
    }
    reports.push({precision,kernels:rows.length**2,priors:priors.length,steps,alive,dead,exact,changed,
      maxTV:label(maxN,maxD),maxRatio:label(maxC,Q)})
  }
  return reports
}
function special(){
  const m=1n<<63n,M=2n*m-1n,cfg=bounds(48,16,512)
  const tiny=stationary([1n,1n,m],m),rare=stationary([1n,1n,0n],1n)
  const r=[1n,3n,m-4n],x=propagate(r,tiny,0)
  const y=advance(pack(r,cfg),cfg,tiny,0)
  const final=advance(y,cfg,rare,0)
  const truth=propagate(x,rare,0)
  const tv0=checkPoint(x,y,cfg),tv1=checkPoint(truth,final,cfg)
  const naive=tv(truth,propagate([1n,1n,M-2n],rare,0))
  need(tv1[0]===0n&&4n*naive[0]===naive[1],'rare event')
  const sixtyfive=[m+1n,m],s=pack(sixtyfive,cfg)
  const [en,ed]=checkPoint(sixtyfive,s,cfg)
  need(bits(sum(sixtyfive))===65,'width')
  const k=stationary([1n,m],m)
  function cutoff(exp,span){
    const c=bounds(48,exp,span)
    let s=pack([1n,1n],c)
    for(let i=1;i<=66;i++){
      try{s=advance(s,c,k,0)} catch(err){
        need(err.message==='exponent span','cap gate')
        return i
      }
      checkPoint([1n,1n<<BigInt(63*i)],s,c)
    }
    throw Error('unbounded')
  }
  const corner=tv([2n,1n],[1n,2n])
  need(3n*corner[0]===corner[1],'tight TV')
  return {before:label(...tv0),after:label(...tv1),naive:label(...naive),
          denominator65:label(en,ed),priorBits:bits(sum(x)),
          cumulative:label(final.certificate,Q),rareWeights:reduced(unpack(final.words,cfg)).map(String),
          firstSpanRejection:{exponent8:cutoff(8,512),budget512:cutoff(16,512),budget4096:cutoff(16,4096)}}
}
function exampleKernels(dense){
  const n=8
  function make(a){
    return Array.from({length:n},(_,i)=>{
      if(dense){
        const row=Array.from({length:4},(_,y)=>Array.from({length:n},(_,j)=>
          1n+BigInt((17*i+13*j+7*y+11*i*j+5*y*j+19*a+3*a*i*y)%23)))
        row[(i+a)%4][i]+=769n-sum(row.flat())
        return row
      }
      const row=[0,1,2,3].map(()=>Array(n).fill(0n))
      for(let j=0;j<17;j++){
        const obs=(i+j+a)%4
        const target=(i*(a+1)+j*j+3*j+a)%n
        row[obs][target]++
      }
      return row
    })
  }
  return [make(0),make(1)]
}
function trajectories(dense=false,tight=true){
  const n=8,kernels=exampleKernels(dense),cases=[]
  for(let prec of [12,24,48]){
    const cfg=bounds(prec,16,512)
    let x=Array.from({length:n},(_,i)=>1n<<BigInt(i))
    let current=pack(x,cfg),maxN=0n,maxD=1n,highest=0,firstUncertified=null,loss=0
    for(let t=1;t<=512;t++){
      const k=kernels[(t+(t>>2))%2]
      const y=(t*11+Math.floor(t/5)+Math.floor(t/19))%4
      x=reduced(propagate(x,k,y))
      current=advance(current,cfg,k,y,tight)
      need(current.status==='updated','stream support')
      const [u,v]=checkPoint(x,current,cfg)
      if(maxN*v<u*maxD){maxN=u;maxD=v}
      if(!within(current.certificate,1n,1000000n)&&firstUncertified===null)firstUncertified=t
      if(u*1000000n>v)loss++
      highest=Math.max(highest,bits(sum(x)))
    }
    cases.push({prec,steps:512,states:n,observations:4,kernels:2,highestExactDenominatorBits:highest,
      recordBits:n*(prec+16)+64,firstUncertified,actualOverOnePPM:loss,
      maxTVUpperIn10ToMinus18:String((maxN*10n**18n+maxD-1n)/maxD),
      finalRatioBound:label(current.certificate,Q)})
  }
  return cases
}
function negatives(){
  const c=bounds(48,16,512)
  const state=pack([1n,1n],c),k=stationary([1n,1n],2n)
  const tests=[
    ()=>pack([0n],c),()=>pack([-1n],c),()=>pack([1],c),()=>pack(Array(9).fill(1n),c),
    ()=>pack([1n,1n<<513n],c),()=>pack([1n],c,Q-1n),()=>pack([1n],c,1n<<64n),
    ()=>pack([1n,3n,(1n<<52n)-1n],c,MAX),()=>unpack([1n],c),()=>unpack([0n],c),
    ()=>unpack([1n<<64n],c),()=>unpack([1n<<47n,(513n<<48n)+(1n<<47n)],c),
    ()=>unpack([1n<<48n|1n<<47n],c),()=>bounds(49,16,512),()=>bounds(48,16,5000),
    ()=>advance({...state,certificate:0n},c,stationary([0n,0n],1n),0),
    ()=>advance(state,c,k,2),()=>advance(state,c,[k[0]],0),()=>advance(state,c,[k[0],[[0n,0n],[0n,0n]]],0),
    ()=>advance(state,c,stationary([1n,-1n],2n),0),()=>within(Q,3n,2n)]
  return tests.map((fn,i)=>{try{fn()}catch(err){return err.message}throw Error('accepted '+i)})
}
function all(){return {enumeration:enumerateCases(),special:special(),sparse:trajectories(),dense:trajectories(true),
  simpleSparse:trajectories(false,false),simpleDense:trajectories(true,false),
  rejected:negatives(),interface:'ratio state only',training:false,deviceActions:0}}

if(typeof module!=='undefined'){
  module.exports={bounds,pack,unpack,advance,within,checkPoint,propagate,checkK,contractedBound,reduced,Q,MAX,exampleKernels,sum,need,all}
  if(require.main===module)process.stdout.write(JSON.stringify(all(),null,2)+'\n')
}
