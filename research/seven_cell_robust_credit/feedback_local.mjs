export function orderCells(inputs,mode){
  // Last-period feedback is never queried in this horizon.
  const flags=inputs.slice(0,4).flatMap(p=>Object.keys(p.table).sort().map(key=>
    p.table[key].map(t=>[t[mode?0:1],t[2]])))
  const compare=(x,y)=>x[0]*y[1]-y[0]*x[1]
  const bounds=flags.flat().sort(compare).filter((x,i,l)=>!i||compare(x,l[i-1])!==0)
  if(mode===1)bounds.push([1,0])
  else bounds.unshift([-1,0])
  return bounds.map(bound=>{
    const values=flags.map(z=>z.map(x=>Number((mode?-1:1)*compare(x,bound)>0)))
    const gaps=values.flatMap((a,i)=>a.some(v=>v!==a[0])?[i]:[])
    const common=values.map(a=>a[0])
    const alternatives=Array.from({length:2**gaps.length},(_,k)=>{
      const r=common.slice()
      for(const [i,h] of gaps.entries())r[h]=(k>>i)&1
      return r.join("")
    })
    return {bound,values,gaps,alternatives}
  })
}

// Exact finite search. Each set is a nine-bit domain, one per history.
// The bits are delivered only after selecting the rule. Histories are recomputed
// at a split whenever the admissible feedback can change.
export function prepareLocal(inputs) {
  const keys=Array.from(new Set(inputs.flatMap(v=>Object.keys(v.table)))).sort()
  const data=[]
  for(const v of inputs)for(const [s,key] of keys.entries())if(v.table[key]){
    const table=v.table[key]
    const ref=[0,1,2,3,4,5,6,7,8,...["guard","gepa","minimum","recent"].map(k=>
      v.choice.choices[k])].map(q=>table[q])
    const loss=Math.min(...table.map(x=>x[1])),hits=Math.max(...table.map(x=>x[0]))
    const limits=ref.map(x=>[x[1]-loss,hits-x[0],Number(loss<x[1])])
    const fee=new Int32Array(135)
    for(let q=0;q<9;q++){
      fee[q]=table[q][1]-loss
      fee[9+q]=hits-table[q][0]
      for(let j=0;j<13;j++)fee[18+9*j+q]=limits[j][2]-Number(table[q][1]<ref[j][1])
    }
    data.push({i:data.length,s,t:v.index,fee,limits})
  }
  if(data.length!==38||keys.length!==8)throw Error("panel")
  const panels=Array.from({length:52},(_,id)=>{
    const rows=data.filter(x=>![x.i+1,x.s+39,x.t+47].includes(id))
    const limit=new Int32Array(15)
    limit[0]=limit[1]=1<<29
    for(let j=0;j<13;j++){
      let a=-1,b=0,w=-Math.ceil(rows.length/2)
      for(const r of rows){
        const v=r.limits[j]
        a+=v[0];b+=v[1];w+=v[2]
      }
      limit[0]=Math.min(limit[0],a)
      limit[1]=Math.min(limit[1],b)
      limit[2+j]=w
    }
    return {rows,limit,id}
  })
  const sets=Array.from({length:512},(_,i)=>Array.from({length:9},(_,j)=>j).filter(j=>(i>>j)&1))
  return function solve(values,kind,ids,allowed=511,cap=30000,visitor=null){
    if(!Number.isInteger(allowed)||allowed<=0||allowed>511||!["fixed","both","rerun"].includes(kind))
      throw Error("domain")
    const bits=values.map(v=>v.reduce((a,x,j)=>a+(x<<j),0))
    let solutions=0,visited=0,rebuilds=0,answer=null,unknown=false,splitCount=0
    function build(dom){
      if(answer||unknown)return
      if(++rebuilds>cap){unknown=true;return}
      let split=0,cut=0
      function mapping(rows){
        const hs=new Int8Array(8).fill(1),map=new Int8Array(38)
        for(const r of rows){
          const h=hs[r.s]
          if(!h||h>=32)throw Error("bad history")
          map[r.i]=h
          if(r.t===4)continue
          const y=bits[r.i]&dom[h]
          if(y!==0&&y!==dom[h]){
            // Split on the bit before constructing any later history.
            split=h;cut=y
            return null
          }
          hs[r.s]=h*2+Number(y!==0)
        }
        return map
      }
      const full=mapping(data),tasks=[]
      if(!split)for(const id of ids){
        const p=panels[id]
        if(id===0||kind!=="rerun")tasks.push([p,full])
        if(kind!=="fixed"&&((id>0&&id<39)||id>=47)){
          const changed=mapping(p.rows)
          if(split)break
          if(kind==="rerun"||p.rows.some(r=>changed[r.i]!==full[r.i]))tasks.push([p,changed])
        }else if(id>=39&&id<=46&&kind==="rerun")tasks.push([p,full])
      }
      if(split){
        splitCount++
        const a=dom.slice(),b=dom.slice()
        a[split]=cut
        b[split]^=cut
        build(a);build(b)
        return
      }
      const constraints=[],count=new Int32Array(32)
      for(const [p,map] of tasks){
        const by=Array(32),labels=[]
        for(const r of p.rows){
          const h=map[r.i]
          if(!by[h]){
            by[h]=new Int32Array(135)
            labels.push(h)
          }
          if(visitor)count[h]=Math.max(1,count[h])
          const z=by[h],fee=r.fee
          for(let i=0;i<135;i++)z[i]+=fee[i]
        }
        for(let j=0;j<15;j++){
          const terms=[]
          let allowance=p.limit[j],hi=0
          for(const h of labels){
            const c=by[h],o=j*9
            let lo=c[o],top=lo
            for(let q=1;q<9;q++){
              if(c[o+q]<lo)lo=c[o+q]
              if(c[o+q]>top)top=c[o+q]
            }
            if(lo===top)allowance-=lo
            else{terms.push({h,c,o,best:0});hi+=top}
          }
          if(allowance<0)return
          if(hi>allowance){
            constraints.push({allowance,terms})
            for(const t of terms)count[t.h]++
          }
        }
      }
      function dfs(d){
        if(answer||unknown)return
        if(++visited>cap){unknown=true;return}
        let again=true
        while(again){
          again=false
          for(let j=0;j<constraints.length;j++){
            const row=constraints[j],terms=row.terms
            let rem=row.allowance
            for(let k=0;k<terms.length;k++){
              const x=terms[k],a=sets[d[x.h]],v=x.c
              let best=v[x.o+a[0]]
              for(let t=1;t<a.length;t++)best=Math.min(best,v[x.o+a[t]])
              x.best=best
              rem-=best
              if(rem<0)return
            }
            for(let k=0;k<terms.length;k++){
              const x=terms[k],h=x.h,old=d[h]
              if((old&(old-1))===0)continue
              const a=sets[old],max=x.best+rem
              let keep=0
              for(let t=0;t<a.length;t++)if(x.c[x.o+a[t]]<=max)keep|=1<<a[t]
              if(keep!==old){d[h]=keep;again=true}
            }
          }
        }
        let label=0,score=0
        for(let h=1;h<32;h++){
          const n=sets[d[h]].length
          if(n>1&&count[h]/n>score){score=count[h]/n;label=h}
        }
        if(!label){
          if(visitor){
            const rule=Array.from(d,(v,i)=>count[i]?sets[v][0]:-1)
            solutions++
            visitor(rule)
          }else answer=Array.from(d,v=>sets[v][0])
          return
        }
        for(const q of sets[d[label]]){
          const child=d.slice()
          child[label]=1<<q
          dfs(child)
          if(answer||unknown)return
        }
      }
      dfs(dom)
    }
    build(new Uint16Array(32).fill(allowed))
    if(visitor)return {status:unknown?"unknown":"complete",visited,rebuilds,splitCount,solutions}
    return {status:answer?"witness":unknown?"unknown":"excluded",visited,rebuilds,splitCount,answer}
  }
}

// Validation by recomputing each comparison in the original table, independently of pruning.
export function localTest(inputs,mode,rule,bound) {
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
        const a=chosen[i],y=a[mode===1?0:1]*bound[1]-bound[0]*a[2]
        const flag=+(mode===1?y<0:y>0)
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

export function studyLocal(inputs,mode,begin,end) {
  const solve=prepareLocal(inputs)
  const intervals=orderCells(inputs,mode)
  const full=[0],all=Array.from({length:52},(_,i)=>i)
  const sample=[0,51,50,49,48,47,46,45]
  return intervals.slice(begin,end).map(({bound,values,gaps},u)=>{
    const counts=[0,0,0],cases=[]
    function attempt(kind,ids){
      const r=solve(values,kind,ids,511,10000)
      counts[0]+=r.visited;counts[1]+=r.rebuilds;counts[2]+=r.splitCount
      cases.push(r.status)
      if(r.answer){
        const z=localTest(inputs,mode,r.answer,bound)
        if(z.fixedFailures.some(v=>ids.includes(v))||(kind==="both"&&z.rerunFailures.some(v=>ids.includes(v))))
          throw Error("direct execution")
        if(z.fixedFailures.length===0&&z.rerunFailures.length===0)return {all:true,answer:r.answer}
      }
      return r
    }
    let result={},steps=[["fixed",full],["fixed",sample],["fixed",all],["both",sample],["both",all]]
    for(let i=0;i<steps.length;i++){
      const r=attempt(...steps[i])
      if(r.all){result={level:3,answer:r.answer};break}
      if(r.status==="excluded"){result={level:i===0?0:i<=2?1:2};break}
      if(r.status==="unknown"){result={level:-1};break}
      if(i===4)throw Error("mismatch")
    }
    return {id:begin+u,bound,gaps:gaps.length,counts,cases,...result}
  })
}

export function minimumLibrary(inputs,values){
  const solve=prepareLocal(inputs)
  const probes=[0,51,50,49,48,47,46,45]
  const all=Array.from({length:52},(_,i)=>i)
  const pop=n=>n.toString(2).split("1").length-1
  let attempts=0,failed=0,nodes=0
  const good=[],minimal=[]
  let first=null
  for(let size=1;size<=9;size++)for(let allowed=1;allowed<=511;allowed++){
    if(pop(allowed)!==size)continue
    if(minimal.some(s=>(s&allowed)===s)){good.push(allowed);continue}
    let last=null
    attempts++
    for(const ids of [probes,all]){
      last=solve(values,"both",ids,allowed)
      nodes+=last.visited
      if(last.status==="unknown")throw Error("incomplete")
      if(last.status==="excluded")break
    }
    if(last.status==="excluded"){failed++;continue}
    if(!first)first={allowed,rule:last.answer}
    good.push(allowed)
    minimal.push(allowed)
  }
  if(good.length+failed!==511)throw Error("coverage")
  return {attempts,failed,nodes,feasible:good.length,minimal,first}
}

// Enumerate state identifications of a partially labelled history tree.
// State names follow first use. The first feasible bound is exact.
export function smallestMachine(rule) {
  const seen=[]
  for(let i=1;i<32;i++)if(rule[i]>=0){
    if(i>1&&rule[i>>1]<0)throw Error("not prefix closed")
    seen.push(i)
  }
  const outputs=new Set(seen.map(i=>rule[i])).size
  let visited=0
  for(let cap=outputs;cap<=seen.length;cap++){
    const table=[],label=Array(32).fill(-1)
    let answer=null
    function dfs(j){
      visited++
      if(j===seen.length){
        answer=table.map(row=>row.map(v=>v<0?0:v))
        return
      }
      const h=seen[j],a=rule[h],parent=label[h>>1],slot=1+(h&1)
      const fixed=parent<0?-1:table[parent][slot]
      if(fixed>=0){
        if(table[fixed][0]!==a)return
        label[h]=fixed
        dfs(j+1)
        label[h]=-1
        return
      }
      for(let s=0;s<=table.length&&s<cap;s++){
        const fresh=s===table.length
        if(!fresh&&table[s][0]!==a)continue
        if(fresh)table.push([a,-1,-1])
        if(parent>=0)table[parent][slot]=s
        label[h]=s
        dfs(j+1)
        if(answer)return
        if(fresh)table.pop()
        if(parent>=0)table[parent][slot]=-1
        label[h]=-1
      }
    }
    dfs(0)
    if(answer){
      const complete=Array(32).fill(-1),state=Array(32).fill(0)
      for(let h=1;h<32;h++){
        if(h!==1)state[h]=answer[state[h>>1]][1+(h&1)]
        complete[h]=answer[state[h]][0]
        if(rule[h]>=0&&rule[h]!==complete[h])throw Error("transitions")
      }
      return {outputs,states:answer.length,table:answer,complete,visited}
    }
  }
  throw Error("missing tree implementation")
}

// Direct, forward-only, integer replay. This code has no access to the
// solver's partial assignments or branch-and-bound constraints.
export function measureLocal(inputs) {
  const sites=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort()
  const rows=[]
  for(const [p,v] of inputs.entries()){
    const ids=Array.from({length:9},(_,i)=>i).concat(["minimum","recent","gepa","guard"].map(k=>v.choice.choices[k]))
    for(const [s,key] of sites.entries())if(v.table[key]){
      const a=v.table[key]
      rows.push({i:rows.length,s,p,a,refs:ids.map(j=>a[j])})
    }
  }
  const tests=Array.from({length:52},(_,i)=>{
    const list=rows.filter(r=>![r.i+1,r.s+39,r.p+47].includes(i))
    let cost=Infinity,hits=0
    for(let j=0;j<13;j++){
      cost=Math.min(cost,list.reduce((s,r)=>s+r.refs[j][1],0))
      hits=Math.max(hits,list.reduce((s,r)=>s+r.refs[j][0],0))
    }
    return {list,cost,hits}
  })
  const cmp=(x,y)=>x[0]*y[1]-x[1]*y[0]
  return function verify(rule,bound){
    let lower=[-1,0],upper=[1,0],moved=0
    const actual=new Int8Array(38),wins=new Int8Array(13)
    const margin=[1e9,1e9,1e9],seen=new Set()
    let full=null
    for(let u=0;u<52;u++){
      const {list,cost,hits}=tests[u]
      let changed=false
      for(let k=0;k<(u?2:1);k++){
        const h=new Int32Array(8).fill(1)
        let c=0,g=0
        wins.fill(0)
        for(let l=0;l<list.length;l++){
          const r=list[l],s=r.s,i=r.i
          let q=actual[i]
          if(k||!u){
            seen.add(h[s])
            q=rule[h[s]]
            if(!(q>=0&&q<9))throw Error("unassigned")
            if(!u)actual[i]=q
            if(q!==actual[i])changed=true
            if(r.p<4){
              const x=r.a[q]
              const ratio=[x[1],x[2]]
              const bit=Number(cmp(ratio,bound)>0)
              if(bit&&cmp(ratio,upper)<0)upper=ratio
              if(!bit&&cmp(ratio,lower)>0)lower=ratio
              h[s]=2*h[s]+bit
            }
          }
          const x=r.a[q]
          c+=x[1];g+=x[0]
          for(let j=0;j<13;j++)if(x[1]<r.refs[j][1])wins[j]++
        }
        const check=[cost-c-1,g-hits,Math.min(...wins)-Math.ceil(list.length/2)]
        if(!u)full=check
        for(let j=0;j<3;j++){
          if(check[j]<0)throw Error("replay")
          if(check[j]<margin[j])margin[j]=check[j]
        }
      }
      if(changed)moved++
    }
    return {full,margin,lower,upper,moved,reachable:seen.size}
  }
}

export function census(inputs,entries) {
  const inspect=measureLocal(inputs),result=[],machines=new Map()
  for(const {id,bound,rules,search} of entries){
    const records=new Set(),hist={},examples={},ranges={},only={}
    let visits=0
    if(rules.length!==search.solutions||search.status!=="complete")throw Error("incomplete")
    for(const rule of rules){
      const key=rule.map(x=>x<0?"-":x).join("")
      if(records.has(key))throw Error("duplicate")
      records.add(key)
      if(!machines.has(key))machines.set(key,smallestMachine(rule))
      const a=machines.get(key)
      const obs=inspect(rule,bound)
      if(obs.reachable!==rule.filter(x=>x>=0).length)throw Error("coverage")
      visits+=a.visited
      const type=a.outputs+"-"+a.states
      const interval=[obs.lower.join("/"),obs.upper.join("/")].join("..")
      ranges[interval]=1+(ranges[interval]||0)
      hist[type]=1+(hist[type]||0)
      const mask=rule.reduce((s,x)=>x<0?s:s|(1<<x),0)
      only[mask]=1+(only[mask]||0)
      const score=[obs.margin[0],obs.margin[1],obs.full[0],obs.full[1]]
      const prev=examples[type]?.score
      if(!prev||score.some((v,i)=>v>prev[i]&&score.slice(0,i).every((x,j)=>x===prev[j])))
        examples[type]={rule,table:a.table,obs,score}
    }
    const pairs=Object.keys(hist).map(t=>t.split("-").map(Number))
    const pareto=Object.fromEntries(Object.entries(examples).filter(([type])=>{
      const [u,v]=type.split("-").map(Number)
      return !pairs.some(([i,j])=>i<=u&&j<=v&&(i<u||j<v))
    }))
    result.push({id,bound,search,visits,hist,ranges,only,pareto})
  }
  return {distinctPartialTables:machines.size,results:result}
}

export function reproduceLocal(inputs){
  const trials=[0,1].map(m=>studyLocal(inputs,m,0,orderCells(inputs,m).length))
  const solve=prepareLocal(inputs),all=Array.from({length:52},(_,i)=>i)
  if(trials.flat().some(row=>row.level<0)||trials[1].some(row=>row.level===3))
    throw Error("unexpected coverage")
  const bounds=orderCells(inputs,0)
  const entries=trials[0].filter(r=>r.level===3).map(({id,bound})=>{
    const rules=[]
    const search=solve(bounds[id].values,"both",all,511,2000000,q=>rules.push(q))
    return {id,bound,rules,search}
  })
  const capacity=minimumLibrary(inputs,bounds[122].values)
  const summary=census(inputs,entries)
  return {trials,output:{summary,capacity}}
}
