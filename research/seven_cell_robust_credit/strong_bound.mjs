import {readFileSync} from "node:fs"

// Reconstruct shifted effect bounds from precommitted integer log floors only.
// All reported quantities use BigInt rational arithmetic rounded toward minus infinity.
function effectBounds(old, matched) {
  const check = value => {if (!value) throw Error("check failed")}
  const unit=100000000n, precision=1000000000000n
  function rational(a,b=1n) {
    a=BigInt(a)
    b=BigInt(b)
    check(b!==0n)
    if (b<0n) { a= -a; b= -b }
    let x=a<0n?-a:a, y=b
    while (y!==0n) [x,y]=[y,x%y]
    return [a/x,b/x]
  }
  const q = v=>Array.isArray(v)?v:rational(v)
  const add = (a,b)=>rational(q(a)[0]*q(b)[1]+q(b)[0]*q(a)[1],q(a)[1]*q(b)[1])
  const mul = (a,b)=>rational(q(a)[0]*q(b)[0],q(a)[1]*q(b)[1])
  const div = (a,b)=>mul(a,rational(q(b)[1],q(b)[0]))
  const sub = (a,b)=>add(a,mul(-1,b))
  const le = (a,b)=>sub(b,a)[0]>=0n
  function scale(x) {
    check(le(0,x))
    const n=precision*q(x)[0]/q(x)[1]
    check(n<=BigInt(Number.MAX_SAFE_INTEGER))
    return Number(n)
  }
  function logUpper(x) {
    const z=div(sub(x,1),add(x,1))
    check(le(-1,z)&&le(z,1))
    const square=mul(z,z)
    let power=z, y=0
    for (let i=1;i<=47;i+=2) {
      y=add(y,div(mul(2,power),i))
      power=mul(power,square)
    }
    if (le(0,z)) y=add(y,div(mul(2,power),mul(49,sub(1,square))))
    return y
  }
  function bound(n,log,k,[D,b,B]) {
    check(Number.isSafeInteger(log))
    const m=rational(log,unit)
    const lo=logUpper(div(b,D)),hi=logUpper(div(B,D))
    check(le(k,m)&&le(lo,0)&&le(m,mul(n,hi))&&le(0,b)&&le(b,D)&&le(D,B))
    const w=div(sub(m,mul(n,lo)),sub(hi,lo))
    check(le(0,w)&&le(w,n))
    const count=add(sub(n,w),mul(w,div(b,B)))
    const margin=sub(m,k)
    const d=div(mul(b,margin),add(count,margin))
    const penalty=mul(d,add(div(sub(n,w),sub(b,d)),div(w,sub(B,d))))
    check(le(penalty,margin)&&le(div(mul(b,margin),add(n,margin)),d))
    return d
  }
  const sets={
    iid:[rational(1526,1000),rational(11825,10000),11],
    ood:[rational(2051,1000),rational(111,100),25],
    pooled:[rational(2051,1000),rational(117625,100000),25]
  }
  function replay(raw,k,ns,schedule) {
    check(raw.namespace==="hepta-seven-f6484b50/"+ns)
    const minima=[]
    let passed=false
    for (const [i,stage] of raw.prefixes.entries()) {
      check(!passed && schedule[i]===stage.pairs)
      const n=stage.pairs
      check(stage.counts.complete_conditional_PMFs===8*n)
      let m=Infinity
      for(const law of ["learned","independent"]) {
        const t=stage.cert[law]
        check(t.native_calls===9*n && t.pairs===n)
        let ok=true
        for(const [name,[T,a]] of Object.entries(sets)) {
          const v=t.groups[name]
          check(v.log_lower.length===3 && v.log_lower.every(Number.isSafeInteger))
          check(le(-unit,v.worst_parent)&&le(v.worst_parent,mul(unit,T))&&sub(mul(unit,a),v.child)[0]===0n)
          const z=Math.min(...v.log_lower)
          check(v.passed===(BigInt(z)>=BigInt(k)*unit))
          ok=ok&&v.passed
          m=Math.min(m,z)
        }
        check(t.passed===ok)
      }
      minima.push(m)
      passed=BigInt(m)>=BigInt(k)*unit
      check(stage.passed===passed)
    }
    check(passed)
    const last=raw.prefixes.at(-1),groups={}
    for(const law of ["learned","independent"]) for(const [name,[T,a,D]] of Object.entries(sets)) {
      const limits=[[5,sub(4,T),add(6,T)],[8,2,14],
        [D,sub(sub(D-1,a),mul(20,sub(T,a))),sub(add(D+19,mul(20,T)),a)]]
      const v=last.cert[law].groups[name].log_lower
      const [m,c,r]=limits.map((e,i)=>bound(last.pairs,v[i],k,e))
      const j=add(m,add(div(c,100),div(r,4)))
      const values=[m,r,c,j],span=add(1,T)
      const sensitivity=[mul(2,span),mul(40,span),12,add(mul(12,span),rational(12,100))]
      groups[name+"/"+law]={floors:values.map(scale),tv:values.map((x,i)=>scale(div(x,sensitivity[i])))}
    }
    const rows=Object.values(groups)
    return {pairs:last.pairs,k,minima,groups,
      minimum:[0,1,2,3].map(i=>Math.min(...rows.map(v=>v.floors[i]))),
      all_component_tv:Math.min(...rows.flatMap(t=>t.tv.slice(0,3))),
      all_utility_tv:Math.min(...rows.map(t=>t.tv[3]))}
  }
  return {scale:Number(precision),log_unit:Number(unit),labels:["mean","risk_reduction","calls_reduction","J"],
          plain:replay(old,6,"population-1",[8192,32768,65536,131072]),
          matched:replay(matched,11,"matched-terminal-1",[32768,65536,131072,262144])}
}

function checkAndReport(read) {
  const old=read("pairlog_result.json")
  const matched=read("strong_receipt.json")
  const actual=effectBounds(old,matched)
  const other=read("pairlog_effect.json").stages.at(-1).lower
  for (const [name,t] of Object.entries(actual.plain.groups)) {
    if (!t.floors.every((x,i)=>x>other[name][i])) throw Error("weaker than previous bound")
  }
  let caught=0
  for (const f of [
    x=>x.prefixes[0].pairs++,
    x=>x.prefixes[1].cert.independent.native_calls--,
    x=>x.prefixes[0].cert.learned.groups.iid.child++,
    x=>x.prefixes[1].counts.complete_conditional_PMFs++,
    x=>x.prefixes.at(-1).cert.independent.groups.iid.log_lower[2]=1099999999,
    x=>x.prefixes.at(-1).cert.independent.passed=false,
    x=>x.prefixes.at(-1).passed=false,
    x=>x.prefixes.shift(),
    x=>x.prefixes.push(x.prefixes.at(-1))
  ]) {
    const trial=JSON.parse(JSON.stringify(matched))
    f(trial)
    try { effectBounds(old,trial) } catch (e) {
      if (e.message!=="check failed") throw e
      caught++
    }
  }
  if (caught!==9) throw Error("missed deliberate change")
  return JSON.stringify({...actual,deliberate_errors_detected:caught},null,2)+"\n"
}

process.stdout.write(checkAndReport(name=>JSON.parse(readFileSync(new URL(name,import.meta.url),"utf8"))))
