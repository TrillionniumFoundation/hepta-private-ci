// Source-level checker for this single HIA program. It has no compiler or execution authority.
export function testGate(text,data) {
  const cap=1n<<60n, invalid=(1n<<64n)-1n
  function check(value,reason="HIA check"){
    if(!value) throw Error(reason)
  }
  const lines=text.trimEnd().split("\n").map(x=>x.trim())
  check(lines.shift()==="hia-asm.v1 hepta.hia.program.v8 dyadicgate")
  check(lines.shift()==="exports(dyadic_exclude)")
  check(lines.shift()==="fn dyadic_exclude(linear:u64,quadratic:u64) -> (u64) effects(trap) entry(entry)")
  check(lines.pop()==="end")
  const scopes=new Map()
  let registers,ops
  const read=(key,type)=>{
    const v=registers.get(key)
    check(v&&v.type===type,"untyped "+key)
    return v.id
  }
  function put(key,type){
    check(!registers.has(key),"redefinition")
    const id=registers.size
    registers.set(key,{id,type})
    return id
  }
  for(const line of lines) {
    if(line.startsWith("block ")){
      const [,key,args]=/^block (\w+)\((.*)\)$/.exec(line)
      check(!scopes.has(key))
      registers=new Map()
      ops=[]
      scopes.set(key,ops)
      for(const arg of args?args.split(","):[]){
        const [name,type]=arg.split(":")
        check(type==="u64")
        put(name,type)
      }
      continue
    }
    if(line.startsWith("branch ")){
      check(line==="branch safe test(linear,quadratic) bad()")
      ops.push(["switch",read("safe","bool"),read("linear","u64"),read("quadratic","u64")])
      continue
    }
    if(line.startsWith("ret(")){
      ops.push(["return",read(/^ret\((\w+)\)$/.exec(line)[1],"u64")])
      continue
    }
    const [,key,type,op,args,payload]=/^(\w+):(bool|u64) = ([.\w]+)\(([^)]*)\)(?: (.*))?$/.exec(line)
    const spec={
      "int.div.checked":["u64","u64","u64"],"int.add.checked":["u64","u64","u64"],
      "compare.gt":["bool","u64","u64"],"compare.le":["bool","u64","u64"],
      "bool.and":["bool","bool","bool"],select:["u64","bool","u64","u64"],const:["u64"]
    }[op]
    const values=args?args.split(","):[]
    check(spec&&type===spec[0]&&values.length===spec.length-1)
    const inputs=values.map((name,i)=>read(name,spec[i+1]))
    if(op==="const"){
      const raw=BigInt(/^\{"value":(\d+)\}$/.exec(payload)[1])
      check(raw>=0n&&raw<=invalid)
      inputs.push(raw)
    }else check(!payload)
    ops.push([op,put(key,type),...inputs])
  }
  check([...scopes.keys()].join()==="entry,test,bad")
  function execute(name,values) {
    for(const [op,out,i,j,k] of scopes.get(name)){
      if(op==="return") return values[out]
      if(op==="switch") return values[out]?execute("test",[values[i],values[j]]):execute("bad",[])
      const a=values[i],b=values[j]
      let x
      switch(op){
        case "const": x=i; break
        case "compare.le": x=a<=b; break
        case "compare.gt": x=a>b; break
        case "int.add.checked": x=a+b; check(x<=invalid); break
        case "int.div.checked": check(b>0n); x=a/b; break
        case "bool.and": x=a&&b; break
        case "select": x=a?b:values[k]; break
        default: throw Error(op)
      }
      values[out]=x
    }
    throw Error("missing return")
  }
  const invoke=(a,b)=>execute("entry",[a,b])
  // For a fixed quadratic term the passing linear terms form a prefix.
  function cutoff(b) {
    let high=cap
    for(let i=0n;i<28n;i++){
      const limit=(999999n+(b>>(2n*i)))<<i
      if(limit<high) high=limit
    }
    return high
  }
  const sample=new Set([0n,1n,cap-1n,cap])
  for(let i=0n;i<=60n;i++){
    for(const offset of [-1n,0n,1n]){
      const z=(1n<<i)+offset
      if(z>=0n&&z<=cap)sample.add(z)
    }
  }
  let points=0,allowed=0,refusals=0,probes=0
  for(const family of data.families) {
    for(const v of family.jobs){
      const row=Object.fromEntries(data.fields.map((f,i)=>[f,v[i]]))
      const a=BigInt(row.linear),b=BigInt(row.quadratic)
      const stop=invoke(a,b)
      check(stop===BigInt(row.rounding)&&stop===BigInt(a<=cutoff(b)))
      points++
      allowed+=Number(stop)
      sample.add(b)
    }
  }
  let z=987654321n
  for(let i=0;i<1024;i++){
    z=(z*6364136223846793005n+1n)%(cap+1n)
    sample.add(z)
  }
  for(const b of sample){
    const limit=cutoff(b)
    for(const a of new Set([0n,1n,limit-1n,limit,limit+1n,cap-1n,cap])){
      if(a<0n||a>cap)continue
      check(invoke(a,b)===BigInt(a<=limit),"integer boundary")
      probes++
    }
  }
  for(const x of [cap+1n,1n<<63n,invalid]){
    for(const y of [0n,cap,invalid]){
      check(invoke(x,y)===invalid&&invoke(y,x)===invalid)
      refusals+=2
    }
  }
  return {points,allowed,refusals,probes,quadratic_terms:sample.size,compiled:false}
}

export function negativeControls(text,data) {
  const rejected=[]
  for(const [find,change] of [
    ['"value":1000000','"value":1000001'],
    ['"value":1000000','"value":999999'],
    ['a0,one','a0,zero'],
    ['checked(b0,four)','checked(b0,two)'],
    ['select(pass27,one,zero)','select(pass27,zero,one)'],
    ['compare.le(linear,cap)','compare.le(quadratic,cap)']
  ]) {
    if(!text.includes(find)) throw Error("missing test input")
    try{testGate(text.replace(find,change),data)}
    catch(e){rejected.push([find,change]);continue}
    throw Error("mutation not detected")
  }
  return {positive:testGate(text,data),rejected}
}
