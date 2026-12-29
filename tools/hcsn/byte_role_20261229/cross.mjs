import {need,cell2,vector} from './core.mjs'
// CPU reference for the role pulse, independent of the HIA and Python implementations.
// It uses only built-in JavaScript arithmetic and generated histories, no source files.
function requireInvariant(flag, where) { if (!flag) throw Error(where) }
const Q=1n<<27n, R=1n<<52n
const nearest=(a,b)=>(a+b/2n)/b
const continuation=x=>x>=128 && x<192
const key=(data,k)=>k?data.slice(-k).join('.'):''
function maturity(t) {
  const q=BigInt(Math.round(Math.sqrt(t/1536)*Number(Q)))
  const z=4n*BigInt(t)*Q*Q
  requireInvariant((2n*q-1n)**2n*1536n<=z && z<(2n*q+1n)**2n*1536n,'square root')
  return q
}
function role(h) {
  for(let j=0;j<Math.min(h.length,6);j++) {
    const x=h[h.length-j-1]
    if(continuation(x))continue
    const pending=x<194||x>244?0:x<224?1:x<240?2:3
    return Number(pending>j)
  }
  return -1
}
function manual(h,k) {
  const counts=new Map()
  for(let i=k;i<h.length;i++){
    let matches=true
    for(let q=1;q<=k;q++)if(h[i-q]!==h[h.length-q]){matches=false;break}
    if(matches)counts.set(h[i],(counts.get(h[i])||0)+1)
  }
  return counts
}
function cell() {
  const h=[],table=new Map()
  let slow=0n,floating=0,z=0,signal=0n
  return {
    consume(x) {
      requireInvariant(Number.isInteger(x)&&x>=0&&x<256&&h.length<384,'input')
      let hits=0
      for(let k=0;k<=Math.min(6,h.length);k++) {
        const name=key(h,k)
        const row=table.get(name)||new Map()
        if(k&&row.has(x))hits++
        row.set(x,(row.get(x)||0)+1)
        table.set(name,row)
      }
      h.push(x)
      const m=Math.min(h.length,64)
      z=continuation(x)?Math.max(hits-4,0)/2:hits/6
      floating=((m-1)*floating+Number(hits>0)/2)/m
      signal=nearest(BigInt(continuation(x)?Math.max(hits-4,0)*3:hits)*Q,6n)
      slow=nearest(BigInt(m-1)*slow+BigInt(hits>0)*(Q/2n),BigInt(m))
    },
    issue() {
      const tag=role(h),u=Math.sqrt(h.length/1536),r=u*(1+.75*(z-floating))
      const q=nearest(maturity(h.length)*(4n*Q+3n*signal-3n*slow),4n*Q)
      const rows=[],coef=[]
      let parent=0
      const p=Array(256).fill(1/256)
      for(let k=0;k<=Math.min(6,h.length);k++) {
        const check=manual(h,k)
        const a=table.get(key(h,k))
        if(!a){requireInvariant(!check.size,'missing row');break}
        requireInvariant(a.size===check.size&&[...check].every(([v,x])=>a.get(v)===x),'counter')
        const n=[...a.values()].reduce((u,v)=>u+v,0)
        const g=k===0?(tag===1?.125:.75):r*(1-n/parent)
        const d=k===0&&tag>=0?Math.max(1,[...a.keys()].filter(v=>Number(continuation(v))===tag).length):a.size
        const b=k===0?BigInt(tag===1?1:6)*(Q/8n):nearest(BigInt(parent-n)*q,BigInt(parent))
        const l=nearest(b*BigInt(n)*Q,b*BigInt(n)+BigInt(d)*Q)
        requireInvariant(l>=0n&&l<Q&&(!k||parent!==n||l===0n),'gain')
        for(let v=0;v<256;v++)p[v]=(g*(a.get(v)||0)+d*p[v])/(g*n+d)
        rows.push([a,BigInt(n)])
        coef.push(l)
        parent=n
      }
      const weights=Array(8).fill(0n)
      let rest=R
      for(let i=0;i<7;i++) {
        const l=coef[6-i]||0n
        const w=nearest(rest*l,Q)
        requireInvariant(w===(rest/Q)*l+nearest((rest%Q)*l,Q),'split multiplication')
        weights[i]=w
        rest-=w
      }
      weights[7]=rest
      requireInvariant(rest>=451n&&weights.reduce((x,y)=>x+y,0n)===R,'conservation')
      const cdf=t=>{
        let v=nearest(rest*BigInt(t),256n)
        for(let j=0;j<rows.length;j++) {
          const [row,n]=rows[j]
          let count=0
          for(const [b,y] of row)if(b<t)count+=y
          v+=nearest(weights[6-j]*BigInt(count),n)
        }
        return v
      }
      const mask=x=>tag===-1||Number(continuation(x))===tag?1024:1
      const total=p.reduce((a,b,i)=>a+b*mask(i),0)
      const part=cdf(192)-cdf(128)
      const denominator=tag===-1?R*1024n:R+1023n*(tag===1?part:R-part)
      let previous=0n,actual=0n,maximum=0,minimum=R*1024n
      const numerators=[]
      for(let b=0;b<256;b++) {
        const after=cdf(b+1)
        const y=(after-previous)*BigInt(mask(b))
        requireInvariant(y>0n,'positive')
        numerators.push(y)
        previous=after
        actual+=y
        if(y<minimum)minimum=y
        const py=p[b]*mask(b)/total
        maximum=Math.max(maximum,Math.abs(Math.log(py)-Math.log(Number(y)/Number(denominator))))
      }
      requireInvariant(previous===R&&actual===denominator&&actual<=R*1024n,'normalization')
      return {weights,numerators,denominator,maximum,minimum,slow,signal}
    }
  }
}
function trial() {
  const count=384
  const patterns=[
    [0],[255],[128],[127,128,191,192,193,194,191,225,170,135,244,130,145,191],
    [194,175,194,176,194,177],[224,160,128,224,160,191,32],
    [225,174,164,225,174,165,225,174,164,226,132,162],
    [241,191,175,134,241,191,175,135,32,241,191,175,134],
    [97,98,99,97,100,101,97,98,99,97,100,102],
    [65,66,65,67,68,65,69,70,65,65,71,65,68,70],
    Array.from({length:256},(_,i)=>i),
    Array.from({length:384},(_,i)=>(i*43+Math.floor(i*i/79)+31)%256)
  ]
  let samples=0,maximum=0,minMass=R*1024n,minPrior=R,checksum=0n
  for(const pat of patterns) {
    const model=cell(), other=cell2()
    for(let t=1;t<=count;t++) {
      model.consume(pat[(t-1)%pat.length]);other.consume(pat[(t-1)%pat.length])
      if(t>9&&!([16,31,32,63,64,65,127,128,129,192,255,256,257,320,383,384].includes(t)))continue
      const a=model.issue(),b=other.issue()
      const nums=vector(b)
      requireInvariant(a.weights.every((x,i)=>x===b.weights[i]) && a.numerators.every((x,i)=>x===nums[i]) && a.denominator===b.denominator && a.signal===b.signal && a.slow===b.slow,'other law')
      samples++
      maximum=Math.max(maximum,a.maximum)
      if(a.minimum<minMass)minMass=a.minimum
      if(a.weights[7]<minPrior)minPrior=a.weights[7]
      checksum+=a.slow+a.signal+a.denominator
      for(let i=0;i<8;i++)checksum+=BigInt(i+1)*a.weights[i]
      for(let j=0;j<256;j++)checksum+=BigInt(j+1)*a.numerators[j]
    }
  }
  return {patterns:patterns.length,samples,coordinates:samples*256,maximum,minMass:String(minMass),
          minPrior:String(minPrior),weighted_sum:String(checksum)}
}


const res=trial()
requireInvariant(res.weighted_sum==='153431522792508163472896'&&res.coordinates===76800,'fixture')
console.log(JSON.stringify(res))
