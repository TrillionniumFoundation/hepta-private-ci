import {pairedMargin,reconcile} from "./panel_bound.mjs"
// Small interpreter for this straight-line, checked u64 subset only.
// No authority to load, execute or accept a deployed HIA image.
export function parseAdvice(source){
  const lines=source.trimEnd().split("\n").map(s=>s.trim())
  function check(x){if(!x)throw Error("HIA source or argument")}
  check(lines.shift()==="hia-asm.v1 hepta.hia.program.v8 paneladvice")
  const names={panel_extra:2}
  check(lines.shift()==="exports("+Object.keys(names).join(",")+")")
  const max=(1n<<64n)-1n
  const u=x=>typeof x==="bigint"&&x>=0n&&x<=max
  const functions={}
  for(const [name,n] of Object.entries(names)){
    const sig=/^fn (\w+)\(([^)]*)\) -> \(u64\) effects\(trap\) entry\(entry\)$/.exec(lines.shift())
    check(sig&&sig[1]===name&&lines.shift()==="block entry("+sig[2]+")")
    const types=new Map(),program=[]
    const put=(s,t)=>{
      check(/^\w+$/.test(s)&&!types.has(s))
      types.set(s,{i:types.size,t})
    }
    for(const a of sig[2].split(",")){
      check(/^\w+:u64$/.test(a))
      put(a.slice(0,-4),"u64")
    }
    check(types.size===n)
    for(;lines.length&&!lines[0].startsWith("ret(");){
      const m=/^(\w+):(u64|bool) = ([\w.]+)\(([^)]*)\)(?: \{"value":(\d+)\})?$/.exec(lines.shift())
      check(m)
      const [,key,type,op,args,raw]=m
      const shape={const:"u","compare.le":"buu","compare.gt":"buu","compare.eq":"buu",
        "bool.and":"bbb","int.sub.checked":"uuu","int.div.checked":"uuu","int.add.checked":"uuu","int.mul.checked":"uuu",select:"ubuu"}[op]
      const ids=args?args.split(","):[]
      check(typeof shape==="string"&&shape.length===ids.length+1&&shape[0]===type[0])
      const operands=ids.map((s,j)=>{
        const x=types.get(s)
        check(x&&x.t[0]===shape[j+1])
        return x.i
      })
      if(op==="const"){check(raw!==undefined&&u(BigInt(raw)));operands.push(BigInt(raw))}
      else check(raw===undefined)
      put(key,type)
      program.push([op,...operands])
    }
    const result=/^ret\((\w+)\)$/.exec(lines.shift())
    check(result&&types.get(result[1])?.t==="u64"&&lines.shift()==="end")
    const target=types.get(result[1]).i
    functions[name]=(...v)=>{
      check(v.length===n&&v.every(u))
      for(let i=0;i<program.length;i++){
        const [op,a,b,c]=program[i]
        switch(op){
          case "const":v.push(a);break
          case "compare.le":v.push(v[a]<=v[b]);break
          case "compare.gt":v.push(v[a]>v[b]);break
          case "compare.eq":v.push(v[a]===v[b]);break
          case "bool.and":v.push(v[a]&&v[b]);break
          case "select":v.push(v[a]?v[b]:v[c]);break
          case "int.sub.checked":check(v[a]>=v[b]);v.push(v[a]-v[b]);break
          case "int.div.checked":check(v[b]>0n);v.push(v[a]/v[b]);break
          case "int.add.checked":check(u(v[a]+v[b]));v.push(v[a]+v[b]);break
          case "int.mul.checked":{
            const x=v[a]*v[b]
            check(u(x));v.push(x);break
          }
          default:throw Error(op)
        }
      }
      return v[target]
    }
  }
  check(!lines.length)
  return functions
}

export function checkAdvice(src,records,hash){
  const ok=t=>{if(!t)throw Error("advice mismatch")}
  const {panel_extra:compute}=parseAdvice(src)
  const max=2n**64n-1n,terms={}
  let tested=0,mutations=0,malformed=0,real=0
  const calls=(offer,word,value)=>{
    ok(compute(offer,word)===BigInt(value))
    tested++
    terms[value]=(terms[value]||0)+1
  }
  for(const offer of [0,1,2])for(let w=0;w<1024;w++){
    const bits=w.toString(2).padStart(10,"0").split("").map(Number)
    let value=10
    if(offer<=1){
      let data
      try{data=pairedMargin(offer===1?"1010101010":"0000000000",bits)}
      catch(e){if(e.message!=="pair")throw e}
      if(data)value=offer===0?9:Math.max(0,3-data[1])
    }
    calls(BigInt(offer),BigInt(w),value)
  }
  for(const a of [0n,1n,2n,max])for(const b of [1024n,1025n,max])calls(a,b,10)
  calls(max,682n,10)
  for(const [i,[,q]] of records.score_readback_requests.entries()){
    const [,v]=records.score_readback_replies[i]
    const [offer,margin,take]=pairedMargin(q[3],v[5])
    const z=compute(BigInt(offer),BigInt("0b"+v[5].join("")))
    ok((z===0n)===Boolean(take)&&z===BigInt(offer?Math.max(0,3-margin):9))
    real++
  }
  function mustFail(f){
    let failed=false
    try{f()}catch{failed=true}
    ok(failed)
  }
  for(const bad of [
    src.replace("entry(entry)","entry(other)"),
    src.replace("mid1:u64","mid1:bool"),src.replace("known:bool","active:bool"),
    src.replace("ret(result)","ret(small)"),src.replace("1023",max+1n+""),
    src.replace("answers,limit","missing,limit"),src+"end\n"
  ]){mustFail(()=>parseAdvice(bad));malformed++}
  for(const a of [[1n],[-1n,0n],[1n,max+1n],[1,682n]]){mustFail(()=>compute(...a));malformed++}
  for(const fn of [
    r=>r.score_readback_requests.pop(),
    r=>r.score_readback_replies[0][1][5][0]^=1,
    r=>r.score_readback_ac.channels.reverse(),
    r=>r.score_readback_b.years[0].cold--,
    r=>r.paired_single_b_late[0].result.stamps.reverse(),
    r=>r.paired_double_ac_early[3].result.cases.reverse(),
    r=>r.paired_single_b_early[0].payments.pop(),
    r=>r.paired_result.arms.double.functional.restores--,
    r=>r.fremont_offline.cases[0].probe.selected[1]++,
    r=>r.fremont_offline.cases[2].whole.read[2]--
  ]){
    const v=JSON.parse(JSON.stringify(records))
    fn(v)
    mustFail(()=>reconcile(v,hash))
    mutations++
  }
  return {tested,terms,real,malformed,mutations}
}
