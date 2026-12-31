"use strict"
function extract(P,L,ops,groups,scores){
  const eq=(a,b,k)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(k)}
  eq(groups.length,5120,"existing boundary")
  const count=g=>L.build(g.map(P.project))
  const initial=count(groups.slice(0,1024))
  const parents={rollback:initial,root:initial}
  const seen=new Set(groups.slice(0,3584).map(x=>JSON.stringify(x)))
  const windows=[]
  for(let j=0;j<3;j++){
    const from=3584+512*j
    const train=count(groups.slice(from-512,from-256))
    const valid=count(groups.slice(from-256,from))
    const test=groups.slice(from,from+512)
    const full=count(test)
    const freq=new Map()
    for(const g of test){
      const key=JSON.stringify(g)
      if(!freq.has(key))freq.set(key,{g,history:seen.has(key),copies:0})
      freq.get(key).copies++
    }
    const distinct=count([...freq.values()].filter(x=>!x.history).map(x=>x.g))
    const byFreq=new Map()
    for(const [key,v] of freq){
      const id=2*v.copies+Number(v.history)
      if(!byFreq.has(id))byFreq.set(id,[])
      byFreq.get(id).push(v.g)
      seen.add(key)
    }
    const classes=[...byFreq.keys()].sort((a,b)=>a-b).map(k=>{
      const list=byFreq.get(k)
      return {prior:Boolean(k%2),copies:k>>1,groups:list.length}
    })
    const current={from,train,valid,full,distinct,...parents,classes}
    for(const m of ["rollback","root"]){
      const row=scores.modes[m][j],p=parents[m]
      eq(row.from,from,"from")
      eq(row.excluded,512-classes.reduce((s,c)=>s+(c.prior?0:c.groups),0),"duplicates")
      const selected=ops.select(initial,p,train,valid,"root")
      const {candidate,...decision}=selected
      eq(row.decision,decision,"decision")
      eq(row.retention,ops.keep(L.measure(L.table(candidate),initial),L.measure(L.table(initial),initial)),"retention")
      const all=L.merge(p,L.merge(train,valid,2),1)
      for(const [v,z] of [[full,row.a],[distinct,row.b]]){
        for(const [k,q] of [["current",p],["anchor",initial],["after",candidate],["unconditional",all]])
          eq(L.measure(L.table(q),v),z[k],"frozen score "+k)
      }
      if(m==="root"||row.pass)parents[m]=candidate
    }
    windows.push(current)
  }
  return {initial,windows}
}
if(typeof module!=="undefined")module.exports=extract

if(typeof require!=="undefined"&&require.main===module){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto")
  const P=require("./lifetime_model.cjs")()
  const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch)
  const ops=require("./progress_select.cjs")(L)
  const parse=require("./dogo_eval.cjs").parse
  const old=require("./progress_select_first.json"),book=require("./dogo_sources.json")
  const hash=s=>crypto.createHash("sha256").update(s,"utf8").digest("hex")
  const result={}
  if(!process.argv[2])throw Error("pass a directory with the five pinned TSV files")
  for(const key of ["airline","fastfood","finance","insurance","media"]){
    const bytes=fs.readFileSync(path.join(process.argv[2],key+".tsv"))
    const blob=crypto.createHash("sha1").update("blob "+bytes.length+"\0").update(bytes).digest("hex")
    if(bytes.length!==book[key].size||blob!==book[key].blob)throw Error(key+" source")
    const z=parse(bytes.toString("utf8"),5120),r=old[key]
    if(z.records!==r.records||hash(z.used)!==r.sha256||Buffer.byteLength(z.used)!==r.bytes)
      throw Error(key+" old prefix")
    result[key]=extract(P,L,ops,z.groups,r)
  }
  const file=JSON.stringify(result)+"\n"
  if(hash(file)!=="c0d732de6779149116c4cb12b22f6df27bda668342b24675ace059c8215f5da9")
    throw Error("count table mismatch")
  process.stdout.write(file)
}
