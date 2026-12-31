"use strict"
// Post-hoc proof over one previously scored set of dialogue groups.
// No text, identities or group-level diagnostics are returned.
function grouped(L,ops,atoms,t,row,priorProof){
  const check=(ok,m)=>{if(!ok)throw Error(m)}
  const eq=(x,y,m)=>check(JSON.stringify(x)===JSON.stringify(y),m)
  const v=t.distinct,w=t.full,N=atoms.length
  check(N===248,"historical count")
  const {mask,rate}=row.decision
  const p=L.table(t.rollback)
  const q=L.table(L.merge(t.rollback,t.train,rate)).map((r,i)=>mask&(1<<(i>>2))?r:p[i])
  const add=(a,b)=>L.merge(a,b,2)
  const sub=(a,b)=>a.map((z,i)=>z.map((x,j)=>x-b[i][j]))
  eq(atoms.reduce(add,v),w,"full")
  eq(L.measure(q,w),row.a.after,"post")
  eq(L.measure(p,w),row.a.current,"pre")
  eq(row.a.current,row.a.anchor,"anchor")
  check(row.retention,"protection")
  const Q=1n<<32n,M=10000000n
  const sum=xs=>xs.reduce((s,x)=>s+x,0n)
  const pos=x=>x>0n?x:0n
  const neg=x=>x<0n?x:0n
  const abs=x=>x<0n?-x:x
  const descending=(x,y)=>x>y?-1:x<y?1:0
  function brier(z,h=0){
    return sum(z.map((r,i)=>{
      const a=BigInt(q[i][h]),b=BigInt(p[i][h])
      return (a-b)*((a+b)*BigInt(r[0])-2n*Q*BigInt(r[1+h]))
    }))
  }
  function residual(z,h){
    return [q,p].flatMap(m=>{
      const bins=Array(10).fill(0n)
      for(let i=0;i<32;i++){
        const a=BigInt(m[i][h])
        bins[Number(a*10n/Q)]+=a*BigInt(z[i][0])-Q*BigInt(z[i][1+h])
      }
      return bins
    })
  }
  const ceiling=300n,scale=10000n
  for(let h=0;h<2;h++){
    check(priorProof.envelope[0][h].nll[0]>.03,"event NLL bound")
    const z=residual(v,h),data=atoms.map(r=>residual(r,h))
    let hi=0n,mult=Array(20).fill(0n)
    for(let i=0;i<20;i++){
      if(z[i%10]===z[i%10+10]&&data.every(r=>r[i%10]===r[i%10+10]))continue
      const lower=z[i]*scale+ceiling*sum(data.map(r=>neg(r[i])))
      const upper=z[i]*scale+ceiling*sum(data.map(r=>pos(r[i])))
      if(lower>=0n||upper<=0n){
        mult[i]=(i<10?1n:-1n)*(lower>=0n?1n:-1n)
        hi+=mult[i]*z[i]*scale
      }else if(i<10)hi+=upper>-lower?upper:-lower
    }
    hi+=ceiling*sum(data.map(r=>pos(sum(r.map((a,i)=>mult[i]*a)))))
    check(hi<0n,"ECE bound "+h+" "+Number(hi)/(1e4*2**32))
  }
  const b0=brier(v),gain=sum(atoms.map(r=>pos(brier(r))))
  check(b0<0n&&gain>0n&&brier(v,1)+sum(atoms.map(r=>pos(brier(r,1))))<0n,"Brier signs")
  check(-b0*scale<ceiling*gain,"limiting loss")
  const D=1000000000000n,cap=[Number(-b0*D/gain)/1e12,Number((-b0*D+gain-1n)/gain)/1e12]
  const base=brier(w),sorted=atoms.map(r=>brier(r)).sort(descending)
  let removed=0,res=base
  while(res>=0n)res-=sorted[removed++]
  check(removed===5,"single Brier removal")
  function test(z){
    const a=L.measure(q,z),b=L.measure(p,z)
    const signs=a.map((u,h)=>["nll","brier","ece"].map(f=>u[f]===b[h][f]?"=":u[f]<b[h][f]?"-":"+").join(""))
    return {signs,ok:ops.wins(a,b)}
  }
  function histogram(fn){
    const hist={}
    for(const r of atoms){
      const key=test(fn(r)).signs.join("/")
      hist[key]=(hist[key]||0)+1
    }
    return Object.fromEntries(Object.entries(hist).sort())
  }
  const frequencyHalf=test(add(v,w))
  const addOne=histogram(r=>add(v,r)),dropOne=histogram(r=>sub(w,r))
  // Joint impossibility certificate for at most 12 deletions. Nonzero
  // common denominator is M*Q^2. See proof for generation and limits.
  const ord=[0,1,5,6,7]
  const record=r=>({b:brier(r),e:residual(r,1)})
  const all=record(w),pool=atoms.map(record)
  for(const z of [all,...pool])for(let j=0;j<10;j++)if(!ord.includes(j))
    check(z.e[j]===z.e[10+j],"shared bin")
  const top12=vals=>sum(vals.map(pos).sort(descending).slice(0,12))
  check(all.e[10]-top12(pool.map(z=>z.e[10]))>=0n,"bin zero sign")
  function linear(i,params){
    const a=params.map(BigInt)
    check(a.slice(0,5).every(x=>abs(x)<=M)&&a[5]>=0n,"dual domain")
    const s=ord.map((_,j)=>j===0||(i&(1<<(j-1)))?M:-M)
    return z=>Q*sum(ord.map((k,j)=>a[j]*z.e[k]-s[j]*z.e[k+10]))+a[5]*z.b
  }
  const proof=[[10000000,-10000000,-10000000,-10000000,-10000000,0],
    [10000000,10000000,-10000000,-10000000,-10000000,0],
    [10000000,-10000000,9157424,-10000000,-10000000,146484769],
    [10000000,9739407,9069317,-10000000,-10000000,161770723],
    [10000000,-10000000,-10000000,-8439703,-10000000,383600998],
    [10000000,7201343,-10000000,-8118698,-10000000,436272651],
    [10000000,-10000000,10000000,10000000,-10000000,0],
    [10000000,10000000,10000000,10000000,-10000000,0],
    [10000000,-10000000,-10000000,-10000000,-3603149,330689831],
    [10000000,9970908,-10000000,-10000000,-4937148,357476750],
    [10000000,-10000000,6677275,-10000000,6371112,553971326],
    [10000000,8650157,6634003,-10000000,6326173,559118194],
    [10000000,-10000000,-10000000,846573,896056,230813739],
    [10000000,9955455,-10000000,483137,568792,244514663],
    [10000000,-9678707,8869984,6063990,5749969,223270717],
    [10000000,10000000,8843844,5726858,5444780,239145576]]
  const lower=proof.map((r,i)=>{
    const f=linear(i,r)
    const lo=f(all)-top12(pool.map(f))
    check(lo*D>(M+BigInt(r[5]))*Q*Q*BigInt(row.a.current[0].n),"dual lower "+i+" "+Number(lo)/Number(M*Q*Q))
    return Number(lo)/Number(M*Q*Q)
  })
  check(proof.length===16,"all signs")
  // An existence witness. Rank entries, then try every one-swap neighbor.
  const f=linear(5,[10000000,6976573,-10000000,-10000000,-10000000,410055916])
  const ranked=pool.map((z,i)=>[f(z),i]).sort((a,b)=>descending(a[0],b[0]))
  const omit=ranked.slice(0,13).map(p=>p[1]),start=omit.reduce((a,i)=>sub(a,atoms[i]),w)
  let found=test(start).ok
  for(const i of omit)for(const [,j] of ranked.slice(13)){
    if(found)break
    const r=sub(add(start,atoms[i]),atoms[j])
    if(brier(r)<0n&&test(r).ok)found=true
  }
  check(found,"joint witness")
  return {groups:N,cap,frequencyHalf,addOne,dropOne,minimumDropForFirstBrier:removed,
    dualCases:lower.length,smallestLowerBound:Math.min(...lower),minimumDropForFullGate:13}
}

function run(P,L,ops,groups,tables,old,priorProof){
  if(groups.length!==5120)throw Error("prefix size")
  const before=new Map(),current=new Set(),atoms=[]
  for(const g of groups.slice(0,4608)){
    const key=JSON.stringify(g)
    before.set(key,(before.get(key)||0)+1)
  }
  for(const g of groups.slice(4608)){
    const key=JSON.stringify(g)
    if(current.has(key))throw Error("unexpected local duplicate")
    current.add(key)
    if(!before.has(key))continue
    if(before.get(key)!==1)throw Error("historical frequency")
    atoms.push(L.build([P.project(g)]))
  }
  atoms.sort((a,b)=>{const x=JSON.stringify(a),y=JSON.stringify(b);return x<y?-1:x>y?1:0})
  const t=tables.windows[2]
  if(JSON.stringify(t.rollback)!==JSON.stringify(tables.initial))throw Error("baseline")
  return grouped(L,ops,atoms,t,old.modes.rollback[2],priorProof[2].rollback)
}
if(typeof module!=="undefined")module.exports={run,grouped}
if(typeof require!=="undefined"&&require.main===module){
  const fs=require("node:fs"),crypto=require("node:crypto")
  if(!process.argv[2])throw Error("supply fastfood.tsv")
  const P=require("./lifetime_model.cjs")()
  const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch)
  const ops=require("./progress_select.cjs")(L)
  const bytes=fs.readFileSync(process.argv[2]),src=require("./dogo_sources.json").fastfood
  const blob=crypto.createHash("sha1").update("blob "+bytes.length+"\0").update(bytes).digest("hex")
  if(bytes.length!==src.size||blob!==src.blob)throw Error("TSV identity")
  const z=require("./dogo_eval.cjs").parse(bytes.toString("utf8"),5120)
  const hash=s=>crypto.createHash("sha256").update(s,"utf8").digest("hex")
  const old=require("./progress_select_first.json").fastfood
  if(hash(z.used)!==old.sha256||z.records!==old.records||Buffer.byteLength(z.used)!==old.bytes)
    throw Error("prefix")
  const tables=require("./progress_select_counts.json").fastfood
  const proof=require("./progress_repeat.json").fastfood
  console.log(JSON.stringify(run(P,L,ops,z.groups,tables,old,proof)))
}
