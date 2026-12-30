"use strict"
// Standalone full-state snapshots for the 512-step precision trial.
// No network, files or external device are used by the simulator.
const M=[12,16,20,24,28,32,40,48],H=512,Q=1n<<48n
const Z=Q*1000001n**2n/999999n**2n-Q+1n
const plans=["ramp","fixed28"],modes=["clean","isolated","burst","mixed"]
function need(b,msg){if(!b)throw Error(msg)}
function size(z){return (z-1n).toString(2).length}
const tables=new Map()
function table(n,m){
  need(Number.isInteger(n)&&n>=1&&n<=8&&M.includes(m),"layout")
  const key=n*100+m
  if(tables.has(key))return tables.get(key)
  const U=1n<<BigInt(m-1),A=513n*U+1n,B=512n*U+1n
  const N=A**BigInt(n)-B**BigInt(n)
  const off=[0n]
  for(let p=0;p<n;p++)off.push(off[p]+B**BigInt(p)*U*A**BigInt(n-p-1))
  need(off[n]===N,"cardinality")
  const out={U,A,B,N,off,n,m,len:Math.ceil(size(N*Z)/8)}
  tables.set(key,out)
  return out
}
function rank(w,z){
  const {U,A,B,off,n}=z
  const d=w.map(v=>v/(2n*U)),f=w.map(v=>v%(2n*U))
  const p=w.findIndex((v,i)=>v!==0n&&d[i]===0n)
  need(w.length===n&&p>=0,"origin")
  let a=0n
  for(let i=0;i<n;i++){
    need(w[i]===0n||(w[i]>0n&&d[i]<=512n&&f[i]>=U),"word")
    if(i===p)a=a*U+f[i]-U
    else {
      const val=w[i]===0n?0n:1n+(d[i]-(i<p?1n:0n))*U+f[i]-U
      a=a*(i<p?B:A)+val
    }
  }
  need(a>=0n&&off[p]+a<off[p+1],"rank")
  return off[p]+a
}
function unrank(a,z){
  const {U,A,B,N,off,n}=z
  need(a>=0n&&a<N,"range")
  let p=0
  while(a>=off[p+1])p++
  a-=off[p]
  const w=Array(n)
  for(let i=n-1;i>=0;i--){
    const radix=i===p?U:i<p?B:A
    const x=a%radix
    a/=radix
    if(i===p)w[i]=x+U
    else if(x===0n)w[i]=0n
    else w[i]=2n*U*((x-1n)/U+(i<p?1n:0n))+U+(x-1n)%U
  }
  need(a===0n,"residue")
  return w
}
function crc(f){
  let x=65535
  for(let i=0;i<f.length-2;i++){
    x^=f[i]<<8
    for(let j=0;j<8;j++)x=((x<<1)^((x&32768)?0x1021:0))&65535
  }
  return x
}
function finish(f){const c=crc(f);f[f.length-2]=c>>>8;f[f.length-1]=c&255;return f}
function u16(f,p){return (f[p]<<8)+f[p+1]}
function header(kind,ctx,t,tag,len){
  const f=new Uint8Array(len+10)
  f.set([kind,ctx.id>>>8,ctx.id&255,ctx.epoch>>>8,ctx.epoch&255,t>>>8,t&255,tag])
  return f
}
function valid(f,kind,ctx,t){
  return f instanceof Uint8Array&&f.length>=10&&f[0]===kind&&u16(f,1)===ctx.id&&
    u16(f,3)===ctx.epoch&&u16(f,5)===t&&u16(f,f.length-2)===crc(f)
}
function tag(ctx,m){return ((ctx.n-1)<<4)|(ctx.policy==="ramp"?8:0)|M.indexOf(m)}
function send(s,ctx){
  const z=table(ctx.n,s.m)
  need(s.policy===ctx.policy&&s.certificate>=Q&&s.certificate<Q+Z,"source")
  let a=rank(s.words,z)*Z+s.certificate-Q
  const f=header(0xd1,ctx,s.t,tag(ctx,s.m),z.len)
  for(let j=f.length-3;j>=8;j--){f[j]=Number(a&255n);a>>=8n}
  need(a===0n,"too long")
  return finish(f)
}
function receive(f,ctx,t,C){
  if(!valid(f,0xd1,ctx,t)||t>H)return null
  const m=M[f[7]&7]
  if(f[7]!==tag(ctx,m)||(ctx.policy==="fixed28"&&m!==28))return null
  const z=table(ctx.n,m)
  if(f.length!==10+z.len)return null
  let a=0n
  for(let j=8;j<f.length-2;j++)a=256n*a+BigInt(f[j])
  const c=Q+a%Z
  if(a>=z.N*Z||c>C.ceiling(ctx.policy,t,H))return null
  return {policy:ctx.policy,m,t,H,status:"updated",certificate:c,words:unrank(a/Z,z)}
}
function equal(s,t){
  return !!s&&!!t&&["status","policy","t","H","m","certificate"].every(k=>s[k]===t[k])&&
    s.words.length===t.words.length&&s.words.every((v,i)=>v===t.words[i])
}
// Supplemental development variant, not a new holdout. Only the first 512
// frame lengths are needed to index 513 frame starts. Header CRC is separate.
function localIndex(frames,ctx,offsets){
  if(ctx.policy==="fixed28")return {indexedTags:offsets.at(-1),tagScans:0}
  const tags=[]
  const base=new Uint8Array(124)
  for(let t=0;t<H;t++){
    if(t&&t%32===0){
      const p=(t/32-1)*4
      base.set([offsets[t]>>8,offsets[t]&255,tags.length>>8,tags.length&255],p)
    }
    const k=frames[t][7]&7
    if(M[k]!==28){base[60+(t>>3)]|=1<<(t&7);tags.push(k)}
  }
  const out=new Uint8Array(126+Math.ceil(3*tags.length/8))
  out.set(base)
  for(let i=0;i<tags.length;i++)for(let b=0;b<3;b++){
    const p=3*i+b
    out[124+(p>>3)]|=((tags[i]>>b)&1)<<(p&7)
  }
  finish(out)
  need(u16(out,out.length-2)===crc(out),"index CRC")
  const normal=table(ctx.n,28).len
  let tagScans=0
  for(let t=0;t<=H;t++){
    const block=Math.min(15,t>>5),p=(block-1)*4
    let q=block?u16(out,p+2):0
    let pos=(block?u16(out,p):0)+(t-32*block)*(normal+10)
    for(let i=32*block;i<t;i++)if(out[60+(i>>3)]&(1<<(i&7))){
      tagScans++
      let k=0
      for(let b=0;b<3;b++){
        const j=3*q+b
        k|=((out[124+(j>>3)]>>(j&7))&1)<<b
      }
      pos+=table(ctx.n,M[k]).len-normal
      q++
    }
    need(pos===offsets[t],"index offset")
  }
  return {indexedTags:offsets.at(-1)+out.length,tagScans}
}
function archive(frames,ctx,C){
  const offsets=[0]
  for(const f of frames)offsets.push(offsets.at(-1)+f.length)
  const a=new Uint8Array(offsets.at(-1))
  need(a.length<65536,"index width")
  frames.forEach((f,t)=>a.set(f,offsets[t]))
  const adaptive=ctx.policy==="ramp"
  const scan=adaptive?16:1
  const base=adaptive?Uint16Array.from(offsets.filter((_,i)=>i<=H&&i%scan===0).slice(1)):null
  const direct=adaptive?Uint16Array.from(offsets.slice(1,-1)):null
  let scans=0
  for(let t=0;t<=H;t++){
    let block=Math.floor(t/scan)
    let pos=adaptive?(block?base[block-1]:0):frames[0].length*t
    for(let i=block*scan;i<t;i++){
      pos+=10+table(ctx.n,M[a[pos+7]&7]).len
      scans++
    }
    const abs=adaptive?(t?direct[t-1]:0):frames[0].length*t
    need(abs===pos&&pos===offsets[t],"index")
    const size=10+table(ctx.n,M[a[pos+7]&7]).len
    need(receive(a.subarray(pos,pos+size),ctx,t,C)!==null,"stored frame")
  }
  return {...localIndex(frames,ctx,offsets),scans,bodyBytes:a.length-10*frames.length,frameBytes:a.length,
    indexed16:a.length+(base?.byteLength||0),indexed1:a.length+(direct?.byteLength||0)}
}
function protocol(F,ctx,C,mode){
  let drops=0,damaged=0,stale=0,extra=0,validFirst=0,base=0
  let gap=0,longest=0,nextResync=0,suffix=0
  const missing=[]
  for(let t=0;t<=H;t++){
    let f=F[t]
    base+=f.length
    if((mode==="isolated"&&t%19===11)||(mode==="burst"&&t%67>=31&&t%67<37)||
       (mode==="mixed"&&(t%47===8||t>=509))){f=null;drops++}
    else if(mode==="mixed"&&t%43===17){
      f=f.slice();f[8]^=1;damaged++
    }else if(mode==="mixed"&&t%53===21){
      f=F[t-1];stale++;extra+=f.length
    }
    const got=receive(f,ctx,t,C)
    if(got){
      need(f===F[t],"unexpected accept")
      validFirst++
      if(gap){nextResync++;gap=0}
    }else{
      need(f!==F[t],"false reject")
      if(!gap)missing.push([t,0])
      missing.at(-1)[1]++
      gap++
      longest=Math.max(gap,longest)
    }
  }
  suffix=gap
  let replay=0,repairBytes=0,control=0,lostAgain=0
  for(const [start,count] of missing){
    need(count<256,"run length")
    const req=finish(header(0xd2,ctx,start,count,0))
    need(valid(req,0xd2,ctx,start)&&req.length===10,"feedback")
    control+=req.length
    for(let t=u16(req,5);t<start+req[7];t++){
      need(receive(F[t],ctx,t,C),"repair")
      repairBytes+=F[t].length
      replay++
      const f=t===start?null:F[t]
      if(!receive(f,ctx,t,C))lostAgain++
    }
  }
  need(validFirst+replay===H+1&&replay===drops+damaged+stale&&lostAgain===missing.length,"denominator")
  const packets=H+1+stale+replay+missing.length
  return {drops,damaged,stale,validFirst,longest,nextResync,suffix,base,extra,
    nacks:missing.length,control,replay,repairBytes,lostAgain,packets,
    total:base+extra+control+repairBytes,withIPv4UDP:base+extra+control+repairBytes+28*packets}
}
function trial(Hold,C){
  const groups=["ring","permutation","collapse","rare"],cases=[]
  let active=null
  function add(s,first){
    if(!plans.includes(s.policy))return s
    if(first&&s.policy==="ramp"){
      active={id:cases.length+1,n:s.words.length,arms:{}}
      cases.push(active)
    }
    if(first)active.arms[s.policy]={ctx:{id:active.id,n:active.n,epoch:1,policy:s.policy},
      frames:[],plain:0,compact:0,resumes:0,changes:0,probes:0}
    const a=active.arms[s.policy],ctx=a.ctx
    const f=send(s,ctx),restored=receive(f,ctx,s.t,C)
    need(equal(s,restored),"decoded state")
    a.frames.push(f)
    a.plain+=10+Math.ceil((active.n*(s.m+16)+64)/8)
    a.compact+=10+Math.ceil((active.n*(s.m+9)+31)/8)
    a.changes+=Number(!first&&a.saved.m!==s.m)
    a.probes+=s.probes
    a.saved=restored
    return s
  }
  const baseline=Hold({
    start(p,m,H){return add(C.start(p,m,H),true)},
    next(s,k,y){
      const next=C.next(s,k,y)
      if(plans.includes(s.policy)){
        const a=active.arms[s.policy]
        need(equal(next,C.next(a.saved,k,y)),"restart")
        a.resumes++
      }
      return add(next,false)
    }
  })
  need(baseline.decision==="reject"&&cases.length===16,"same finite batch")
  const all=[]
  for(const item of cases){
    const row={id:item.id,group:groups[Math.floor((item.id-1)/4)],n:item.n}
    for(const m of plans){
      const {frames,ctx,plain,compact,changes,probes,resumes}=item.arms[m]
      need(frames.length===513&&resumes===512,"horizon")
      const stale={...ctx,epoch:ctx.epoch+1}
      need(!receive(frames[0],stale,0,C)&&!receive(frames[1],ctx,0,C),"freshness")
      const invalid=frames[0].slice()
      invalid.fill(255,8,-2)
      need(!receive(finish(invalid),ctx,0,C),"invalid rank")
      const a=archive(frames,ctx,C)
      row[m]={...a,plain,compact,changes,probes,resumes,peak:Math.max(...frames.map(f=>f.length)),modes:{}}
      for(const mode of modes)row[m].modes[mode]=protocol(frames,ctx,C,mode)
    }
    all.push(row)
  }
  function sums(rows){
    const q={}
    for(const k in rows[0]){
      const a=rows.map(r=>r[k])
      q[k]=typeof a[0]==="object"?sums(a):
        ["longest","peak"].includes(k)?Math.max(...a):a.reduce((z,y)=>z+y,0)
    }
    return q
  }
  const byGroup={}
  for(const g of [...groups,"all"]){
    const rows=all.filter(x=>g==="all"||x.group===g)
    byGroup[g]=Object.fromEntries(plans.map(p=>[p,sums(rows.map(r=>r[p]))]))
  }
  const lower=[]
  for(const n of [3,4,6,8]){
    for(const m of M){
      const z=table(n,m)
      for(const i of z.off){
        if(i>0n)need(rank(unrank(i-1n,z),z)===i-1n,"end")
        if(i<z.N)need(rank(unrank(i,z),z)===i,"start")
      }
    }
    lower.push({n,universalBits:size(1605632n**BigInt(n-1)),fixed28Bits:size(table(n,28).N*Z)})
  }
  return {originalDecision:baseline.decision,developmentOnly:true,lower,byGroup,cases:all}
}
if(typeof module!=="undefined"){
  module.exports=trial
  if(require.main===module)process.stdout.write(JSON.stringify(trial(require("./precision_hold.cjs"),require("./belief_precision.cjs")))+"\n")
}
