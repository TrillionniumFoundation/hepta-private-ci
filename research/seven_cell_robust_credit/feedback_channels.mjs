// Independent finite solver for action-independent observations. Charge a
// candidate only for the extra masks and comparisons in a stated schedule.
export function setupSignals(inputs,bits=0) {
  const sites=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort(),data=[]
  const order=[0,1,2,3,4,5,6,7,8],choices=Array.from({length:512},(_,v)=>order.filter(q=>v&(1<<q)))
  for(const [t,p] of inputs.entries())for(const [s,key] of sites.entries()){
    const a=p.table[key],digests=p.action_hash[key]
    if(!a)continue
    const ref=order.concat(["guard","gepa","minimum","recent"].map(k=>p.choice.choices[k])).map(q=>a[q])
    const pattern=digests.map(h=>digests.indexOf(h)).join("")
    const short=digests[0]===digests[5]
    data.push({a,t,s,ref,pattern,short,i:data.length+1})
  }
  const full=data.filter(r=>r.t<4).map(r=>r.pattern)
  const alphabet=[...new Set(full)]
  function solve(signals,tests,allowed=511,price=[0,1],schedule=4,budget=40000){
    const [n,d]=price
    if(allowed<1||allowed>511||!(n>=0&&n<=4096&&d>=1&&d<=1024)||!Number.isInteger(n)||!Number.isInteger(d))
      throw Error("domain")
    const labels=new Map(),keys=[],constraints=[]
    function intern(name){
      if(!labels.has(name)){labels.set(name,keys.length);keys.push(name)}
      return labels.get(name)
    }
    const costs=data.map(row=>{
      const extra=row.short?[0,5]:schedule===4?[0,5,6,8]:[0,5,6]
      const comparisons=row.short?1:schedule===4?3:2
      return order.map(q=>row.a[q][1]*d+(row.t===4?0:n*(bits+comparisons+extra.length-Number(extra.includes(q)))))
    })
    for(const [mask,fresh,flip] of tests){
      const hs=sites.map(()=>"s"),bounds=new Int32Array(15),by=new Map()
      bounds[0]=d;bounds[1]=0
      const cost=new Int32Array(13),hits=new Int32Array(13)
      let size=0
      for(const row of data){
        const {s,a,t,ref,i}=row
        const omit=mask===i||mask===39+s||mask===47+t
        if(omit&&fresh)continue
        const label=hs[s]
        if(t<4)hs[s]+=String(i===flip?1-signals[i-1]:signals[i-1])
        if(omit)continue
        size++
        const h=intern(label)
        if(!by.has(h))by.set(h,new Int32Array(135))
        const score=by.get(h)
        for(const q of order){
          score[q]-=costs[i-1][q]
          score[9+q]+=a[q][0]
        }
        for(let j=0;j<13;j++){
          const v=ref[j][1]*d
          cost[j]+=v
          hits[j]+=ref[j][0]
          const start=18+9*j
          for(const q of order)score[start+q]+=Number(costs[i-1][q]<v)
        }
      }
      bounds[0]-=Math.min(...cost)
      bounds[1]+=Math.max(...hits)
      bounds.fill(Math.ceil(size/2),2)
      for(let c=0;c<15;c++){
        const terms=[]
        let need=bounds[c],lower=0
        for(const [h,arr] of by){
          const v=arr.subarray(c*9,c*9+9)
          const floor=Math.min(...v)
          if(floor===Math.max(...v))need-=floor
          else{terms.push({h,v,best:0});lower+=floor}
        }
        if(lower<need)constraints.push({terms,need})
      }
    }
    const weight=keys.map(()=>0)
    for(const test of constraints)for(const t of test.terms)weight[t.h]++
    let visited=0,answer=null
    function seek(dom){
      if(++visited>budget)throw Error("unresolved")
      let dirty=true
      while(dirty){
        dirty=false
        for(let j=0;j<constraints.length;j++){
          const {terms,need}=constraints[j]
          let gap=-need
          for(let k=0;k<terms.length;k++){
            const t=terms[k],options=choices[dom[t.h]]
            let top=t.v[options[0]]
            for(let i=1;i<options.length;i++)top=Math.max(top,t.v[options[i]])
            t.best=top
            gap+=top
          }
          if(gap<0)return
          for(let k=0;k<terms.length;k++){
            const t=terms[k],bitset=dom[t.h]
            if((bitset&(bitset-1))===0)continue
            let next=0
            const options=choices[bitset],threshold=t.best-gap
            for(let i=0;i<options.length;i++)if(t.v[options[i]]>=threshold)next|=1<<options[i]
            if(!next)throw Error("empty support")
            if(next!==bitset){dom[t.h]=next;dirty=true}
          }
        }
      }
      let h=-1,score=-1
      for(let i=0;i<keys.length;i++){
        const count=choices[dom[i]].length
        if(count>1&&weight[i]/count>score){h=i;score=weight[i]/count}
      }
      if(h<0){answer=Object.fromEntries(keys.map((k,i)=>[k,choices[dom[i]][0]]));return}
      for(const q of choices[dom[h]]){
        const copy=dom.slice()
        copy[h]=1<<q
        seek(copy)
        if(answer)return
      }
    }
    seek(new Uint16Array(keys.length).fill(allowed))
    return {visited,histories:keys.length,answer}
  }
  return {alphabet,full,solve}
}

function schedule(ids){return ids.flatMap(id=>id===0||id>=39&&id<=46?[[id,0,0]]:[[id,0,0],[id,1,0]])}
const allIds=Array.from({length:52},(_,i)=>i),smallIds=[0,51,50,49,48,47,46,45,40]
function project(model,word){return model.full.map(x=>Number(word[model.alphabet.indexOf(x)]))}
function attempt(model,str,allowed=511,price=[0,1],mode=4){
  const values=project(model,str)
  const a=model.solve(values,schedule(smallIds),allowed,price,mode)
  if(!a.answer)return {small:a.visited,large:0,rule:null}
  const b=model.solve(values,schedule(allIds),allowed,price,mode)
  return {small:a.visited,large:b.visited,rule:b.answer}
}

// Direct replay uses equality of the indicated masks, with no access to
// research class numbers when constructing the 2-, 3-, or 5-symbol signal.
export function scoreChannel(inputs,word,policy,observations=schedule(allIds),bits=0){
  const sites=[...new Set(inputs.flatMap(x=>Object.keys(x.table)))].sort(),rows=[]
  for(const [p,v] of inputs.entries())for(const [i,k] of sites.entries())if(v.table[k]){
    const h=v.action_hash[k],a=h[0]===h[5],b=h[0]===h[8],c=h[5]===h[6]
    const signal=word==="01001"?Number(!a&&b===c):word==="01133"?(a?0:c?3:1):
      word==="01234"?(a?0:1+Number(b)+2*Number(c)):-1
    if(signal<0)throw Error("channel")
    const mask=a?[0,5]:word==="01133"?[0,5,6]:[0,5,6,8]
    rows.push({p,i,id:rows.length+1,a:v.table[k],signal,mask,
      refs:[0,1,2,3,4,5,6,7,8,...["guard","gepa","minimum","recent"].map(j=>v.choice.choices[j])]})
  }
  const margin=[Infinity,Infinity,Infinity]
  let weak=[1,0],strict=[1,0],weakAt=null,strictAt=null,total=null
  const cmp=(x,y)=>x[0]*y[1]-y[0]*x[1]
  const cases=[]
  for(const [drop,refresh,flip] of observations){
    const h=sites.map(()=>"s")
    let masks=0,compares=0,reads=0,transmitted=0
    const pay=[]
    for(const r of rows){
      const omit=[r.id,r.i+39,r.p+47].includes(drop)
      if(omit&&refresh)continue
      const q=policy[h[r.i]]
      if(r.p<4)h[r.i]+=String(r.id===flip?1-r.signal:r.signal)
      if(omit)continue
      if(!Number.isInteger(q)||q<0||q>8)throw Error("policy")
      const m=r.p===4?1:new Set([q,...r.mask]).size,c=r.p===4?0:r.mask.length-1
      if(r.p!==4)transmitted+=bits
      masks+=m;compares+=c;reads+=r.a[q][2]
      pay.push({out:r.a[q],base:r.refs.map(x=>r.a[x]),work:m-1+c+(r.p===4?0:bits)})
    }
    const status=[Infinity,Infinity,Infinity],half=Math.ceil(pay.length/2)
    for(let j=0;j<13;j++){
      let gain=0,delta=0
      const wins=[]
      for(const a of pay){
        const d=a.base[j][1]-a.out[1]
        gain+=d;delta+=a.out[0]-a.base[j][0]
        if(d>0)wins.push([d,a.work])
      }
      const diff=[gain-1,delta,wins.length-half]
      for(let k=0;k<3;k++)status[k]=Math.min(status[k],diff[k])
      const l=[gain-1,masks-pay.length+compares+transmitted]
      if(cmp(l,weak)<0){weak=l;weakAt=[drop,refresh,flip,j]}
      if(wins.length>=half){
        const w=wins.sort((a,b)=>cmp(b,a))[half-1]
        if(cmp(w,strict)<0){strict=w;strictAt=[drop,refresh,flip,j]}
      }
    }
    for(let k=0;k<3;k++)margin[k]=Math.min(margin[k],status[k])
    if(drop===0)total={masks,compares,reads,status,...(bits?{transmitted}:{})}
    cases.push([drop,refresh,flip,...status])
  }
  return {total,margin,weak,weakAt,strict,strictAt,cases}
}

// Every upper endpoint is an integer gain divided by a positive work
// count of at most 31*(7+bits). Test the endpoint or a rational immediately above it.
export function priceLimit(model,inputs,word,allowed=511,bits=0){
  const trace=[]
  let best=null,price=[0,1]
  for(let i=0;i<120;i++){
    const z=attempt(model,word,allowed,price,word==="01133"?3:4)
    trace.push([price[0],price[1],z.small,z.large,Number(!!z.rule)])
    if(!z.rule)return {best,trace}
    const report=scoreChannel(inputs,word,z.rule,undefined,bits)
    const {weak,strict,margin}=report
    const cmp=(x,y)=>x[0]*y[1]-x[1]*y[0]
    if(Math.min(...margin)<0||cmp(weak,price)<0||cmp(strict,price)<=0)throw Error("score mismatch")
    const inclusive=cmp(weak,strict)<0
    const limit=inclusive?weak:strict
    if(limit[1]<1||limit[1]>(31*(7+bits)))throw Error("unbounded")
    const {cases,...metrics}=report
    best={limit,inclusive,rule:z.rule,metrics}
    const [a,b]=limit
    if(inclusive){
      let next=[1,0]
      for(let d=1;d<=(31*(7+bits));d++){
        const candidate=[Math.floor(a*d/b)+1,d]
        if(cmp(candidate,next)<0)next=candidate
      }
      price=[a+next[0],b+next[1]]
    }else price=limit
  }
  throw Error("no conclusion")
}

// Enumerate state identifications of a partially labelled history tree.
// State names follow first use. The first feasible bound is exact.
export function compressChannel(rule,word) {
  const symbols=[...new Set(word)].sort(),width=symbols.length
  const seen=Object.keys(rule).sort((a,b)=>a.length-b.length||(a<b?-1:a>b?1:0))
  if(seen[0]!=="s"||seen.some(h=>h.length>1&&!Object.hasOwn(rule,h.slice(0,-1))))throw Error("prefix")
  const outputs=new Set(seen.map(i=>rule[i])).size
  let visited=0
  for(let cap=outputs;cap<=seen.length;cap++){
    const table=[],label={}
    let answer=null
    function dfs(j){
      visited++
      if(j===seen.length){
        answer=table.map(row=>row.map(v=>v<0?0:v))
        return
      }
      const h=seen[j],a=rule[h],parent=h==="s"?-1:label[h.slice(0,-1)],slot=h==="s"?0:1+symbols.indexOf(h.at(-1))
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
        if(fresh)table.push([a,...Array(width).fill(-1)])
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
      const state={s:0},used=new Set()
      for(const h of seen){
        if(h!=="s"){
          const parent=state[h.slice(0,-1)],v=symbols.indexOf(h.at(-1))
          used.add(parent+"-"+v)
          state[h]=answer[parent][v+1]
        }
        if(answer[state[h]][0]!==rule[h])throw Error("transitions")
      }
      return {outputs,states:answer.length,table:answer,symbols,used:used.size,visited}
    }
  }
  throw Error("missing tree implementation")
}

export function findMinimalFlip(inputs){
  const model=setupSignals(inputs)
  const word="01001",signals=project(model,word)
  const cases=[51,50,48,47].map(i=>[i,1,0]).concat([[49,1,11]])
  const proofs=[]
  for(const drop of [-1,0,1,2,3,4]){
    const tests=cases.filter((_,i)=>i!==drop)
    const r=model.solve(signals,tests)
    if(drop===-1){
      if(r.answer)throw Error("unexpected policy")
      proofs.push({drop,visited:r.visited})
    }else{
      if(!r.answer)throw Error("unexpected exclusion")
      // A policy defined for a subset can have unassigned histories when
      // replayed on the omitted case. Fill these with zero for the check.
      const table={...r.answer}
      for(let h=1;h<32;h++){
        const k="s"+h.toString(2).slice(1)
        if(!(k in table))table[k]=0
      }
      const metrics=scoreChannel(inputs,word,table,cases).cases
      if(metrics.some((x,i)=>(i===drop)!==(Math.min(...x.slice(3))<0)))throw Error("nonminimal")
      proofs.push({drop,visited:r.visited,rule:table,metrics})
    }
  }
  return {cases,proofs}
}
export function signatures(input){
  const model=setupSignals(input),minimal={}
  for(let mask=1;mask<512;mask++){
    const chosen=Array.from({length:9},(_,j)=>j).filter(i=>mask&(1<<i))
    const obs=model.alphabet.map(v=>{
      const sub=chosen.map(j=>v[j])
      return sub.map(x=>sub.indexOf(x)).join("")
    })
    const word=obs.map(x=>obs.indexOf(x)).join("")
    if(!minimal[word])minimal[word]=[]
    if(!minimal[word].some(x=>x.every(q=>chosen.includes(q))))minimal[word].push(chosen)
  }
  const tests={}
  for(const word of Object.keys(minimal)){
    const trial=attempt(model,word)
    const list=[]
    if(trial.rule){
      const x=scoreChannel(input,word,trial.rule)
      if(Math.min(...x.margin)<0)throw Error("full")
      for(let j=0;j<9;j++){
        const a=attempt(model,word,511^(1<<j))
        if(a.rule){
          const score=scoreChannel(input,word,a.rule)
          if(Math.min(...score.margin)<0||Object.values(a.rule).includes(j))throw Error("subset")
        }
        list.push({omitted:j,...a})
      }
    }
    tests[word]={trial,list}
  }
  return {classes:model.alphabet,minimal,tests}
}

export function validateLimits(inputs,studies){
  const report=[]
  for(const [label,arms] of Object.entries(studies))for(const [word,trial] of Object.entries(arms)){
    const bits=label==="communication"?Math.ceil(Math.log2(new Set(word).size)):0
    const selected=trial.best
    if(!selected||selected.inclusive)throw Error("expected open endpoint")
    const found=scoreChannel(inputs,word,selected.rule,undefined,bits)
    const {cases,...metrics}=found
    if(Math.min(...found.margin)<0||JSON.stringify(metrics)!==JSON.stringify(selected.metrics))
      throw Error("replay")
    const [n,d]=selected.limit
    if(n*found.strict[1]!==d*found.strict[0]||n*found.weak[1]>d*found.weak[0])throw Error("limit")
    const model=setupSignals(inputs,bits)
    const upper=attempt(model,word,511,[n,d],word==="01133"?3:4)
    if(upper.rule)throw Error("upper")
    const machine=compressChannel(selected.rule,word)
    if(JSON.stringify(machine)!==JSON.stringify(trial.machine))throw Error("compression")
    report.push([label,word,n,d,upper.small,upper.large])
  }
  return report
}
