"use strict"
function stream(g,r){
  const n=[3,4,6,8][r],seed=[0x31415926,0x27182818,0x16180339,0x14142135][r]
  let u=seed^Math.imul(g+1,0x9e3779b9)
  function pick(m){u^=u<<13;u^=u>>>17;u^=u<<5;return (u>>>0)%m}
  const tab=f=>Array.from({length:n},(_,i)=>f(i)),zero=()=>tab(()=>0n)
  const prior=tab(()=>BigInt(257+pick(65279)))
  function step(t){
    const y=pick(2),a=1+pick(n-1),b=pick(n),w=tab(()=>33+pick(64))
    const edges=[],K=tab(()=>[zero(),zero()])
    for(let i=0;i<n;i++){
      let left=65521n
      function add(j,c){
        const z=BigInt(c)
        edges.push([i,j,z]);K[i][y][j]+=z;left-=z
      }
      if(g===0){
        add(i,257+pick(700));add((i+1)%n,257+pick(700))
      }else if(g===1){
        add((i+a)%n,990+pick(34))
      }else if(g===2){
        if(t%19===0)add(b,23+pick(29))
        else if(t%19===1)for(let j=0;j<n;j++)add(j,3+pick(33))
        else {add(i,1+pick(133));add((i^1)%n,1+pick(133))}
      }else if(g===3){
        if(t%33===0)for(let j=0;j<n;j++)add(j,w[j])
        else add((i+1)%n,i===(t-1)%n?3072+pick(1024):1+pick(7))
      }else throw Error("group")
      K[i][1-y][(i+b)%n]=left
    }
    return {y,K,edges}
  }
  return {n,seed,prior,step}
}

function holdout(C){
  const H=512,Q=1n<<48n
  const methods=["ramp","fixed28","fixed24","greedy","reserve32","fixed48"]
  const groups=["ring","permutation","collapse","rare"]
  function guard(ok,msg){if(!ok)throw Error(msg)}
  const width=x=>x===0n?0:x.toString(2).length
  const plus=(u,v)=>u+v
  const abs=x=>x<0n?-x:x
  // Exact joint path weights. The common 65521^t divisor cancels in the posterior.
  // This code never calls the original library for reference arithmetic.
  function truth(p,{K,y,edges}){
    const n=p.length,x=Array(n).fill(0n)
    guard(K.length===n&&(y===0||y===1),"shape")
    for(const row of K){
      guard(row.length===2&&row.every(v=>v.length===n),"row shape")
      const r=row.flat()
      guard(r.every(z=>z>=0n)&&r.reduce(plus,0n)===65521n,"row mass")
    }
    for(const [i,j,w] of edges)x[j]+=w*p[i]
    guard(x.some(z=>z>0n),"unsupported truth")
    return x
  }
  function blank(){
    return {events:0,payload:0,selector:0,peak:0,probes:0,peakProbes:0,
      changes:0,rewriteBits:0,errors:0,overPPM:0,maxTVe18:0,maxStep:-1,
      peakCertificateExcess:0,counts:{},status:"running"}
  }
  function record(m,p,S,a,t,priorM){
    const n=p.length,b=BigInt(S.m),c=S.certificate
    guard(S.t===t&&S.H===H&&S.policy===m&&S.words.length===n,"state")
    guard([12,16,20,24,28,32,40,48].includes(S.m),"width")
    const selector=m.startsWith("fixed")?0:3
    guard(S.payload===n*(S.m+16)+64+selector,"payload")
    const shifts=[]
    const q=S.words.map((z,i)=>{
      guard((z===0n)===(p[i]===0n),"support")
      if(!z)return 0n
      const k=z/(2n**b),f=z%(2n**b)
      guard(k>=0n&&k<=512n&&f>=2n**(b-1n),"encoding")
      shifts.push(Number(k))
      return f*2n**k
    })
    guard(Math.min(...shifts)===0,"origin")
    const A=p.reduce(plus,0n),B=q.reduce(plus,0n),D=2n*A*B
    const N=p.reduce((v,z,i)=>v+abs(z*B-A*q[i]),0n)
    guard(D>0n&&N<=D,"variation")
    const v=Number((N*10n**18n+D-1n)/D)
    if(v>a.maxTVe18){a.maxTVe18=v;a.maxStep=t}
    a.overPPM+=Number(N*1000000n>D)
    const cover=c>=Q&&c*999999n**2n<=Q*1000001n**2n&&
        Q*(D+N)**2n<=c*(D-N)**2n
    let lo=q.findIndex(x=>x>0n),hi=lo
    for(let j=lo+1;j<n;j++)if(q[j]){
      if(q[j]*p[lo]<q[lo]*p[j])lo=j
      if(q[j]*p[hi]>q[hi]*p[j])hi=j
    }
    if(!cover||Q*q[hi]*p[lo]>c*q[lo]*p[hi])a.errors++
    a.peakCertificateExcess=Math.max(a.peakCertificateExcess,Number(c-Q))
    if(priorM!==undefined&&priorM!==S.m){
      a.changes++
      a.rewriteBits+=n*(S.m+16)
    }
    a.counts[S.m]=(a.counts[S.m]||0)+1
    a.events++
    a.payload+=S.payload
    a.selector+=selector
    a.peak=Math.max(a.peak,S.payload)
  }
  function run(g,r){
    const source=stream(g,r),{n,seed,prior}=source
    const arms=Object.fromEntries(methods.map(m=>[m,blank()])),current={}
    let x=prior.slice(),peakSpan=0,peakBits=0,minSupport=n
    for(let t=0;t<=H;t++){
      const obs=t?source.step(t):null
      if(obs)x=truth(x,obs)
      const widths=x.filter(z=>z>0n).map(width)
      const span=Math.max(...widths)-Math.min(...widths)
      guard(span<=512,"exact exponent")
      peakSpan=Math.max(peakSpan,span)
      peakBits=Math.max(peakBits,...widths)
      minSupport=Math.min(minSupport,widths.length)
      for(const m of methods){
        const a=arms[m],prev=current[m]
        if(a.status!=="running")continue
        const s=t?C.next(prev,obs.K,obs.y):C.start(prior.slice(),m,H)
        a.probes+=s.probes
        a.peakProbes=Math.max(a.peakProbes,s.probes)
        if(s.status!=="updated"){
          a.status=s.status
          a.failedAt=t
          continue
        }
        record(m,x,s,a,t,prev?.m)
        current[m]=s
        if(t===H)a.status="complete"
      }
    }
    for(const a of Object.values(arms))
      a.good=a.events===H+1&&!a.errors&&!a.overPPM&&a.status==="complete"
    return {n,seed,peakSpan,peakBits,minSupport,arms}
  }
  const byGroup={}
  for(let g=0;g<groups.length;g++){
    const cases=[0,1,2,3].map(r=>run(g,r))
    const summary={}
    for(const m of methods){
      const rows=cases.map(x=>x.arms[m])
      const total=k=>rows.reduce((acc,row)=>acc+row[k],0)
      const max=k=>Math.max(...rows.map(row=>row[k]))
      summary[m]={good:rows.filter(y=>y.good).length}
      for(const k of ["events","payload","selector","probes","changes","rewriteBits","errors","overPPM"])
        summary[m][k]=total(k)
      for(const k of ["peak","peakProbes","maxTVe18","peakCertificateExcess"])
        summary[m][k]=max(k)
    }
    const ready=summary.ramp.good===4&&summary.fixed28.good===4
    const savedBits=ready?summary.fixed28.payload-summary.ramp.payload:null
    byGroup[groups[g]]={summary,savedBits,pass:ready&&savedBits>0,cases}
  }
  return {H,perMethodEvents:16*(H+1),groupCount:4,streams:16,methods,
    decision:Object.values(byGroup).every(x=>x.pass)?"pass":"reject",byGroup}
}
if(typeof module!=="undefined"){
  module.exports=holdout
  if(require.main===module)process.stdout.write(JSON.stringify(holdout(require("./belief_precision.cjs")))+"\n")
}
