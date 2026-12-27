// Small interpreter for this straight-line, checked u64 subset only.
// No authority to load, execute or accept a deployed HIA image.
export function feedbackMachine(source){
  const lines=source.trimEnd().split("\n").map(s=>s.trim())
  function check(x){if(!x)throw Error("HIA source or argument")}
  check(lines.shift()==="hia-asm.v1 hepta.hia.program.v8 memfeedback")
  const names={loss_bit:2,mask_bit:3,loss_choose:1,loss_update:2,mask_choose:1,mask_update:2}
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
      const shape={const:"u","compare.ge":"buu","compare.le":"buu","compare.gt":"buu","compare.eq":"buu",
        "bool.and":"bbb","int.mul.checked":"uuu",select:"ubuu"}[op]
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
          case "compare.ge":v.push(v[a]>=v[b]);break
          case "compare.le":v.push(v[a]<=v[b]);break
          case "compare.gt":v.push(v[a]>v[b]);break
          case "compare.eq":v.push(v[a]===v[b]);break
          case "bool.and":v.push(v[a]&&v[b]);break
          case "select":v.push(v[a]?v[b]:v[c]);break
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

// Compare against ordinary integer operations and an independent panel replay.
export function checkFeedbackSource(source,inputs,config){
  const api=feedbackMachine(source),max=(1n<<64n)-1n
  function check(x){if(!x)throw Error("feedback mismatch")}
  let bitTests=0,routeTests=0
  const cases=[0n,1n,2n,53n,max/53n,max/53n+1n,max-1n,max]
  for(let n=0n;n<=63n;n++){
    const r=1n<<n
    cases.push(r-1n,r,r+1n)
  }
  for(const reads of new Set(cases)){
    for(const loss of new Set([0n,1n,53n*reads-1n,53n*reads,53n*reads+1n,max-1n,max])){
      if(loss<0n||loss>max)continue
      check(api.loss_bit(loss,reads)===(reads===0n?max:BigInt(loss>53n*reads)))
      bitTests++
    }
  }
  for(const a of [0n,1n,2n,max])for(const b of [0n,1n,2n,max])for(const c of [0n,1n,2n,max]){
    check(api.mask_bit(a,b,c)===(a>1n||b>1n||c>1n?max:BigInt(!a&&b===c)))
    bitTests++
  }
  const sites=[...new Set(inputs.flatMap(p=>Object.keys(p.table)))].sort()
  const rows=[]
  for(const [t,p] of inputs.entries())for(const [s,key] of sites.entries())if(p.table[key]){
    const refs=[0,1,2,3,4,5,6,7,8,...Object.values(p.choice.choices)]
    check(refs.length===13)
    rows.push({i:rows.length+1,s,t,refs,arr:p.table[key],hash:p.action_hash[key]})
  }
  const results={}
  for(const name of ["loss","mask"]){
    const table=config[name],choose=api[name+"_choose"],update=api[name+"_update"]
    const valid=table.map((_,i)=>BigInt(i))
    for(const n of valid.concat([BigInt(table.length),max])){
      const row=table[Number(n)]
      check(choose(n)===(row?BigInt(row[0]):max))
      for(const bit of [0n,1n,2n,max]){
        check(update(n,bit)===(row&&bit<=1n?BigInt(row[1+Number(bit)]):max))
        routeTests++
      }
      routeTests++
    }
    const executes=new Set(),used=new Set()
    const original=[],trace=[],fullCost={requests:0,masks:0,compare:0,skips:0}
    for(let drop=0;drop<52;drop++){
      const states=sites.map(()=>0n),path=[],before=sites.map(()=>null)
      const active=rows.filter(r=>![r.i,39+r.s,47+r.t].includes(drop))
      for(const r of active){
        const s=r.s,state=states[s],q=Number(choose(state)),a=r.arr[q]
        check(a&&q===table[Number(state)][0])
        if(before[s]!==null)used.add(before[s])
        if(!drop){original[r.i]=q;fullCost.requests+=a[2];fullCost.masks++}
        path[r.i]=q
        if(r.t===4)continue
        const v=r.hash
        const obs=name==="mask"?api.mask_bit(BigInt(v[0]===v[5]),BigInt(v[0]===v[8]),BigInt(v[5]===v[6])):
          api.loss_bit(BigInt(a[1]),BigInt(a[2]))
        check(obs===0n||obs===1n)
        if(name==="mask"){
          const independent=table[Number(state)][1]===table[Number(state)][2]
          if(independent){
            if(!drop)fullCost.skips++
            check(update(state,0n)===update(state,1n))
          }else if(!drop){
            const masks=new Set(v[0]===v[5]?[q,0,5]:[q,0,5,8,6])
            fullCost.masks+=masks.size-1
            fullCost.compare+=v[0]===v[5]?1:3
          }
        }
        const edge=String(state)+"-"+String(obs)
        before[s]=edge
        executes.add(edge)
        states[s]=update(state,obs)
        check(states[s]===BigInt(table[Number(state)][1+Number(obs)]))
      }
      function score(choices){
        const diffs=[1e9,1e9,1e9]
        for(let j=0;j<13;j++){
          let d=-1,h=0,b=-Math.ceil(active.length/2)
          for(const r of active){
            const a=r.arr[choices[r.i]],c=r.arr[r.refs[j]]
            check(a[2]===c[2])
            d+=c[1]-a[1];h+=a[0]-c[0];b+=Number(a[1]<c[1])
          }
          diffs[0]=Math.min(diffs[0],d)
          diffs[1]=Math.min(diffs[1],h)
          diffs[2]=Math.min(diffs[2],b)
        }
        check(Math.min(...diffs)>=0)
        return diffs
      }
      trace.push([drop,...score(original),...score(path),active.filter(r=>path[r.i]!==original[r.i]).length])
    }
    results[name]={trace,fullCost,executedEdges:[...executes].sort(),neededEdges:[...used].sort(),
      choices:original.slice(1)}
  }
  return {bitTests,routeTests,results}
}

export function challengeFeedback(source,inputs,config){
  const verified=checkFeedbackSource(source,inputs,config)
  const changes=[
    ["compare.gt(loss,product)","compare.ge(loss,product)"],
    ['unit:u64 = const() {"value":53}','unit:u64 = const() {"value":52}'],
    ["select(inside,reads,zero)","select(inside,reads,reads)"],
    ["select(positive,flag,invalid)","select(positive,flag,zero)"],
    ["compare.eq(same08,same56)","compare.eq(same05,same56)"],
    ["compare.eq(same05,zero)","compare.eq(same05,one)"],
    ["bool.and(ab,c)","bool.and(ab,b)"],
    ["select(take,hi0,lo0)","select(take,lo0,hi0)"],
    ["select(match0,v0,invalid)","select(match0,v0,v0)"],
    ["select(valid,r5,invalid)","select(valid,r5,r5)"],
    ["select(valid,r7,invalid)","select(valid,r7,r7)"]]
  let rejected=0
  for(const [x,y] of changes){
    const altered=source.replace(x,y)
    if(altered===source)throw Error("missing substitution")
    try{checkFeedbackSource(altered,inputs,config)}
    catch(e){rejected++;continue}
    throw Error("unexpected success "+x)
  }
  return {verified,rejected}
}
