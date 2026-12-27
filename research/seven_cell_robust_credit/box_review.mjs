// Use byte strings for tar members. No code from the archive is imported.
export function checkT8(files,hash){
  const check=(ok,k)=>{if(!ok)throw Error("T8 "+k)}
  const same=(a,b)=>Array.isArray(a)?Array.isArray(b)&&a.length===b.length&&a.every((x,i)=>same(x,b[i])):
    a&&typeof a==="object"?!!b&&Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>same(a[k],b[k])):Object.is(a,b)
  const manifest=JSON.parse(files["OUTPUT_MANIFEST.json"])
  check(Object.keys(manifest).length===50&&Object.keys(files).length===51,"members")
  for(const [path,m] of Object.entries(manifest)){
    check(files[path]?.length===m.bytes&&hash(files[path])===m.sha256,"manifest "+path)
  }
  const src=files["t8/SOURCE_LOCK.json"]
  check(hash(src)==="04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2","lock")
  const locked=JSON.parse(src).files
  for(const [path,sha] of Object.entries(locked))
    check(hash(files[path.startsWith("../")?path.slice(3):"t8/"+path])===sha,"code")
  const json=name=>JSON.parse(files["results/"+name+".json"])
  const lines=name=>files["results/"+name+".jsonl"].trimEnd().split("\n").map(v=>JSON.parse(v))
  const result=json("RESULT"),costs=json("FIT_COSTS_FINAL"),fits=json("FIT_RESULTS")
  const curves=lines("CANDIDATE_CURVES"),proofs=lines("CURVATURE_PROOFS"),guards=lines("GUARD_CHECKS")
  check(same(fits,lines("FIT_RESULTS")),"two fit logs")
  const receipt=json("NATIVE_RECEIPT"),journal=lines("NATIVE_CALLS")
  check(receipt.image_sha256===hash(files["t4/source/native_reference/program.elf"]),"native image")
  check(receipt.journal.sha256===hash(files["results/NATIVE_CALLS.jsonl"])&&journal.length===2*receipt.calls,"journal")
  const q=1n<<32n
  const check64=n=>{check(n>=-(1n<<63n)&&n<(1n<<63n),"i64");return n}
  function delta(args){
    check(args.length===6&&args.every(Number.isSafeInteger),"integer")
    const [e,m,eta,scale,lo,hi]=args.map(x=>check64(BigInt(x)))
    check(lo<=hi,"bounds")
    const prod=(x,y)=>check64((x*y)/q)
    const z=prod(prod(prod(e,m),eta),scale)
    return Number(z<lo?lo:z>hi?hi:z)
  }
  let last=-1,trace=""
  const events=[]
  for(let j=0;j<journal.length;j+=2){
    const intent=journal[j],done=journal[j+1],id=j/2+1
    check(intent.sequence===id&&done.sequence===id&&intent.phase==="intent"&&done.phase==="returned","order")
    check(intent.monotonic_ns>=last&&done.monotonic_ns>=intent.monotonic_ns,"time")
    last=done.monotonic_ns
    check(intent.expected===done.value&&done.value===delta(intent.arguments),"return")
    trace+=JSON.stringify([intent.arguments,done.value])+"\n"
    events.push(intent)
  }
  check(hash(trace)===receipt.trace_sha256,"trace")
  check(fits.length===72&&costs.length===72&&result.families.length===24&&curves.length*2===events.length,"sizes")
  const base="monotone_backtracking",guard="armijo_a_guarded_backtracking",fixed="fixed_monotone_gate"
  const arms=[base,guard,fixed],stats={},paths=new Map()
  for(const arm of arms)stats[arm]={cpu:0,wall:0,candidates:0,accepted:0,physical:0,identical:0,withinFitDistinct:0}
  let pos=0
  for(const fit of fits){
    const {arm,seed}=fit,tag=seed+"/"+arm,entry=stats[arm]
    const c=costs.filter(r=>r.seed===seed&&r.arm===arm)
    check(c.length===1&&!paths.has(tag)&&entry,"fit key")
    const cost=c[0].complete_fit_through_cost_record_fsync
    const candidates=curves.filter(r=>r.seed===seed&&r.arm===arm)
    const accepted=[],memo=new Set()
    check(fit.native_sequence_start===pos+1&&fit.candidate_proposals===candidates.length,"start")
    let state=[0,0]
    for(const [j,x] of candidates.entries()){
      check(x.candidate_index===j+1&&same(state,x.parameters_q32)&&x.native_sequence_start===pos+1,"candidate")
      const first=events[pos],second=events[pos+1]
      const pair=first.arguments.every((v,i)=>v===second.arguments[i])
      if(pair)entry.identical++
      for(let i=0;i<2;i++){
        const r=events[pos++]
        check(Object.is(r.input_gradient,x.native_wrapper_input[i])&&r.input_gradient*2**32===r.arguments[0],"input")
        check(x.native_delta_q32[i]===r.expected&&state[i]+r.expected===x.candidate_parameters_q32[i],"update")
        memo.add(String(r.arguments))
      }
      check(x.native_sequence_end===pos&&x.accepted===x.acceptance.certified_acceptance,"end")
      if(x.accepted){state=x.candidate_parameters_q32;accepted.push(state)}
      check(same(state,x.next_parameters_q32),"commit")
    }
    check(same(state,fit.parameters_q32)&&fit.native_sequence_end===pos&&fit.native_calls===2*candidates.length,"finish")
    check(accepted.length===fit.accepted_proposals&&c[0].native_calls===fit.native_calls,"accounting")
    entry.cpu+=cost.cpu_seconds
    entry.wall+=cost.wall_seconds
    entry.physical+=fit.native_calls
    entry.candidates+=candidates.length
    entry.accepted+=accepted.length
    entry.withinFitDistinct+=memo.size
    paths.set(tag,{candidates,accepted,end:state,cost})
  }
  check(pos===events.length,"coverage")
  for(const arm of arms){
    const info=result.arms[arm],s=stats[arm]
    check(s.physical===info.native_calls&&s.accepted===info.accepted_proposals&&s.identical===s.candidates,"totals")
    for(const [tag,unit] of [["cpu","cpu_seconds"],["wall","wall_seconds"]]){
      const close=info.guard_final_close_cost[unit]
      check(close===(arm===guard?result.common_costs.guard_final_close_attributed_to_guard[unit]:0),"close")
      s[tag]+=close
      check(Math.abs(s[tag]-info.measured_arm_cost_including_guard_close[unit])<1e-10,"timing")
    }
  }
  function rational(v){
    if(v.includes("/"))return v.split("/").map(BigInt)
    const [s,p=""]=v.split(".")
    return [BigInt(s+p),10n**BigInt(p.length)]
  }
  const eq=(x,y)=>x[0]*y[1]===y[0]*x[1]
  const abs=n=>n<0n?-n:n
  const omit=({arm,native_sequence_start,native_sequence_end,...rest})=>rest
  const families=[]
  let decisions=0,stops=0,suffix=0
  for(let seed=278001;seed<=278024;seed++){
    const a=paths.get(seed+"/"+base),b=paths.get(seed+"/"+guard),f=paths.get(seed+"/"+fixed)
    const row=result.families.find(x=>x.seed===seed)
    check(row&&same(a.end,b.end)&&same(a.accepted,b.accepted),"matched path")
    for(const [j,c] of b.candidates.entries())check(same(omit(c),omit(a.candidates[j])),"prefix")
    for(const c of a.candidates.slice(b.candidates.length)){
      check(!c.accepted&&same(c.parameters_q32,b.end)&&same(c.next_parameters_q32,b.end),"suffix")
      suffix++
    }
    for(const arm of arms){
      const z=row.arms[arm],p=paths.get(seed+"/"+arm)
      check(same(z.final_q32,p.end)&&z.actual_native_calls===2*p.candidates.length,"reported outcome")
    }
    check(same(row.arms[base].assessment_ndu,row.arms[guard].assessment_ndu)&&
      same(row.arms[base].assessment_gain,row.arms[guard].assessment_gain),"assessment")
    const list=guards.filter(g=>g.seed===seed)
    const proof=proofs.find(g=>g.seed===seed).proof
    check(proof.proved&&proof.ordered_world_keys.length===12&&list.length===b.candidates.length+1,"guard coverage")
    for(const [j,item] of list.entries()){
      const state=j?b.candidates[j-1].next_parameters_q32:[0,0]
      const dec=item.decision
      check(item.before_candidate_index===j+1&&same(state,item.parameters_q32),"guard state")
      check(same(dec.gradient,a.candidates[j].current_interval.tied_derivative),"gradient")
      const [mu,d]=rational(dec.mu_exact),[m,e]=rational(dec.magnitude_exact)
      check(mu>0n&&m>=0n&&eq([mu,d],rational(proof.mu_lower)),"curvature")
      for(const [k,v] of dec.gradient_exact.entries()){
        const [x,y]=rational(v)
        check(Number(x)/Number(y)===dec.gradient[k]&&abs(x)*e<=m*y,"endpoint")
      }
      check(dec.gradient_exact.some(s=>{const [x,y]=rational(s);return abs(x)*e===m*y}),"maximum")
      const top=9n*m*m*d,bottom=32n*e*e*mu
      const stop=top*1000000000000n<bottom
      check(eq([top,bottom],rational(dec.remainder_upper_exact))&&stop===dec.stop&&stop===(j===list.length-1),"strict gate")
      decisions++;stops+=Number(stop)
    }
    families.push({seed,accepted:a.accepted.length,tail:a.candidates.length-b.candidates.length,
      checks:list.length,final:b.end[0],lessCpu:b.cost.cpu_seconds<a.cost.cpu_seconds,
      lessWall:b.cost.wall_seconds<a.cost.wall_seconds,
      fixedGap:row.arms[guard].assessment_ndu-row.arms[fixed].assessment_ndu})
  }
  check(decisions===guards.length&&proofs.length===24&&suffix*2===stats[base].physical-stats[guard].physical,"counts")
  return {members:Object.keys(files).length,locked:Object.keys(locked).length,native:events.length,
    distinctAcrossArchive:new Set(events.map(row=>row.arguments.join(","))).size,decisions,stops,suffix,stats,families}
}

// A common box for the training multiset. No curvature logs, training
// outcomes, holdout values, or model evaluations enter the coefficients.
export function boxInputs(worlds,p=31){
  const check=v=>{if(!v)throw Error("domain")}
  const S=1n<<BigInt(p),D=1n<<128n,B=3865470566n
  const abs=x=>x<0n?-x:x
  const up=(x,y)=>(x+y-1n)/y
  function exact(x){
    check(Number.isFinite(x))
    const a=x*2**128
    check(Number.isInteger(a))
    const v=BigInt(a)
    check(Number(v)/2**128===x&&abs(v)<=D)
    return v
  }
  let tilt=D,a=0n,upper=0n,flow=0n
  const b=exact(worlds[0].beta),g=-2n*exact(worlds[0].gamma)
  check(worlds.length===12&&b>0n&&b<D&&g>0n&&g<D&&p>=12&&p<=31)
  for(const w of worlds){
    check(exact(w.beta)===b&&-2n*exact(w.gamma)===g)
    check(JSON.stringify(w.transition)==="[[[0.75,0.25],[0.25,0.75]],[[0.75,0.25],[0.25,0.75]]]"&&
      JSON.stringify(w.initial)==="[0.5,0.5]"&&w.reward.length===2&&w.reward[0].length===2&&
      JSON.stringify(w.reward[0])===JSON.stringify(w.reward[1])&&w.terminal.length===2)
    const [rm,rp]=w.reward[0].map(exact),[tm,tp]=w.terminal.map(exact)
    const dz=abs(tp-tm),dc=abs(rp-rm)
    // R0 numerator in units 1/(4 * 2^32 * D).
    const terminal=(abs(tp+tm)<<33n)+dz*B
    if(terminal>upper)upper=terminal
    if(dz<tilt)tilt=dz
    if(dc>a)a=dc
    for(const v of [rm,rp])if(abs(v)>flow)flow=abs(v)
  }
  return {bLow:b*S/D,bHigh:up(b*S,D),gLow:g*S/D,gHigh:up(g*S,D),
    initial:up(upper*S,D<<34n),z:tilt*S/(4n*D),reward:up(flow*S,D),slope:up(a*S,2n*D)}
}
export function boxLower(coeff,p=31,taps=2){
  const {bLow,bHigh,gLow,gHigh,initial,z,reward,slope}=coeff
  const S=1n<<BigInt(p)
  if(Object.values(coeff).some(x=>x<0n||x>S)||bLow>bHigh||gLow>gHigh||
     taps<1||taps>10||p<12||p>31)throw Error("bounds")
  const down=(a,b)=>a*b/S,up=(a,b)=>(a*b+S-1n)/S
  let R=initial,L=z,U=0n
  for(let j=0;j<10;j++){
    const K=bLow-up(gHigh,R)
    if(K<=0n||R>S||L>S||U>S)return 0n
    const add=j<taps?down(gLow,down(L,L)):0n
    U=down(K,U)+add
    if(j<9){
      R=reward+up(bHigh,R)
      if(j+1<taps){
        const q=down(K,L)
        L=q<=slope?0n:q-slope
      }
    }
  }
  return U<=S?U:0n
}
export function replayBoxes(training,checks){
  const report=[],table=[]
  for(const p of Array.from({length:20},(_,i)=>12+i)){
    const S=1n<<BigInt(p)
    const summary=[]
    for(const taps of [1,2,3,4,10]){
      let matches=0,pass=0,unsupported=0,ratio=Infinity
      for(let seed=278001;seed<=278024;seed++){
        const coeff=boxInputs(training.worlds[seed],p),mu=boxLower(coeff,p,taps)
        if(mu===0n)unsupported++
        const trace=checks.filter(x=>x.seed===seed)
        let ok=true
        for(const row of trace){
          const [n,d]=row.decision.magnitude_exact.split("/").map(BigInt)
          const left=9n*1000000000000n*n*n*S,right=32n*mu*d*d
          const stop=left<right
          if(row.decision.stop)ratio=Math.min(ratio,Number(right)/Number(left))
          if(stop!==row.decision.stop)ok=false
          if(stop&&!row.decision.stop)throw Error("earlier stop: inspect before interpreting")
          if(stop)pass++
        }
        if(ok)matches++
        if(p===31&&taps===2)table.push({seed,
          input:Object.fromEntries(Object.entries(coeff).map(([k,v])=>[k,Number(v)])),
          lower:Number(mu),matches:ok})
      }
      summary.push({taps,pass,matches,unsupported,ratio})
    }
    report.push({p,summary})
  }
  return {report,table}
}

// Small interpreter for this straight-line, checked u64 subset only.
// No authority to load, execute or accept a deployed HIA image.
export function parseBox(source){
  const lines=source.trimEnd().split("\n").map(s=>s.trim())
  function check(x){if(!x)throw Error("HIA source or argument")}
  check(lines.shift()==="hia-asm.v1 hepta.hia.program.v8 boxguard")
  const names={box_curvature:4}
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

export function verifyBox(source,training,checks){
  const call=parseBox(source).box_curvature
  const S=1n<<31n, mask=(1n<<32n)-1n
  const names=["bLow","bHigh","gLow","gHigh","initial","z","reward","slope"]
  const check=(x,m="box reproduction")=>{if(!x)throw Error(m)}
  let tests=0,nonzero=0
  function run(args){
    const pack=[0,2,4,6].map(i=>(args[i]<<32n)+args[i+1])
    const actual=call(...pack)
    const spec=Object.fromEntries(names.map((n,i)=>[n,args[i]]))
    const bad=args.some(v=>v>S)||args[0]>args[1]||args[2]>args[3]
    const expected=bad?0n:boxLower(spec,31,3)
    check(actual===expected,"machine")
    tests++
    nonzero+=Number(actual>0n)
    return actual
  }
  // Rational calculation on the rounded input box, rounding only at the end.
  // Propagate R as a fraction; express L, U, K without integer truncation.
  function exact(a){
    const add=([p,q],[r,s])=>[p*s+r*q,q*s]
    const mul=([p,q],[r,s])=>[p*r,q*s]
    const sub=([p,q],[r,s])=>[p*s-r*q,q*s]
    const value=x=>[x,S]
    const [bl,bh,gl,gh,A,z,c,w]=a.map(value)
    const factors=[],slopes=[z]
    let upper=A
    for(let j=0;j<10;j++){
      const k=sub(bl,mul(gh,upper))
      check(k[0]>0n)
      factors.push(k)
      if(j<2){
        const l=sub(mul(k,slopes[j]),w)
        slopes.push(l[0]>0n?l:[0n,1n])
      }
      upper=add(c,mul(bh,upper))
    }
    let curvature=[0n,1n]
    for(let j=0;j<3;j++){
      let term=mul(gl,mul(slopes[j],slopes[j]))
      for(let k=9;k>j;k--)term=mul(term,factors[k])
      curvature=add(curvature,term)
    }
    return curvature
  }
  let stops=0,matched=0
  const outcomes=[]
  for(let seed=278001;seed<=278024;seed++){
    const coeff=boxInputs(training.worlds[seed])
    const args=names.map(k=>coeff[k]),mu=run(args)
    const [numerator,denominator]=exact(args)
    check(mu>0n&&mu*denominator<=S*numerator,"lower bound")
    const group=checks.filter(x=>x.seed===seed)
    for(const g of group){
      const [n,d]=g.decision.magnitude_exact.split("/").map(BigInt)
      const stop=9n*n*n*S*1000000000000n<32n*mu*d*d
      check(stop===g.decision.stop,"stop")
      matched++
      stops+=Number(stop)
    }
    outcomes.push([seed,...args.map(Number),Number(mu),group.length])
    for(let j=0;j<8;j++)for(const v of [0n,1n,S-1n,S,S+1n,mask]){
      const changed=args.slice()
      changed[j]=v
      run(changed)
    }
  }
  // beta=1/2 and reward bound=1/2 keep an initial upper bound of
  // exactly one invariant; all three neighboring cases matter.
  for(const delta of [-1n,0n,1n]){
    const output=run([S/2n,S/2n,S/8n,S/8n,S,S/2n,S/2n+delta,0n])
    check((delta>0n)===(output===0n),"envelope endpoint")
  }
  let state=1549n
  const rand=()=>{
    state=(1664525n*state+1013904223n)&mask
    return state
  }
  for(let j=0;j<4096;j++){
    if(j%4===0)run(Array.from({length:8},rand))
    else{
      const b=rand()%(S/2n)+S/2n,g=rand()%(S/2n),z=rand()%(S/2n)
      run([b,b+1n,g,g+1n,rand()%(S/2n),z,rand()%(S/32n),rand()%(S/16n)])
    }
  }
  check(matched===289&&stops===24)
  return {tests,nonzero,stops,matched,fields:["seed",...names,"floorQ31","decisions"],outcomes}
}

export function boxMutations(source,training,checks){
  const edits=[
    ["denominator","int.div.checked(beta,radix)","int.div.checked(beta,scale)"],
    ["first_rounding","int.add.checked(v40,pad)","int.add.checked(v40,zero)"],
    ["second_rounding","int.add.checked(v68,pad)","int.add.checked(v68,zero)"],
    ["missing_tap","int.add.checked(zero,v51)","int.add.checked(zero,zero)"],
    ["square","int.mul.checked(v67,v67)","int.mul.checked(v67,v3)"],
    ["floor_as_ceiling","int.div.checked(v80,scale)","int.div.checked(v80,pad)"],
    ["bound","compare.le(v59,scale)","compare.le(v59,pad)"],
    ["final_factor","int.mul.checked(v230,v217)","int.mul.checked(scale,v217)"],
    ["drop_refusal","select(v232,v234,zero)","select(v232,v234,v234)"]
  ]
  return edits.map(([id,old,next])=>{
    const changed=source.replace(old,next)
    if(changed===source)throw Error("missing mutation "+id)
    parseBox(changed)
    let caught=false
    try{verifyBox(changed,training,checks)}catch(e){caught=true}
    return {id,caught}
  })
}
