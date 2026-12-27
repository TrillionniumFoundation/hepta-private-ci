// Over the five observed periods, a binary history of length j has a unique
// integer label starting with a sentinel 1. Sites with the same label share a rule.
export function treeSearch(inputs,mode,goal,limit=3000000,rootAction=null) {
  function check(x){if(!x)throw Error("feedback history")}
  check(["pair","fixed","last"].includes(goal)&&[0,1,2].includes(mode))
  const sites=Array.from(new Set(inputs.flatMap(t=>Object.keys(t.table)))).sort()
  let records=[],groups=[],last=Array(8).fill(-1)
  for(let t=0;t<5;t++){
    let period=[]
    const p=inputs[t],ref=[0,1,2,3,4,5,6,7,8,...["guard","gepa","minimum","recent"].map(k=>p.choice.choices[k])]
    for(const [s,key] of sites.entries()){
      if(!p.table[key])continue
      const table=p.table[key]
      const j=records.length
      check(table.length===9&&table.every(x=>x[2]===table[0][2]&&x[2]>0))
      const c=Math.min(...table.map(x=>x[1])),h=Math.max(...table.map(x=>x[0]))
      const best=[c,h,...ref.map(a=>Number(c<table[a][1]))]
      const penalty=table.map(v=>[v[1]-c,h-v[0],...ref.map((a,i)=>best[i+2]-Number(v[1]<table[a][1]))])
      records.push({s,t,prior:last[s],table,best,penalty,ref:ref.map(a=>table[a])})
      period.push(j)
      last[s]=j
    }
    groups.push(period)
  }
  const all=records.map((v,i)=>i),whole=all.filter(i=>records[i].t!==4)
  check(all.length===38&&whole.length===31&&sites.length===8)
  const panels=goal==="last"?[whole]:[whole,all]
  if(goal==="fixed"){
    for(let i=0;i<4;i++)panels.push(all.filter(j=>records[j].t!==i))
    for(let i=0;i<8;i++)panels.push(all.filter(j=>records[j].s!==i))
    for(let i=0;i<38;i++)panels.push(all.filter(j=>j!==i))
  }
  const n=15*panels.length,capacity=new Int32Array(n)
  const rowCosts=records.map(r=>r.penalty.map(()=>new Int32Array(n)))
  for(const [p,items] of panels.entries()){
    let base=15*p
    capacity[base]=capacity[base+1]=1<<30
    for(let k=0;k<13;k++){
      let loss=-1,hits=0,wins=-Math.ceil(items.length/2)
      for(const i of items){
        const row=records[i]
        loss+=row.ref[k][1]-row.best[0]
        hits+=row.best[1]-row.ref[k][0]
        wins+=row.best[k+2]
      }
      capacity[base]=Math.min(capacity[base],loss)
      capacity[base+1]=Math.min(capacity[base+1],hits)
      capacity[base+2+k]=wins
    }
    for(const i of items)for(let q=0;q<9;q++)rowCosts[i][q].set(records[i].penalty[q],base)
  }
  check(capacity.every(x=>x>=0))
  const state=Array.from({length:5},()=>new Int32Array(8).fill(1))
  const mapping=new Int8Array(32).fill(-1)
  if(rootAction!==null)mapping[1]=rootAction
  const chosen=new Int8Array(38).fill(-1)
  const history=new Int32Array(38)
  const remaining=Array.from({length:39},()=>new Int32Array(n))
  remaining[0].set(capacity)
  const visits=Array(5).fill(0),passes=Array(5).fill(0)
  let witness=null,budget=0,stop=false
  const maxT=goal==="last"?3:4
  const masks=Array.from({length:5},()=>new Map())
  function period(t) {
    visits[t]++
    let list=groups[t]
    const block=state[t]
    let sequence=0
    for(let i=0;i<list.length;i++) {
      let j=list[i]
      history[j]=block[records[j].s]
      sequence=sequence*32+history[j]
    }
    let order=masks[t].get(sequence)
    if(!order) {
      const sizes=new Map()
      for(const j of list)sizes.set(history[j],1+(sizes.get(history[j])||0))
      order=list.slice().sort((i,j)=>sizes.get(history[j])-sizes.get(history[i])||history[i]-history[j]||i-j)
      if(masks[t].size<10000)masks[t].set(sequence,order)
    }
    assign(t,order,0,list[0])
  }
  function assign(t,order,j,index){
    if(witness||stop)return
    if(j===order.length){
      passes[t]++
      if(t===maxT){
        witness={rules:[...mapping],choices:[...chosen],history:[...history]}
        return
      }
      const dest=state[t+1],list=groups[t]
      dest.set(state[t])
      const cmp=(i,h)=>{
        const a=records[i].table[chosen[i]],b=records[h].table[chosen[h]],p=mode===1?0:1
        return a[p]*b[2]-b[p]*a[2]
      }
      const median=mode===2?null:list.slice().sort(cmp)[(list.length-1)>>1]
      for(const i of list) {
        const y=mode===2?records[i].prior:median
        const bit=Number(y>=0&&(mode===1?cmp(i,y)<0:cmp(i,y)>0))
        dest[records[i].s]=2*history[i]+bit
      }
      period(t+1)
      return
    }
    const row=order[j],h=history[row],fixed=mapping[h]
    const current=remaining[index],next=remaining[index+1]
    outer:for(let q=fixed<0?0:fixed;q<(fixed<0?9:fixed+1);q++){
      if(++budget>limit){stop=true;return}
      const diff=rowCosts[row][q]
      for(let col=0;col<n;col++){
        const slack=current[col]-diff[col]
        if(slack<0)continue outer
        next[col]=slack
      }
      mapping[h]=q
      chosen[row]=q
      assign(t,order,j+1,index+1)
      mapping[h]=fixed
      if(witness||stop)return
    }
  }
  period(0)
  return {mode,goal,rootAction,visits,passes,budget,witness,status:witness?"witness":stop?"incomplete":"infeasible"}
}

// Validation by recomputing each comparison in the original table, independently of pruning.
export function inspectPolicy(inputs,mode,rule) {
  const sites=[...new Set(inputs.flatMap(v=>Object.keys(v.table)))].sort()
  let n=0
  const periods=inputs.map((v,t)=>sites.flatMap((s,k)=>v.table[s]?
    [{row:++n,site:39+k,period:t+47,table:v.table[s],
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
      const diff=(x,y)=>x[mode===1?0:1]*y[2]-y[mode===1?0:1]*x[2]
      for(const [i,r] of active.entries()){
        let flag=0,smaller=0,greater=0
        if(mode===2){
          flag=+(prior[r.site-39]!==null&&diff(chosen[i],prior[r.site-39])>0)
        }else{
          for(const other of chosen){
            const d=diff(other,chosen[i])
            smaller+=d<0?1:0
            greater+=d>0?1:0
          }
          flag=+(mode===0?smaller>=Math.ceil(active.length/2):greater>Math.floor(active.length/2))
        }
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
  return {mode,original,fixedFailures:bad("fixed"),rerunFailures:bad("fresh"),memo}
}

// Outer bound independent of the machine size. It allows an unobservable
// oracle to act separately on every row with unresolved feedback history.
export function constrain(inputs,mode,kind="rerun",subset=null,fix=[],cap=100000) {
  if(![0,1,2].includes(mode))throw Error("mode")
  const sites=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort()
  const data=[]
  for(const v of inputs){
    for(let s=0;s<sites.length;s++){
      const table=v.table[sites[s]]
      if(!table)continue
      const refs=[0,1,2,3,4,5,6,7,8,...["guard","gepa","minimum","recent"].map(k=>v.choice.choices[k])]
      data.push({i:data.length,s,t:v.index,table,baseline:refs.map(q=>table[q])})
    }
  }
  function live(mask){
    return data.filter(x=>![x.i+1,39+x.s,47+x.t].includes(mask))
  }
  function history(mask){
    const hs=Array(8).fill(1),old=Array(8).fill(null),key=new Int8Array(38)
    for(let t=0;t<5;t++){
      const rows=live(mask).filter(x=>x.t===t)
      const menu=rows.map(x=>hs[x.s]&&fix[hs[x.s]]>=0?[x.table[fix[hs[x.s]]]]:x.table)
      const compare=(a,b)=>mode===1?a[0]*b[2]<b[0]*a[2]:a[1]*b[2]>b[1]*a[2]
      for(const [j,x] of rows.entries()){
        const s=x.s
        key[x.i]=hs[s]
        if(!hs[s])continue
        let lo=1,hi=0
        for(const a of menu[j]){
          if(mode===2){
            if(!old[s])lo=0
            else for(const b of old[s]){
              if(compare(a,b))hi=1
              else lo=0
            }
          }else{
            let minimum=0,maximum=0
            for(let k=0;k<menu.length;k++)if(j!==k){
              let all=1,any=0
              for(const b of menu[k]){
                if(compare(a,b))any=1
                else all=0
              }
              minimum+=all
              maximum+=any
            }
            const threshold=mode===1?Math.floor(rows.length/2)+1:Math.ceil(rows.length/2)
            if(minimum<threshold)lo=0
            if(maximum>=threshold)hi=1
          }
        }
        if(lo>hi)throw Error("empty")
        hs[s]=lo===hi?2*hs[s]+lo:0
        old[s]=menu[j]
      }
    }
    return key
  }
  const full=history(0)
  const constraints=[],labels=new Set()
  let groups=0,free=0,known=0
  for(const mask of subset||Array.from({length:52},(_,j)=>j)){
    const versions=mask===0||kind==="fixed"?[full]:kind==="both"?[full,history(mask)]:[history(mask)]
    for(const mapping of versions){
      const active=live(mask)
      const limits=[Infinity,Infinity,...Array(13).fill(-Math.ceil(active.length/2))]
      const penalty=new Map()
      let bestCost=0,bestHits=0
      for(const row of active){
        const c=Math.min(...row.table.map(a=>a[1])),h=Math.max(...row.table.map(a=>a[0]))
        bestCost+=c;bestHits+=h
        for(let j=0;j<13;j++) limits[j+2]+=+(c<row.baseline[j][1])
        const p=mapping[row.i]
        if(!p){free++;continue}
        known++
        labels.add(p)
        if(!penalty.has(p))penalty.set(p,Array.from({length:15},()=>new Int32Array(9)))
        const arr=penalty.get(p)
        for(const [a,v] of row.table.entries()){
          arr[0][a]+=v[1]-c
          arr[1][a]+=h-v[0]
          for(let j=0;j<13;j++)arr[j+2][a]+=+(c<row.baseline[j][1]&&v[1]>=row.baseline[j][1])
        }
      }
      for(let k=0;k<13;k++){
        limits[0]=Math.min(limits[0],active.reduce((u,r)=>u+r.baseline[k][1],0)-1-bestCost)
        limits[1]=Math.min(limits[1],bestHits-active.reduce((u,r)=>u+r.baseline[k][0],0))
      }
      groups++
      for(let j=0;j<15;j++){
        const terms=[]
        let max=0
        for(const [key,table] of penalty){
          const v=table[j]
          if(v.some(x=>x)){terms.push([key,v]);max+=Math.max(...v)}
        }
        if(max>limits[j])constraints.push({limit:limits[j],terms,mask,j})
      }
    }
  }
  const initial=Array.from({length:32},(_,h)=>fix[h]>=0?[fix[h]]:[0,1,2,3,4,5,6,7,8])
  const priority=new Int32Array(32)
  for(const row of constraints)for(const [h,v] of row.terms)priority[h]++
  const trace={}
  let visited=0,stopped=false,answer=null
  function dfs(domain){
    if(++visited>cap){stopped=true;return}
    let change=true
    while(change){
      change=false
      for(const row of constraints){
        let excess=row.limit
        for(const col of row.terms){
          const [key,v]=col
          let best=Infinity
          for(const q of domain[key])best=Math.min(best,v[q])
          col[2]=best
          excess-=best
        }
        if(excess<0){
          const id=row.mask+"-"+row.j
          trace[id]=(trace[id]||0)+1
          return
        }
        for(const [key,v,best] of row.terms){
          const a=domain[key]
          if(a.length===1)continue
          const ok=a.filter(q=>v[q]<=excess+best)
          if(ok.length!==a.length){domain[key]=ok;change=true}
        }
      }
    }
    let variable=0,score=0
    for(const h of labels)if(domain[h].length>1){
      const value=priority[h]/domain[h].length
      if(value>score){variable=h;score=value}
    }
    if(!variable){answer=domain.map(v=>v[0]);return}
    for(const v of domain[variable]){
      const child=domain.slice()
      child[variable]=[v]
      dfs(child)
      if(stopped||answer)return
    }
  }
  dfs(initial)
  return {mode,kind,known,free,groups,variables:labels.size,visited,cuts:constraints.length,trace,
          status:stopped?"unknown":answer?"relaxed":"excluded",answer}
}

// Independent upper bound. Use exact extreme peer order statistics, then
// maximize raw totals over the common rule variables. A negative result is
// conclusive even when the extremizers in different tests disagree.
export function certify(inputs,mode,panels,condition=-1,cap=30000) {
  const keys=Array.from(new Set(inputs.flatMap(p=>Object.keys(p.table)))).sort()
  const rules=[8,7,6,5,4,3,2,1,0],macros=["recent","minimum","gepa","guard"]
  const full=new Set(),tests=[]
  const counts=[]
  const order=(a,b)=>a[mode===1?0:1]*b[2]-b[mode===1?0:1]*a[2]
  for(const drop of panels){
    const states=keys.map(()=>"1"),old=keys.map(()=>null)
    const live=[]
    let serial=0
    for(const p of inputs) {
      let batch=[]
      for(const [k,name] of keys.entries()){
        const table=p.table[name]
        if(!table)continue
        if([++serial,k+39,p.index+47].includes(drop))continue
        const label=states[k]===null?0:parseInt(states[k],2)
        const menu=(label===4&&condition>=0?[table[condition]]:table.slice()).sort(order)
        const ref=rules.concat(macros.map(x=>p.choice.choices[x])).map(x=>table[x])
        batch.push({table,label,menu,k,ref})
        if(label)full.add(label)
      }
      for(const row of batch) {
        const {k,menu,label}=row
        live.push(row)
        if(!label)continue
        // monotonicity in own observation and reverse monotonicity in peers
        const extreme=which=>{
          const x=menu.at(which?0:-1)
          let threshold
          if(mode===2){
            if(!old[k])return 0
            threshold=old[k].at(which?-1:0)
          }else{
            const values=batch.map(z=>z===row?x:z.menu.at(which?-1:0)).sort(order)
            threshold=values[Math.floor((values.length-1)/2)]
          }
          const d=order(x,threshold)
          return Number(mode===1?d<0:d>0)
        }
        const a=extreme(false),b=extreme(true)
        states[k]=a===b?states[k]+a:null
        old[k]=menu
      }
    }
    counts.push([drop,live.length,live.filter(r=>!r.label).length])
    const qualities=[(v,w)=>w[1]-v[1],(v,w)=>v[0]-w[0],(v,w)=>+(v[1]<w[1])]
    for(let i=0;i<3;i++){
      const required=[1,0,Math.ceil(live.length/2)][i]
      const map=new Map()
      for(let j=0;j<13;j++){
        const scores={}
        let need=required
        for(const {label,table,ref} of live){
          const pay=table.map(x=>qualities[i](x,ref[j]))
          if(!label){need-=Math.max(...pay);continue}
          if(!scores[label])scores[label]=Array(9).fill(0)
          for(const q of rules)scores[label][q]+=pay[q]
        }
        const terms=[]
        for(const [h,v] of Object.entries(scores)){
          need-=v[0]
          if(v.some(x=>x!==v[0]))terms.push([+h,v.map(x=>x-v[0])])
        }
        const s=JSON.stringify(terms)
        if(!map.has(s)||need>map.get(s).need)map.set(s,{terms,need})
      }
      tests.push(...map.values())
    }
  }
  let calls=0,hypothesis=null
  const popularity=Array(32).fill(0)
  for(const {terms} of tests)for(const [h,v] of terms)popularity[h]+=1
  const search=sets=>{
    if(++calls>cap)throw Error("unresolved")
    for(;;){
      let changed=false
      for(let t=tests.length-1;t>=0;t--){
        const {terms,need}=tests[t]
        const maxima=terms.map(([h,v])=>Math.max(...sets[h].map(a=>v[a])))
        const margin=maxima.reduce((s,x)=>s+x,-need)
        if(margin<0)return
        for(let z=terms.length-1;z>=0;z--){
          const [h,v]=terms[z]
          const next=sets[h].filter(a=>maxima[z]-v[a]<=margin)
          if(next.length!==sets[h].length){changed=true;sets[h]=next}
        }
      }
      if(!changed)break
    }
    const choices=[...full].filter(h=>sets[h].length>1)
    if(!choices.length){hypothesis=sets.map(x=>x[0]);return}
    choices.sort((a,b)=>sets[a].length-sets[b].length||popularity[b]-popularity[a]||b-a)
    const h=choices[0]
    for(const a of sets[h]){
      const child=sets.slice()
      child[h]=[a]
      search(child)
      if(hypothesis)return
    }
  }
  search(Array.from({length:32},(_,i)=>i===4&&condition>=0?[condition]:rules))
  return {condition,counts,tests:tests.length,calls,hypothesis}
}

// Reproduce the certificates and test proper subsets with actual forward execution.
export function historyReview(inputs) {
  const check=(x,m)=>{if(!x)throw Error(m)}
  const list=[{"m":0,"panels":[51,49,48,46,45],"examples":[{"drop":51,"rule":[0,3,8,5,7,2,0,5,1,1,2,0,4,4,4,4,1,0,0,0,2,0,0,0,0,0,0,4,0,0,0,2]},{"drop":49,"rule":[0,3,8,8,5,2,5,4,1,1,2,0,0,0,0,4,7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4]},{"drop":48,"rule":[0,3,8,8,5,2,5,0,1,2,2,0,0,4,4,4,7,0,0,0,0,0,0,0,0,0,0,4,0,0,0,4]},{"drop":46,"rule":[0,3,8,0,5,2,5,4,1,2,2,0,0,4,0,4,1,0,0,0,2,0,0,0,0,0,0,4,0,0,0,2]},{"drop":45,"rule":[0,3,6,8,5,1,0,4,1,2,2,0,0,0,8,4,7,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4]}]},{"m":1,"panels":[47,48,51],"examples":[{"drop":47,"rule":[0,0,8,3,1,4,3,2,2,1,3,7,7,2,4,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]},{"drop":48,"rule":[0,0,4,5,7,0,3,4,1,1,0,7,2,2,0,5,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]},{"drop":51,"rule":[0,0,4,5,7,7,2,5,1,1,4,0,1,0,4,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]}]},{"m":2,"panels":[0],"examples":[]}]
  const periodRule=[-1,3,8,0,5,2,2,4,1,2,2,4,2,4,0,4,0,1,-1,-1,-1,-1,-1,-1,-1,-1,-1,0,0,-1,-1,2]
  const sites=[...new Set(inputs.flatMap(p=>Object.keys(p.table)))].sort()
  check(sites.length===8&&inputs.length===5,"shape")
  let reads=0
  for(const [t,p] of inputs.entries()){
    check(p.index===t&&Object.keys(p.table).length===[8,7,8,8,7][t],"period")
    for(const table of Object.values(p.table)){
      check(table.length===9&&table.every(v=>v.length===3&&v.every(n=>
        Number.isInteger(n)&&n>=0&&n<=1000000)&&v[2]===table[0][2]&&v[2]>0),"scale")
      reads+=table[0][2]
    }
  }
  check(reads===12694,"read count")
  const modes=list.map(({m,panels,examples})=>{
    const pair=treeSearch(inputs,m,"pair"),fixed=treeSearch(inputs,m,"fixed")
    const reruns=[]
    for(const result of [pair,fixed]){
      check(result.status===(m===2?"infeasible":"witness"),"first layer")
      if(!result.witness)continue
      const b=inspectPolicy(inputs,m,result.witness.rules)
      check(String(b.original.path)===String(result.witness.choices)&&!b.original.padded,"choices")
      check(!b.fixedFailures.some(i=>[0,51].includes(i)),"pair")
      if(result.goal==="fixed"){
        check(!b.fixedFailures.length&&b.rerunFailures.length>0,"fixed deletion")
        reruns.push({visited:b.original.visited,failures:b.rerunFailures,
          unchangedTableFailures:b.memo.filter(x=>!x.padded&&b.rerunFailures.includes(x.mask))})
      }
    }
    const proofs=[]
    for(const q of m===0?[0,1,2,3,4,5,6,7,8]:[-1]){
      const fixedAction=Array(32).fill(-1)
      fixedAction[4]=q
      const lower=constrain(inputs,m,"rerun",panels,fixedAction)
      const upper=certify(inputs,m,panels,q)
      check(lower.status==="excluded"&&!upper.hypothesis,"unproved")
      check(upper.counts.reduce((n,r)=>n+r[2],0)===lower.free,"history")
      proofs.push({ruleAt4:q,lower,upper})
    }
    const witnesses=examples.map(({drop,rule})=>{
      const b=inspectPolicy(inputs,m,rule)
      const slacks=b.memo.filter(x=>panels.includes(x.mask)).map(x=>[x.mask,...x.fresh])
      check(panels.includes(drop)&&slacks.every(([i,...s])=>(i===drop)===(Math.min(...s)<0)),"subset")
      return {drop,rule,slacks}
    })
    check(m===2||panels.every(x=>witnesses.some(y=>y.drop===x)),"coverage")
    return {mode:m,panels,pair,fixed,reruns,proofs,witnesses}
  })
  const period=inspectPolicy(inputs,0,periodRule)
  const include=[0,47,48,49,50,51]
  check(!period.rerunFailures.some(v=>include.includes(v))&&period.memo.every(x=>
    !include.includes(x.mask)||!x.padded),"period exclusions")
  return {reads,modes,periodRule,periodOnly:period.memo.filter(x=>include.includes(x.mask)),
    periodFailureCounts:[period.fixedFailures.length,period.rerunFailures.length]}
}
