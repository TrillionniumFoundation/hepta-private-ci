// A policy sees only the outcomes at queried positions. An unanswered item
// has no value, including zero. All positions are relative to a fixed panel.
const pop=x=>x.toString(2).split("1").length-1
const positions=Array.from({length:31},(_,i)=>i+1)
const words=Array.from({length:32},(_,i)=>i)
const full=31
function policies(){
  const out=[]
  for(const first of positions){
    const n=pop(first),left=full^first
    if(n<3)continue
    const open=words.filter(v=>(v&first)===v&&pop(v)>=2)
    const next=positions.filter(v=>(v&left)===v)
    const count=n===3?next.length**open.length:1
    for(let code=0;code<count;code++){
      const order={}
      for(let j=0;n===3&&j<open.length;j++){
        order[open[j]]=next[Math.floor(code/(3**j))%3]
      }
      const rest=Object.values(order)
      const kind=n===5?"whole":n===4?"four":
        new Set(rest).size>1?"adaptive":pop(rest[0])===2?"three":"serial"
      out.push({id:out.length,kind,first,order})
    }
  }
  return out
}
function verdict(mask,value){
  if(pop(mask)<3)return null
  if(pop(value)>=4)return 1
  if(pop(mask)-pop(value)>=2)return 0
  return null
}
function runPolicy(p,w){
  let mask=0,value=0,rounds=0
  const trace=[]
  for(;;){
    const decision=verdict(mask,value)
    if(decision!==null)return {decision,reads:pop(mask),extra:rounds-1,trace}
    const next=mask===0?p.first:pop(mask)===3?p.order[value]:full^mask
    if(!next||next&mask||next>full)throw Error("bad query")
    mask|=next
    value|=next&w
    trace.push([next,value])
    rounds++
  }
}
function frontier(rows){
  // All supported points of R + price * E, price >= 0, including ties.
  const better=(x,y)=>x[0]*y[1]>y[0]*x[1]
  const points=new Map()
  for(const r of rows){
    const old=points.get(r.extra)
    if(!old||r.reads<old.reads||r.reads===old.reads&&r.id<old.id)points.set(r.extra,r)
  }
  const result=[]
  for(const a of points.values()){
    let lo=[0,1],hi=null
    for(const b of points.values()){
      if(b===a)continue
      if(b.extra>a.extra){
        const l=[a.reads-b.reads,b.extra-a.extra]
        if(better(l,lo))lo=l
      }else{
        const h=[b.reads-a.reads,a.extra-b.extra]
        if(!hi||better(hi,h))hi=h
      }
    }
    if(!hi||!better(lo,hi))result.push({...a,lo,hi})
  }
  return result.sort((a,b)=>b.extra-a.extra)
}
function summarize(rows){
  const best=rows.reduce((a,b)=>a.reads<b.reads||a.reads===b.reads&&a.extra<=b.extra?a:b)
  return {count:rows.length,best,max:Math.max(...rows.map(x=>x.reads)),frontier:frontier(rows)}
}
export function batchChoice(paired){
  const check=(x,m)=>{if(!x)throw Error(m)}
  const offers=paired.kept.filter(r=>r.train).map(r=>({...r,w:parseInt(r.word,2)}))
  const all=policies(),n=offers.length
  check(n===39&&paired.paid===5*n&&all.length===816,"size")
  const table=all.map(p=>words.map(w=>{
    const v=runPolicy(p,w)
    check(v.decision===Number(pop(w)>=4),"completion")
    let m=0
    for(const [i,[asked,value]] of v.trace.entries()){
      m|=asked
      const values=new Set(words.filter(u=>(u&m)===value).map(u=>Number(pop(u)>=4)))
      check((values.size===1)===(i===v.trace.length-1),"unnecessary continuation")
    }
    return v
  }))
  const groups=["whole","four","three","serial","adaptive"]
  const fixed=all.filter(p=>p.kind!=="adaptive")
  const canonical=all.find(p=>p.first===28&&p.kind==="serial"&&p.order[28]===2)
  check(canonical&&offers.every(x=>table[canonical.id][x.w].decision===x.take),"origin")
  function score(id,sample){
    let reads=0,extra=0
    for(const x of sample){
      const v=table[id][x.w];reads+=v.reads;extra+=v.extra
    }
    return {id,reads,extra}
  }
  const rows=all.map(p=>score(p.id,offers))
  const byKind={}
  for(const k of groups)byKind[k]=summarize(rows.filter(v=>all[v.id].kind===k))
  const prices=[[0,1],[1,4],[1,2],[3,4],[1,1],[2,1]]
  const years=Array.from({length:12},(_,i)=>2013+i)
  function fold(train,evalSet,space,[a,b]){
    const cost=r=>b*r.reads+a*r.extra
    const best=space.map(p=>score(p.id,train)).sort((x,y)=>cost(x)-cost(y)||x.extra-y.extra||x.id-y.id)[0]
    const sel=score(best.id,evalSet)
    return {...sel,delta:5*b*evalSet.length-cost(sel),n:evalSet.length}
  }
  function report(mode,space,price){
    const results=years.slice(mode==="past"?3:0).map(year=>{
      const sample=offers.filter(x=>x.year===year)
      const train=offers.filter(x=>mode==="past"?x.year<year:x.year!==year)
      return {year,...fold(train,sample,space,price)}
    })
    const sum=k=>results.reduce((n,r)=>n+r[k],0)
    return {mode,space:space.length,price,paid:sum("n")*5,reads:sum("reads"),extra:sum("extra"),
      gainNumerator:sum("delta"),win:results.filter(r=>r.delta>0).length,loss:results.filter(r=>r.delta<0).length,results}
  }
  const cv=["past","omit"].flatMap(m=>[fixed,all].flatMap(space=>prices.map(p=>report(m,space,p))))
  const names=new Set([canonical.id,...cv.flatMap(r=>r.results.map(v=>v.id)),
    ...Object.values(byKind).flatMap(r=>r.frontier.map(p=>p.id)),
    ...frontier(rows).map(x=>x.id),...frontier(fixed.map(p=>rows[p.id])).map(x=>x.id)])
  const examples=all.filter(p=>names.has(p.id))
  return {policies:all.length,checked:all.length*32,origin:rows[canonical.id],byKind,
    unrestricted:frontier(rows),fixed:frontier(fixed.map(p=>rows[p.id])),cv,examples}
}

// Pure minimax certificate. Evaluate the adversary (uniform loss position)
// against each policy, and the randomized first-four rule against every input.
export function minimax(paired){
  const all=policies(),prior=words.filter(w=>pop(w)===4)
  const mix=all.filter(p=>p.kind==="four")
  const sum=rows=>rows.reduce(([u,v],r)=>[u+r.reads,v+r.extra],[0,0])
  let separate=0,whole=0,unexpected=0
  for(const p of all){
    const [r,e]=sum(prior.map(w=>runPolicy(p,w)))
    if(p.first===full){
      if(r!==25||e!==0)throw Error("all at once")
      whole++
    }else{
      if(r<24||e<4)throw Error("dual")
      if(r===24&&e===4)separate++
      if(!words.some(w=>{
        const v=runPolicy(p,w)
        return v.reads===5&&v.extra>0
      }))unexpected++
    }
  }
  const bounds=words.map(w=>sum(mix.map(p=>runPolicy(p,w))))
  if(mix.length!==5||prior.length!==5||unexpected||
    bounds.some(([r,e])=>r>24||e>4)||prior.some(w=>String(bounds[w])!=="24,4"))throw Error("primal")
  const byWins=Array.from({length:6},(_,n)=>{
    const same=words.filter(w=>pop(w)===n).map(w=>bounds[w])
    if(!same.every(row=>String(row)===String(same[0])))throw Error("exchangeability")
    return same[0]
  })
  const sample=paired.kept.filter(x=>x.train).map(x=>bounds[parseInt(x.word,2)])
  const totals=sample.reduce(([a,b],[c,d])=>[a+c,b+d],[0,0])
  return {denominator:5,byWins,totals,baseline:sample.length*25,whole,separate,unexpected}
}

// Only subtract the historical samples for untouched suffix positions. All
// other time is held fixed, including the initial grant and last retained commit.
export function prefixMeter(data,paired,arm,floor=3){
  const check=b=>{if(!b)throw Error("meter")}
  const side=name=>["early","late"].flatMap(k=>data["paired_"+arm+"_"+name+"_"+k])
  const ac=side("ac"),b=side("b"),rows=[]
  let paid=0,wall=0,cpu=0,before=0,prior=0,after=0,allFree=0,full=0,saved=0,savable=0
  const components={read:0,append:0,sync:0,commit:0}
  for(const [index,item] of paired.kept.entries()){
    const {year,slot,word,take,train}=item,x=year-2013
    const elapsed=ac[x].result.elapsed_ns[slot],ipc=b[x].ipc[slot][0]
    const event=b[x].payments.find(v=>v.panel===slot)
    check(x*8+slot===index&&elapsed>=ipc&&Boolean(train)===Boolean(event))
    let k=0,ns=0,proc=0
    if(event){
      let wins=0
      do{wins+=Number(word[k++])}
      while(k<floor||wins<4&&k-wins<2)
      check((wins>=4)===Boolean(take))
      for(const key of Object.keys(components)){
        const m=event.measures[key],start=Number(key==="commit")
        check(m.length===5+start)
        for(const [w,c] of m.slice(start+k)){
          check(Number.isSafeInteger(w)&&w>=0&&Number.isSafeInteger(c)&&c>=0)
          ns+=w;proc+=c;components[key]+=w
        }
      }
      check(ns<=event.wall&&event.wall<=ipc&&proc<=event.cpu)
      paid+=k;wall+=ns;cpu+=proc;saved+=5-k;savable+=Number(k<5)
    }
    full+=elapsed
    prior+=ipc
    before+=Number(elapsed<=4e9)
    after+=Number(elapsed-ns<=4e9)
    allFree+=Number(elapsed-ipc<=4e9)
    if(k&&k<5)rows.push({year,slot,k,ns,proc,elapsed,ipc})
  }
  const ref=data.paired_result.arms[arm].sums
  check(full===ref.full&&before===ref.on_time&&prior===ref.payment&&paid+saved===ref.reads)
  return {arm,floor,paid,saved,savable,wall,cpu,components,full,prior,before,after,allFree,rows}
}

// Small interpreter for this straight-line, checked u64 subset only.
// No authority to load, execute or accept a deployed HIA image.
export function parsePrefix(source){
  const lines=source.trimEnd().split("\n").map(s=>s.trim())
  function check(x){if(!x)throw Error("HIA source or argument")}
  check(lines.shift()==="hia-asm.v1 hepta.hia.program.v8 panelprefix")
  const names={prefix_gate:2}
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
export function verifyGate(source){
  const gate=parsePrefix(source).prefix_gate
  const check=(x,m)=>{if(!x)throw Error(m)}
  const tab={}
  const max=2n**64n-1n
  const cells=[0n,1n,2n,3n,4n,5n,6n,7n,max-1n,max]
  for(const n of cells)for(const w of cells){
    const actual=Number(gate(n,w))
    let target=3
    if(n<=5n&&w<=n){
      const votes=[]
      for(let i=0n;i<=5n-n;i++)votes.push(w+i>=4n?2:1)
      target=n<3n||new Set(votes).size>1?0:votes[0]
    }
    check(target===actual,"count decision")
    tab[actual]=(tab[actual]||0)+1
  }
  let calls=0
  for(const p of policies())for(const w of words){
    const {trace,decision}=runPolicy(p,w)
    let count=0
    for(const [i,[asked,seen]] of trace.entries()){
      count+=pop(asked)
      const y=gate(BigInt(count),BigInt(pop(seen)))
      check(Number(y)===(i===trace.length-1?decision+1:0),"policy decision")
      calls++
    }
  }
  return {tab,calls}
}
