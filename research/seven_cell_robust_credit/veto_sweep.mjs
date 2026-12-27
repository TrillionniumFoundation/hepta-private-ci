// Conditional on frozen A/B, build the entire adopt/hold tree for each
// generator. Never pass C, R or a witness table to this constructor.
const N=4096,Z=12,LIMIT=1<<24
const check=(c,k)=>{if(!c)throw Error(k)}
const penalty=[1,2,5]
const names=["local_change","full_search","fixed_00","fixed_01","fixed_04","fixed_10",
  "fixed_11","fixed_14","fixed_40","fixed_41","fixed_44","maximin","pooled","only_b","tied"]
const origin=["B_parent","both_parent","both_initial","mean_initial"]

function menu(a,b,x,off,p){
  const q=Array(9).fill(p),best=Array(9).fill(0)
  const fixed=[p,p,p,p],record=[0,0,0,0]
  for(let j=0;j<25;j++){
    const A=a[off+j]-a[off+p],B=b[off+j]-b[off+p]
    const val=[Math.min(A,B),A+B,B,j%6===0?A:0]
    for(let s=0;s<4;s++)if(val[s]>record[s]){record[s]=val[s];fixed[s]=j}
    let down=0
    for(let t=0;t<12;t++)down+=Math.max(0,x[12*(off+p)+t]-x[12*(off+j)+t])
    const same=(Math.floor(j/5)-Math.floor(p/5))*(j%5-p%5)>0
    for(let s=0;s<9;s++){
      const y=A-(penalty[same?Math.floor(s/3):s%3]-1)*down
      if(y>best[s]){best[s]=y;q[s]=j}
    }
  }
  const gate=j=>b[off+j]>b[off+p]?j:p
  return {rules:q.map(gate),fixed:fixed.map(gate)}
}

function tree(a,b,raw,i){
  const cache=Array.from({length:4},()=>new Map()),o=i*25
  function build(g,p,state,h,trace){
    if(g===4)return trace
    if(!cache[g].has(p))cache[g].set(p,menu(a[g],b[g],raw[g],o,p))
    const {rules,fixed}=cache[g].get(p)
    let next=state,j
    if(h<2){
      const start=h?4:state
      let w=start
      for(let s=0;s<9;s++){
        if(h===0&&Math.floor(s/3)!==Math.floor(start/3)&&s%3!==start%3)continue
        if(b[g][o+rules[s]]>b[g][o+rules[w]])w=s
      }
      j=rules[w]
      if(!h)next=w
    }else j=h<=10?rules[h-2]:fixed[h-11]
    const keep=build(g+1,p,state,h,trace*25+p)
    if(j===p){check(state===next,"empty edit");return keep}
    const A=a[g][o+j],B=b[g][o+j],U=A-a[g][o+p],V=B-b[g][o+p]
    const X=A-a[g][o+Z],Y=B-b[g][o+Z]
    check(V>0,"B strict")
    const feature=[V,Math.min(U,V),Math.min(X,Y),X+Y]
    check(feature.every(x=>Number.isInteger(x)&&x<LIMIT&&x>-LIMIT),"range")
    return {keep,take:build(g+1,j,next,h,trace*25+j),feature}
  }
  return names.map((_,h)=>build(0,Z,4,h,0))
}

// Four integer lower bounds on observable aggregate gains. Each feature
// has its own one-dimensional family, including both extreme policies.
function pieces(node,lane,low,high,output){
  if(typeof node==="number"){output.push([low,high,node]);return}
  const v=node.feature[lane]
  if(low<=v)pieces(node.take,lane,low,Math.min(v,high),output)
  if(high>v)pieces(node.keep,lane,Math.max(v+1,low),high,output)
}
function route(node,lane,t){
  while(typeof node!=="number")node=node.feature[lane]>=t?node.take:node.keep
  return node
}
function leaves(node){
  return typeof node==="number"?[node]:leaves(node.take).concat(leaves(node.keep))
}

function evaluate(code,i,c,r,b){
  const o=i*25
  let score=0,down=0,moves=0,held=0,initial=0,previous=Z
  for(let g=0;g<4;g++){
    const j=Math.floor(code/25**(3-g))%25
    check(previous===j||b[g][o+j]>b[g][o+previous],"trace B")
    const val=c[g][o+j],worse=val<c[g][o+Z]
    score+=val
    if(j!==previous)moves++
    if(j===Z)initial++
    if(worse){down++;if(j===previous)held++}
    previous=j
  }
  return [score,r[o+previous],down,moves,held,initial]
}

const zero=()=>Array(6).fill(0)
function accumulate(v,a,sign=1){for(let x=0;x<6;x++)v[x]+=sign*a[x]}
function point(t,[C,R,down,moves,held,initial]){return {t,C,R,down,moves,held,initial}}
function family(){
  return {base:zero(),events:new Map(),segments:0}
}
function update(fam,paths,values){
  let prior=null
  for(const [lo,hi,k] of paths){
    const v=values.get(k)
    if(!prior)accumulate(fam.base,v)
    else{
      if(!fam.events.has(lo))fam.events.set(lo,zero())
      const event=fam.events.get(lo)
      accumulate(event,v);accumulate(event,prior,-1)
    }
    prior=v;fam.segments++
  }
}
function sweep(fam,needC,needR,initial){
  const v=fam.base.slice()
  let safe=null,bestC=null,bestR=null,both=null,mean=null,worst=null
  const thresholds=[-LIMIT,...Array.from(fam.events.keys()).sort((x,y)=>x-y)]
  for(const t of thresholds){
    if(t!==-LIMIT)accumulate(v,fam.events.get(t))
    const [C,R,down]=v
    if(!down&&(!safe||safe.C<C))safe=point(t,v)
    if(!bestC||bestC.C<C)bestC=point(t,v)
    if(!bestR||bestR.R<R)bestR=point(t,v)
    if(!worst||worst.down<down)worst=point(t,v)
    if(C>=needC&&(!mean||down<mean.down))mean=point(t,v)
    if(C>=needC&&R>=needR&&(!both||down<both.down))both=point(t,v)
  }
  check(v[0]===initial.C&&v[1]===initial.R&&v[2]===0&&v[3]===0&&v[5]===4*N,"last")
  return {regions:thresholds.length,segments:fam.segments,bestC,bestR,safe,both,mean,worst}
}
export function vetoSweep(data,baseline){
  const {a,b,c,r,raw}=data
  const needC=baseline.upper.C.target,needR=baseline.upper.R.target
  const hold=baseline.arms.find(a=>a.name==="hold")
  const widths=names.map(()=>origin.map(family))
  const reports=names.map(name=>({name,paths:0,safePaths:0,oracleC:0,oracleR:0,forcedHolds:0}))
  let visited=0,boundaries=0
  for(let i=0;i<N;i++){
    const trees=tree(a,b,raw,i)
    for(const [h,root] of trees.entries()){
      const info=reports[h],all=leaves(root),vals=new Map(all.map(u=>[u,evaluate(u,i,c,r,b)]))
      check(all.length===vals.size,"distinct")
      const safe=[...vals.values()].filter(v=>!v[2])
      check(safe.length>0,"initial reachable")
      info.paths+=all.length;info.safePaths+=safe.length
      info.oracleC+=Math.max(...safe.map(v=>v[0]))
      info.oracleR+=Math.max(...safe.map(v=>v[1]))
      if(safe.length===1)info.forcedHolds++
      const seen=new Set()
      for(const [k] of origin.entries()){
        const out=[]
        pieces(root,k,-LIMIT,LIMIT,out)
        let next=-LIMIT
        for(const [lo,hi,u] of out){
          check(next===lo&&hi>=lo&&route(root,k,lo)===u&&route(root,k,hi)===u,"interval")
          boundaries+=2
          seen.add(u)
          next=hi+1
        }
        check(next===LIMIT+1,"coverage")
        update(widths[h][k],out,vals)
      }
      visited+=seen.size
    }
  }
  for(const [h,report] of reports.entries()){
    const ref=baseline.arms.find(v=>v.name===report.name)
    const [C,R,d,moves,held]=widths[h][0].base
    report.ref={C,R,d,moves,held}
    check(C===ref.C&&R===ref.R&&d===ref.declines,"arm "+ref.name)
    const record=[]
    for(const [k,lane] of origin.entries()){
      check(String(widths[h][k].base)===String(widths[h][0].base),"reference")
      record.push({lane,...sweep(widths[h][k],needC,needR,hold)})
    }
    report.sweeps=record
  }
  const v=reports.flatMap(a=>a.sweeps.map(x=>({name:a.name,...x})))
  function pick(metric,field){
    const m=v.slice().sort((a,b)=>b[metric][field]-a[metric][field])[0]
    return {name:m.name,lane:m.lane,...m[metric]}
  }
  const regions=v.reduce((s,x)=>s+x.regions,0)
  return {needC,needR,boundaries,visited,regions,validMeans:v.filter(x=>x.mean).length,
    validBoth:v.filter(x=>x.both).length,topC:pick("bestC","C"),topR:pick("bestR","R"),
    topSafe:pick("safe","C"),reports}
}

// Check reported optima by routing each lineage
// at that fixed threshold without any event aggregation.
export function direct(data,summary){
  const {a,b,raw,c,r}=data
  const todo=[]
  for(const [h,q] of summary.reports.entries())for(const [k,s] of q.sweeps.entries()){
    for(const key of ["bestC","bestR","safe","both","mean","worst"])if(s[key]){
      const expected=s[key],t=expected.t
      todo.push({h,k,key,t,expected,tot:zero()})
    }
  }
  for(let i=0;i<N;i++){
    const roots=tree(a,b,raw,i)
    for(const item of todo){
      const code=route(roots[item.h],item.k,item.t)
      accumulate(item.tot,evaluate(code,i,c,r,b))
    }
  }
  for(const item of todo){
    const got=point(item.t,item.tot)
    for(const k of Object.keys(got))check(got[k]===item.expected[k],"fixed threshold")
  }
  return {points:todo.length,rerouted:todo.length*N}
}

function explore(data,ref,coef,filter,kind){
  const {a,b,c,r}=data,H=new Int32Array(25*N),prev=new Int32Array(N).fill(Z)
  const score=new Int32Array(N),q=[],groups=new Int32Array(4)
  let ret=0,steps=0,down=0,held=0,loss=0,most=0
  for(let g=0;g<4;g++){
    let d=0,s=0,t=0
    for(let i=0;i<N;i++){
      const o=i*25,p=prev[i],A=a[g],B=b[g]
      const k=coef
      function val(j){
        const x=o+j
        return (kind===0?A[x]+B[x]:2*Math.min(A[x]-A[o+p],B[x]-B[o+p]))*k[0]+H[x]*k[1]
      }
      let j=p,high=val(p)
      for(let h=0;h<25;h++){
        if(filter&&B[o+h]<=B[o+p])continue
        const v=val(h)
        if(v>high){high=v;j=h}
      }
      if(B[o+j]<=B[o+p])j=p
      if(j!==p){steps++;t++}
      const y=c[g][o+j],diff=y-c[g][o+Z]
      if(diff<0){
        d++;down++;groups[i%4]++
        loss-=diff;most=Math.max(most,-diff)
        if(j===p)held++
      }
      score[i]+=y;s+=y;prev[i]=j
      for(let h=0;h<25;h++)H[o+h]+=A[o+h]+B[o+h]
      if(g===3)ret+=r[o+j]
    }
    q.push({d,s,t})
  }
  const gates=[]
  for(let h=1;h<ref.stats.length;h++){
    const name=ref.stats[h].name
    const n=BigInt(N)
    let t=0n,q=0n
    for(let i=0;i<N;i++){
      const d=BigInt(score[i]-ref.score[h][i]);t+=d;q+=d*d
    }
    if(t*10000n<=BigInt(N*4*32*131072)||(4n*n+45n)*t*t<=49n*n*q||ret<ref.stats[h].R)
      gates.push(name)
  }
  return {coef,filter,kind,C:score.reduce((s,v)=>s+v,0),R:ret,down,held,loss,most,steps,q,groups:Array.from(groups),
    failed:gates}
}

export function exploreHistory(data,ref){
  const out=[]
  for(const k of [0,1])for(const f of [false,true])
    for(const c of [[1,0],[3,1],[2,1],[1,1],[1,2],[0,1]])out.push(explore(data,ref,c,f,k))
  return out
}
