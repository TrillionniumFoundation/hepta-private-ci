"use strict"
function check(C,Hold,old,wire,data){
  function eq(a,b,k){if(JSON.stringify(a)!==JSON.stringify(b))throw Error(k)}
  const Z=1125902159n, groups=["ring","permutation","collapse","rare"]
  const policies=["ramp","fixed28"], rows=[]
  const add=a=>a.reduce((z,v)=>z+v,0)
  function capture(s){
    if(!policies.includes(s.policy))return s
    if(s.t===0&&s.policy==="ramp")rows.push({ramp:[],fixed28:[]})
    rows.at(-1)[s.policy].push(s.m)
    return s
  }
  const ref=Hold({start:(...a)=>capture(C.start(...a)),next:(...a)=>capture(C.next(...a))})
  eq(ref,old,"old trial")
  eq([old.decision,data.originalDecision,data.developmentOnly],["reject","reject",true],"scope")
  eq(rows.length,16,"streams")
  function bitcount(a){return (a-1n).toString(2).length}
  function bits(n,m){
    const d=2n**BigInt(m-1)
    let sum=0n
    for(let i=0;i<n;i++)sum+=d*(1n+512n*d)**BigInt(i)*(1n+513n*d)**BigInt(n-i-1)
    return bitcount(Z*sum)
  }
  eq(data.lower,[3,4,6,8].map(n=>({n,universalBits:bitcount((49n*32768n)**BigInt(n-1)),
    fixed28Bits:bits(n,28)})),"bounds")
  function channel(lengths,mode,expected){
    const loss=new Set(),flip=new Set(),repeat=new Set()
    function mark(s,p,a){for(let i=s;i<=512;i+=p)a.add(i)}
    if(mode==="isolated")mark(11,19,loss)
    if(mode==="burst")for(let s=31;s<=36;s++)mark(s,67,loss)
    if(mode==="mixed"){
      mark(8,47,loss);mark(509,1,loss);mark(17,43,flip);mark(21,53,repeat)
      for(const x of loss){flip.delete(x);repeat.delete(x)}
      for(const x of flip)repeat.delete(x)
    }
    const missing=new Set([...loss,...flip,...repeat])
    const gaps=[...missing].filter(t=>!missing.has(t-1))
    const skipped=gaps.map(t=>{let a=t;while(missing.has(a))a++;return a-t})
    let suffix=0
    while(missing.has(512-suffix))suffix++
    const b=add(lengths),r=add([...missing].map(t=>lengths[t]))
    const extra=add([...repeat].map(t=>lengths[t-1]))
    const total=b+r+extra+10*gaps.length,packets=513+repeat.size+missing.size+gaps.length
    const fact={drops:loss.size,damaged:flip.size,stale:repeat.size,validFirst:513-missing.size,
      longest:Math.max(0,...skipped),nextResync:gaps.length-Number(!!suffix),suffix,
      base:b,extra,nacks:gaps.length,control:10*gaps.length,replay:missing.size,repairBytes:r,
      lostAgain:gaps.length,packets,total,withIPv4UDP:total+28*packets}
    eq(fact,expected,"channel "+mode)
  }
  const accum={}
  for(let i=0;i<16;i++){
    const row=data.cases[i],group=groups[i>>2],oldCase=old.byGroup[group].cases[i%4]
    eq([row.id,row.group,row.n],[i+1,group,oldCase.n],"case")
    for(const p of policies){
      const widths=rows[i][p],s=row[p],n=row.n,prev=oldCase.arms[p]
      eq([widths.length,s.changes,s.probes,s.resumes],[513,prev.changes,prev.probes,512],"cost")
      const lenses=widths.map(m=>10+Math.ceil(bits(n,m)/8)),base=add(lenses)
      const plain=add(widths.map(m=>18+Math.ceil(n*(m+16)/8)))
      const compact=add(widths.map(m=>10+Math.ceil((31+n*(m+9))/8)))
      const d=Number(p==="ramp"),exceptions=widths.slice(0,-1).filter(m=>m!==28).length
      let lookups=0
      for(let t=0;t<=512;t++)lookups+=widths.slice(Math.min(480,t-t%32),t).filter(m=>m!==28).length
      eq([s.frameBytes,s.bodyBytes,s.peak,s.plain,s.compact,s.indexed16,s.indexed1,s.indexedTags,s.scans,s.tagScans],
         [base,base-5130,Math.max(...lenses),plain,compact,base+d*64,base+d*1024,
          base+d*(126+Math.ceil(3*exceptions/8)),d*3840,d*lookups],"storage")
      for(const m of ["clean","isolated","burst","mixed"])channel(lenses,m,s.modes[m])
      for(const g of ["all",group]){
        accum[g]??={}
        accum[g][p]??={}
        for(const k of ["frameBytes","indexed16","indexed1","indexedTags","bodyBytes"]){
          accum[g][p][k]=(accum[g][p][k]||0)+s[k]
        }
      }
    }
  }
  for(const [g,arms] of Object.entries(accum))
    for(const [p,row] of Object.entries(arms))
      for(const [k,v] of Object.entries(row))eq(v,data.byGroup[g][p][k],"aggregate "+g+" "+p+" "+k)
  eq(wire(Hold,C),data,"full replay")
  return {exactReplay:true,streams:16,arms:32,snapshots:16416,restarts:16384,lossCases:128,
    originalDecision:old.decision,developmentOnly:true}
}
if(typeof module!=="undefined"){
  module.exports=check
  if(require.main===module)console.log(JSON.stringify(check(require("./belief_precision.cjs"),
    require("./precision_hold.cjs"),require("./precision_hold.json"),
    require("./precision_wire.cjs"),require("./precision_wire.json"))))
}
