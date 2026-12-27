// Bind the archived A/C reservation, B answer and old usage summaries.
// This computes the margin only; admission requires the original ledger.
export function pairedMargin(flags,bits){
  if(!["0000000000","1010101010"].includes(flags)||!Array.isArray(bits)||bits.length!==10||
     Array.from(bits).some(v=>!Number.isInteger(v)||!(v===0||v===1)))throw Error("format")
  const train=Number(flags[0])
  let margin=0
  for(let i=0;i<10;i+=2){
    if((bits[i]^bits[i+1])!==train)throw Error("pair")
    margin+=bits[i]-bits[i+1]
  }
  return [train,margin,Number(margin>2)]
}
export function reconcile(records,hash){
  const check=(v,s)=>{if(!v)throw Error("replay "+s)}
  const json=v=>JSON.stringify(v)+"\n"
  const same=(x,y)=>json(x)===json(y)
  const packets=records.score_readback_requests,answers=records.score_readback_replies
  const left=records.score_readback_ac,right=records.score_readback_b
  const rounds=records.fremont_offline.cases
  const epoch="40e09e6735f7b5e63761c60795ee4ca52325da63000000000000000000000001"
  const seen=new Set(),items=[],matrices=[],kept=[],tags={}
  function sides(role){
    return ["early","late"].flatMap(k=>records["paired_"+role+"_"+k])
  }
  const ac=sides("single_ac"),b=sides("single_b"),a2=sides("double_ac"),b2=sides("double_b")
  check(packets.length===96&&answers.length===96&&rounds.length===96,"size")
  check(hash(json(packets))===left.requests&&left.requests===right.requests&&
        hash(json(answers))===left.answers&&left.answers===right.answers,"bytes")
  let cold=0,paid=0,adopt=0,edits=0,oneWinLeft=0,wouldChange=0
  for(let y=0;y<12;y++){
    const year=2013+y,mode="fremont"+year
    const av=ac[y].result,bv=b[y].result
    const totals=[0,0,0,0]
    let log="",reads=0,cCalls=0
    for(let slot=0;slot<8;slot++){
      const i=y*8+slot,[r,q]=packets[i],[s,v]=answers[i],old=rounds[i]
      check(r===epoch&&s===epoch&&q.length===6&&v.length===6&&same(q.slice(0,3),["outputs",mode,slot])&&
        same(v.slice(0,3),["scored",mode,slot]),"identity")
      const stamp=q[4]
      check(stamp===v[4]&&stamp===av.stamps[slot]&&stamp===bv.stamps[slot]&&!seen.has(stamp),"reservation")
      seen.add(stamp)
      const binding=v.slice(1,-1)
      log+=[q,v,["replayed",...binding],["verified",...binding]].map(json).join("")
      const bits=v[5],triple=pairedMargin(q[3],bits)
      const [train,margin,take]=triple
      check(old.year===year&&old.slot===slot&&same(triple,[old.proposed,old.margin,old.adopted]),"offline")
      for(const item of [av,bv,a2[y].result,b2[y].result])
        check(item.mode===mode&&same(triple,item.cases[slot]),"paired")
      const use=take?"read":"keep"
      for(const key of ["probe","whole"])check(same(old[key][use],old[key].selected),"use")
      adopt+=take
      const [h,l,n]=old.probe.selected
      totals[0]++;totals[1]+=h;totals[2]+=n;totals[3]+=l
      reads+=5*train
      cCalls+=n
      tags[old.kind]=(tags[old.kind]||0)+1
      const word=bits.filter((_,j)=>j%2===0).join("")
      kept.push({year,slot,train,word,margin,take})
      if(!train)continue
      check(old.probe.read[2]===1&&old.whole.read[2]===old.length&&old.probe.keep[2]===0&&
        old.whole.keep[2]===0&&old.probe.selected[2]===take,"usage cost")
      for(let j=0;j<10;j+=2){
        const alt=bits.slice()
        alt[j]^=1;alt[j+1]^=1
        const [,m,q2]=pairedMargin(q[3],alt)
        if(take)check(m>0,"replacement")
        if(take&&m===1)oneWinLeft++
        wouldChange+=Number(q2!==take)
        edits++
      }
      const x=old.probe,z=old.whole
      items.push([year,slot,margin,1+Math.max(0,3-margin),old.length,
        x.keep[1]-x.read[1],x.read[0]-x.keep[0],z.keep[1]-z.read[1],z.read[0]-z.keep[0]])
    }
    check(same(totals,av.counts.C)&&same(totals,a2[y].result.counts.C),"annual C totals")
    check(hash(log)===av.channel&&av.channel===bv.channel&&av.channel===left.channels[y],"annual transcript")
    check(reads===bv.counts.B[2]&&reads===right.years[y].reads&&reads===b[y].payments.length*5,"debits")
    const report=right.years[y]
    check(report.year===year&&report.committed===8&&report.slots===8&&report.cold===16,"B reopen")
    cold+=report.cold
    paid+=reads
    matrices.push({year,C:totals,reads,cCalls})
  }
  check(items.length===39&&adopt===15&&paid===195&&cold===192,"totals")
  for(const name of ["single","double"]){
    const f=records.paired_result.arms[name].functional
    check(f.restores===192&&f.counts.B[2]===paid&&same(Object.entries(f.categories).sort(),Object.entries(tags).sort()),"paired report")
    const agg=matrices.reduce((acc,m)=>acc.map((n,j)=>n+m.C[j]),[0,0,0,0])
    check(same(agg,f.counts.C),"paired C")
  }
  return {paid,cold,adopt,edits,oneWinLeft,wouldChange,matrices,tags,items,kept}
}
// Enumerate all subsets whose additional B reads plus the first C reads
// fit the original first-use envelope. The extra B labels are an oracle.
export function evidenceEnvelope(items){
  const original=new Map(items.map((v,i)=>[v,i])),profiles=[]
  const source=items.slice().sort((a,b)=>b[3]-a[3]||a[0]-b[0]||a[1]-b[1])
  const byYear=Array.from({length:12},()=>new Int32Array(6)),baseYears=byYear.map(()=>new Int32Array(6))
  const base=new Int32Array(6),predicted=Array(16).fill(0),actual=Array(16).fill(0)
  predicted[0]=1
  for(const x of source){
    const [y,,m,c,l,a,b,d,e]=x
    if(c!==1+Math.max(0,3-m))throw Error("minimum charge")
    for(let z=15;z>=c;z--)predicted[z]+=predicted[z-c]
    if(m<=2)continue
    const v=[c,l,a,b,d,e]
    for(let j=0;j<6;j++){base[j]+=v[j];baseYears[y-2013][j]+=v[j]}
  }
  if(String(base)!=="15,5904,220,3,160554,1346")throw Error("baseline")
  const stack=[],hist={},best={},strictBest={}
  let both=0,notWorse=0,gain=0,strict=0,jack=0,jackStrict=0
  function dfs(start,p,c,a,b,d,e,extra){
    actual[p]++
    if(c<=base[1]){
      both++
      if(a>=base[2]&&b>=base[3]&&d>=base[4]&&e>=base[5]){
        notWorse++
        if(a>base[2]&&d>base[4]){
          gain++
          profiles.push(stack.reduce((n,i)=>n+2**original.get(source[i]),0))
          const key=String(extra)
          hist[key]=(hist[key]||0)+1
          const premium=b>base[3]&&e>base[5]
          if(premium)strict++
          let valid=true
          for(let y=0;y<12;y++){
            const r=byYear[y],f=baseYears[y]
            if(p-r[0]>base[0]-f[0]||c-r[1]>base[1]-f[1]||
               a-r[2]<=base[2]-f[2]||b-r[3]<base[3]-f[3]||
               d-r[4]<=base[4]-f[4]||e-r[5]<base[5]-f[5]){valid=false;break}
          }
          if(valid){jack++;if(premium)jackStrict++}
          function record(group){
            const v=[p,c,a,b,d,e]
            const wins={first:a,whole:d,extra:-extra,stable:valid?d:-Infinity}
            for(const [k,value] of Object.entries(wins)){
              if(value>(group[k]?.score??-Infinity))
                group[k]={score:value,v,extra,slots:stack.map(i=>source[i].slice(0,2))}
            }
          }
          record(best)
          if(premium)record(strictBest)
        }
      }
    }
    for(let i=start;i<source.length;i++){
      const x=source[i],np=p+x[3]
      if(np>15)continue
      const y=byYear[x[0]-2013],nc=x[4]+x[3]-1
      y[0]+=x[3];y[1]+=nc;y[2]+=x[5];y[3]+=x[6];y[4]+=x[7];y[5]+=x[8]
      stack.push(i)
      dfs(i+1,np,c+nc,a+x[5],b+x[6],d+x[7],e+x[8],extra+x[3]-1)
      stack.pop()
      y[0]-=x[3];y[1]-=nc;y[2]-=x[5];y[3]-=x[6];y[4]-=x[7];y[5]-=x[8]
    }
  }
  dfs(0,0,0,0,0,0,0,0)
  if(String(predicted)!==String(actual))throw Error("subset count")
  return {profiles:profiles.sort((a,b)=>a-b),baseline:[...base],byCharge:actual,both,notWorse,gain,strict,jack,jackStrict,hist,best,strictBest}
}
// Audit a subset by taking additions and removals relative to the frozen rule.
// Each coordinate is a gain (positive is better), including saved reads.
const zeros=()=>[0,0,0,0,0,0]
const has=(mask,i)=>Math.floor(mask/(2**i))%2
const add=(x,y)=>x.map((v,j)=>v+y[j])
const limits=[0,0,1,0,1,0]
function gains(item){
  const [,,,c,n,a,b,d,e]=item
  return [-c,-n-c+1,a,b,d,e]
}
export function yearReview(items,mask){
  const deltas=Array.from({length:12},zeros)
  let extra=0,changes=0
  for(const [i,r] of items.entries()){
    const pick=has(mask,i),dir=pick-Number(r[2]>2),y=r[0]-2013
    extra+=pick*(r[3]-1)
    if(dir){
      deltas[y]=add(deltas[y],gains(r).map(x=>dir*x))
      changes++
    }
  }
  const all=deltas.reduce(add,zeros())
  const worst=all.map((x,j)=>x-Math.max(0,...deltas.map(y=>y[j])))
  const misses=worst.map((v,j)=>v<limits[j])
  const excess=deltas.map(row=>all.map((x,j)=>Number(x-row[j]<limits[j])))
  return {all,worst,misses,excess,extra,changes}
}
export function diagnose(items,profiles){
  const axes=zeros(),years=Array.from({length:12},zeros)
  const causes={},joint={},best={},pass=[]
  for(const mask of profiles){
    const {all,worst,misses,excess,extra,changes}=yearReview(items,mask)
    if(all.some((v,j)=>v<limits[j]))throw Error("unexpected inclusion")
    const key=misses.map(Number).join("")
    causes[key]=(causes[key]||0)+1
    const kind=(misses[0]||misses[1]?"over":"paid")+(misses.slice(2).some(Boolean)?"-loss":"-gain")
    joint[kind]=(joint[kind]||0)+1
    for(let j=0;j<6;j++){
      axes[j]+=Number(misses[j])
      for(let y=0;y<12;y++)years[y][j]+=excess[y][j]
      if(!best[j]||worst[j]>best[j].worst[j])best[j]={mask,all,worst,extra,changes}
    }
    if(!misses.some(Boolean))pass.push(mask)
  }
  return {axes,years,causes,joint,best,pass}
}
// Independent enumeration: combine subsets of the old and new approvals,
// never prune on observed loss or hits until the two sides are combined.
export function splitReview(items,maxPrice=15){
  const arms=[[],[]]
  for(let i=0;i<items.length;i++)arms[Number(items[i][2]>2)].push(i)
  const groups=arms.map(side=>{
    const lists=Array.from({length:maxPrice+1},()=>[])
    function visit(start,mask,amounts){
      lists[-amounts[0]].push([...amounts,mask])
      for(let j=start;j<side.length;j++){
        const i=side[j],z=add(amounts,gains(items[i]))
        if(-z[0]<=maxPrice)visit(j+1,mask+2**i,z)
      }
    }
    visit(0,0,zeros())
    return lists
  })
  const cost=Array(maxPrice+1).fill(0),good=cost.slice(),stable=cost.slice()
  let minRelax=null,strictAtMin=0
  const profiles=[],relaxed=[]
  for(const [k,ls] of groups[0].entries()){
    for(let t=0;t<=maxPrice-k;t++){
      const rs=groups[1][t]
      cost[k+t]+=ls.length*rs.length
      for(const l of ls)for(const r of rs){
        if(l[1]+r[1]<-5904||l[2]+r[2]<=220||l[3]+r[3]<3||
           l[4]+r[4]<=160554||l[5]+r[5]<1346)continue
        const p=l[6]+r[6]
        if(k+t<=15)profiles.push(p)
        good[k+t]++
        const {all,worst,extra,changes}=yearReview(items,p)
        if(worst.slice(1).some((v,j)=>v<limits[j+1]))continue
        const slack=Math.max(0,-worst[0])
        if(slack>maxPrice-15)continue
        stable[slack+15]++
        relaxed.push({slack,mask:p,all,worst,extra,changes,swaps:items.flatMap(([y,s,m],i)=>
          has(p,i)!==Number(m>2)?[[y,s,has(p,i)]]:[])})
        if(!minRelax||slack<minRelax.slack){minRelax={slack,mask:p,all,worst,extra,changes};strictAtMin=0}
        if(slack===minRelax.slack&&worst[3]>0&&worst[5]>0)strictAtMin++
      }
    }
  }
  return {cost,good,stable,relaxed,minRelax,strictAtMin,profiles:profiles.sort((a,b)=>a-b)}
}
// Every stationary deterministic function of the observed five B outcomes,
// and every function of their sum. Choice still enjoys perfect future B.
export function wordReview(items,offers,marginOnly,price=1){
  const groups=new Map()
  const chart=items.map(x=>[...x])
  for(const [i,x] of chart.entries()){
    const row=offers[i]
    if(!row.train||row.year!==x[0]||row.slot!==x[1])throw Error("word pairing")
    const key=marginOnly?row.margin:row.word
    if(!groups.has(key))groups.set(key,{a:zeros(),mask:0})
    x[3]=1+(x[3]-1)*price
    const g=groups.get(key)
    g.a=add(g.a,gains(x))
    g.mask+=2**i
  }
  const keys=[...groups.keys()].sort()
  let cheap=0,viable=0,gain=0,stable=0,free=0,stableFree=0,min=null
  function test(i,mask,amounts){
    if(i<keys.length){
      const g=groups.get(keys[i])
      test(i+1,mask,amounts)
      test(i+1,mask+g.mask,add(amounts,g.a))
      return
    }
    const [p,c,a,b,d,e]=amounts,within=p>=-15&&c>=-5904
    if(within)cheap++
    if(a<220||b<3||d<160554||e<1346)return
    if(within)viable++
    if(a===220||d===160554)return
    free++
    if(within)gain++
    const {all,worst}=yearReview(chart,mask)
    if(worst.slice(2).some((x,j)=>x<limits[j+2]))return
    stableFree++
    if(worst[1]<0)return
    if(worst[0]>=0)stable++
    const slack=Math.max(0,-worst[0])
    if(!min||min.slack>slack)min={slack,mask,all,worst}
  }
  test(0,0,zeros())
  return {marginOnly,price,keys,total:2**keys.length,cheap,viable,gain,stable,free,stableFree,min}
}
