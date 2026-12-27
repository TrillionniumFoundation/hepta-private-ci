import {prepareLocal,minimumLibrary,smallestMachine} from "./feedback_local.mjs"

// Only within-row equality classes and the common reading budget are
// visible to the bit encoders. The outcome columns enter the tests only.
export function visibleBits(inputs) {
  const rows=[]
  for(const [t,p] of inputs.entries())for(const k of Object.keys(p.table).sort()){
    const h=p.action_hash[k],v=p.table[k]
    if(h.length!==9||v.length!==9||!h.every(x=>/^[a-f0-9]{64}$/.test(x)))throw Error("masks")
    const a=h.map(x=>h.indexOf(x))
    for(let q=0;q<9;q++)if(v[q][2]!==v[0][2]||v[q].some((z,j)=>z!==v[a[q]][j]))throw Error("identity")
    if(t<4)rows.push({a,reads:v[0][2],diversity:new Set(a).size})
  }
  if(rows.length!==31)throw Error("periods")
  const encoders=[]
  function add(name,test){
    const values=rows.map(row=>row.a.map((_,q)=>Number(test(row,q))))
    const varying=values.filter(r=>r.some(y=>y!==r[0])).length
    encoders.push({name,values,varying})
  }
  for(const n of [-1,...new Set(rows.map(r=>r.reads).sort((a,b)=>a-b))])
    add("reads-"+n,r=>r.reads>n)
  for(let i=0;i<9;i++)for(let j=i+1;j<9;j++)
    add("pair-"+i+"-"+j,r=>r.a[i]!==r.a[j])
  for(let i=0;i<9;i++)add("reference-"+i,(r,q)=>r.a[q]!==r.a[i])
  for(let i=1;i<=8;i++)add("distinct-"+i,r=>r.diversity>i)
  for(let i=1;i<=8;i++)add("multiplicity-"+i,(r,q)=>r.a.filter(x=>x===r.a[q]).length>i)
  return encoders
}

export function countOnly(inputs){
 const keys=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort(),history=keys.map(()=>"start")
 const rows=[]
 for(const p of inputs)for(let s=0;s<keys.length;s++){
   const a=p.table[keys[s]]
   if(!a)continue
   rows.push({h:history[s],a,s,t:p.index,ref:[0,1,2,3,4,5,6,7,8,...Object.values(p.choice.choices)]})
   history[s]+="."+a[0][2]
 }
 const labels=[...new Set(rows.map(x=>x.h))].sort((x,y)=>rows.filter(r=>r.h===y).length-rows.filter(r=>r.h===x).length)
 const tests=[]
 for(const id of [0,51,50,49,48,47,46,45]){
   const active=rows.filter(v=>v.s+39!==id&&v.t+47!==id)
   for(let j=0;j<13;j++)for(let i=0;i<3;i++){
     const required=[1,0,Math.ceil(active.length/2)][i]
     const groups=labels.map(h=>Array.from({length:9},(_,q)=>active.filter(x=>x.h===h).reduce((a,r)=>{
       const x=r.a[q],y=r.a[r.ref[j]]
       return a+[y[1]-x[1],x[0]-y[0],Number(y[1]>x[1])][i]
     },0)))
     const best=groups.map(v=>Math.max(...v))
     tests.push({limit:best.reduce((a,b)=>a+b,0)-required,
       penalty:groups.map((v,k)=>v.map(x=>best[k]-x))})
   }
 }
 let tried=0,covered=0
 const cost=new Int32Array(tests.length)
 function dfs(i){
   if(i===labels.length)throw Error("feasible")
   outer:for(let q=0;q<9;q++){
     tried++
     for(let j=0;j<tests.length;j++){
       if(cost[j]+tests[j].penalty[i][q]>tests[j].limit){
         covered+=9**(labels.length-1-i)
         continue outer
       }
     }
     for(let j=0;j<tests.length;j++)cost[j]+=tests[j].penalty[i][q]
     dfs(i+1)
     for(let j=0;j<tests.length;j++)cost[j]-=tests[j].penalty[i][q]
   }
 }
 dfs(0)
 if(covered!==9**labels.length)throw Error("coverage")
 return {labels,covered,tried}
}

export function requiredMasks(classes){
  const possibilities=[]
  const flag=[0,1,0,0,1]
  for(let mask=1;mask<512;mask++){
    const chosen=Array.from({length:9},(_,i)=>i).filter(i=>mask&(1<<i))
    const keys=classes.map(sig=>{
      const restricted=chosen.map(q=>sig[q])
      return restricted.map(x=>restricted.indexOf(x)).join("")
    })
    if(keys.some((k,i)=>keys.some((u,j)=>u===k&&flag[i]!==flag[j])))continue
    if(!possibilities.some(v=>(v.mask&mask)===v.mask))possibilities.push({mask,chosen,keys})
  }
  return possibilities
}

// Validation by recomputing each comparison in the original table, independently of pruning.
export function visibleReplay(inputs,rule,flip=-1) {
  const sites=[...new Set(inputs.flatMap(v=>Object.keys(v.table)))].sort()
  let n=0
  const periods=inputs.map((v,t)=>sites.flatMap((s,k)=>v.table[s]?
    [{row:++n,site:39+k,period:t+47,table:v.table[s],hashes:v.action_hash[s],
      baselines:[0,1,2,3,4,5,6,7,8,v.choice.choices.guard,v.choice.choices.gepa,
        v.choice.choices.minimum,v.choice.choices.recent]}]:[]))
  function act(mask) {
    const states=Array(8).fill("1"),prior=Array(8).fill(null),path=Array(38).fill(-1)
    const visited=new Set()
    let padded=0
    for(const rows of periods){
      const active=rows.filter(r=>![r.row,r.site,r.period].includes(mask))
      const chosen=active.map(r=>{
        const h=parseInt(states[r.site-39],2)
        visited.add(h)
        if(!Number.isInteger(rule[h])||rule[h]<-1||rule[h]>=9)throw Error("table")
        if(rule[h]===-1)padded++
        const a=Math.max(0,rule[h])
        path[r.row-1]=a
        return r.table[a]
      })
      for(const [i,r] of active.entries()){
        const h=r.hashes
        const flag=Number(h[0]!==h[5]&&((h[0]===h[8])===(h[5]===h[6])))^Number(flip===r.row)
        states[r.site-39]+=String(flag)
        prior[r.site-39]=chosen[i]
      }
    }
    return {path,visited:[...visited].sort((a,b)=>a-b),padded}
  }
  function rate(mask,path) {
    let bounds=[1e9,1e9,1e9]
    const included=periods.flat().filter(r=>![r.row,r.site,r.period].includes(mask))
    for(let a=0;a<13;a++){
      let losses=0,hits=0,wins=0
      for(const row of included){
        const v=row.table[path[row.row-1]],ref=row.table[row.baselines[a]]
        if(v[2]!==ref[2])throw Error("budget")
        losses+=ref[1]-v[1]
        hits+=v[0]-ref[0]
        if(v[1]<ref[1])wins++
      }
      bounds=[losses-1,hits,wins-Math.ceil(included.length/2)].map((x,i)=>Math.min(bounds[i],x))
    }
    return bounds
  }
  const original=act(0),memo=[]
  for(let mask=0;mask<52;mask++){
    const b=act(mask),fixed=rate(mask,original.path),fresh=rate(mask,b.path)
    const changed=b.path.filter((v,i)=>v!==-1&&original.path[i]!==v).length
    memo.push({mask,fixed,fresh,changed,padded:b.padded})
  }
  const bad=k=>memo.filter(r=>Math.min(...r[k])<0).map(r=>r.mask)
  return {flip,original,fixedFailures:bad("fixed"),rerunFailures:bad("fresh"),memo}
}

// Group by exact equality of previously generated actions, never digest value.
export function studyVisible(inputs){
  const check=x=>{if(!x)throw Error("visible")}
  const solve=prepareLocal(inputs)
  const small=[0,51,50,49,48,47,46,45],all=Array.from({length:52},(_,i)=>i)
  const direct=visibleBits(inputs).map(({name,values,varying})=>{
    let attempts=[]
    for(const ids of varying>1?[[0],[0,51],small,all]:[small,all]){
      const r=solve(values,"both",ids,511,50000)
      attempts.push([ids.length,r.status,r.visited,r.rebuilds])
      if(r.status==="excluded")break
      check(r.status==="witness")
    }
    check(attempts.at(-1)[1]==="excluded")
    return {name,attempts}
  })
  const signatures=inputs.slice(0,4).flatMap(p=>Object.keys(p.table).sort().map(k=>{
    const h=p.action_hash[k]
    return h.map(v=>h.indexOf(v)).join("")
  }))
  const classes=[...new Set(signatures)]
  check(classes.length===5)
  const values=b=>signatures.map(s=>Array(9).fill((b>>classes.indexOf(s))&1))
  const splits=[]
  for(let b=0;b<32;b+=2){
    const v=values(b)
    const first=solve(v,"both",small)
    const last=first.status==="excluded"?first:solve(v,"both",all)
    check(last.status===(b===18?"witness":"excluded"))
    splits.push([b,last.status,first.visited,last.visited])
  }
  const masks=requiredMasks(classes),proposed=values(18)
  check(masks.length===1&&masks[0].mask===353)
  const min=minimumLibrary(inputs,proposed)
  const summaries=[]
  let witness=null
  for(const allowed of min.minimal){
    const hist={}
    const status=solve(proposed,"both",all,allowed,150000,rule=>{
      const m=smallestMachine(rule)
      hist[m.states]=(hist[m.states]||0)+1
      if(!witness||m.states<witness.states)witness=m
    })
    check(status.status==="complete")
    summaries.push({allowed,hist,status})
  }
  check(witness.states===8&&witness.outputs===7&&String(min.minimal)==="351,478")
  function report(rule){
    const b=visibleReplay(inputs,rule)
    check(!b.rerunFailures.length&&!b.fixedFailures.length)
    const flips=[]
    for(let i=1;i<=31;i++){
      const x=visibleReplay(inputs,rule,i)
      flips.push([i,x.fixedFailures.length,x.rerunFailures.length,Number(x.fixedFailures.includes(0))])
    }
    const k=b.original.path.slice(0,31).filter(x=>[0,5,6,8].includes(x)).length
    return {flips,baseMasks:38+4*31-k,full:b.memo[0].fixed,
      minima:["fixed","fresh"].map(k=>[0,1,2].map(j=>Math.min(...b.memo.map(x=>x[k][j])))),
      memo:b.memo.map(x=>[x.mask,...x.fixed,...x.fresh,x.changed])}
  }
  const firstPartial=min.first.rule.slice()
  const labels=new Set()
  const unique=inputs.flatMap(x=>Object.keys(x.table).sort())
  for(let id=0;id<52;id++){
    const h=new Map()
    const keys=[...new Set(unique)].sort()
    let serial=0
    for(const [t,p] of inputs.entries())for(const k of Object.keys(p.table).sort()){
      const i=serial++
      if([i+1,39+keys.indexOf(k),47+t].includes(id))continue
      const cur=h.get(k)??1
      labels.add(cur)
      if(t<4)h.set(k,2*cur+proposed[i][0])
    }
  }
  const compressed=smallestMachine(firstPartial.map((q,i)=>labels.has(i)?q:-1))
  const first=report(min.first.rule),smaller=report(compressed.complete)
  check(JSON.stringify(first.memo)===JSON.stringify(smaller.memo))
  return {direct,classes,splits,masks,min,summaries,countHistory:countOnly(inputs),
    first,compressed,smaller,witness,selected:report(witness.complete)}
}
