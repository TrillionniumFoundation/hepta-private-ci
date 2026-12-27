// Retrospective only. This module reads released future scores and returns no policy.
const N=4096
const check=(ok,name)=>{if(!ok)throw Error(name)}
function constant(a,b,h,o,p,w){
  const score=j=>h[o+j]+w*(a[o+j]+b[o+j])
  let top=p
  for(let j=0;j<25;j++)if(score(j)>score(top))top=j
  return b[o+top]>b[o+p]?top:p
}

function reachable(input,frozen){
 const {a,b,c}=input,{w,acts,swaps}=frozen,H=new Int32Array(25*N),trace=acts.at(-1)
 const results=[]
 for(let g=0;g<4;g++){
  const init=()=>({possible:0,improve:0,harm:0,better:0,worse:0,tied:0,selected:0,net:0,positive:0,negative:0,upper:0,lower:0,fixed:Array(8).fill(0)})
  const rows=[init(),init()]
  const joint={upper:0,pos:0,both:0}
  for(let i=0;i<N;i++){
   const o=i*25
   if(g>=2){
    const pair=[0,1].map(k=>{
      const p=trace[g-2+k][i],s=rows[k],q=c[g],choices=[]
      for(let t=1;t<=8;t++)choices.push(constant(a[g],b[g],H,o,p,t))
      const ref=choices[w[g-1][i]-1],actual=choices[w[g][i]-1],baseline=q[o+ref]
      check(ref===swaps[g-2][2*k][i]&&actual===swaps[g-2][2*k+1][i],"swap")
      const u=choices.map((v,j)=>{const y=q[o+v]-baseline;s.fixed[j]+=y;return y})
      const d=q[o+actual]-baseline
      s.possible+=Number(new Set(choices).size>1)
      s.improve+=Number(Math.max(...u)>0)
      s.harm+=Number(Math.min(...u)<0)
      if(actual!==ref){
        s.selected++
        if(d>0)s.better++
        else if(d<0)s.worse++
        else s.tied++
      }
      s.net+=d;s.positive+=Math.max(d,0);s.negative+=Math.min(d,0)
      s.upper+=Math.max(...u);s.lower+=Math.min(...u)
      return u
    })
    const y=pair[0].map((v,j)=>v+pair[1][j])
    joint.upper+=Math.max(...y)
    joint.pos+=Number(Math.max(...y)>0)
    joint.both+=Number(pair[0].some((v,j)=>v>0&&pair[1][j]>0))
   }
   for(let j=o;j<o+25;j++)H[j]+=a[g][j]+b[g][j]
  }
  if(g>=2)results.push({g:g+1,rows,joint})
 }
 return results
}

// Exact global weight sweep over all nonnegative real current weights.
// Every tied winner must respect the inherited parameter's priority.
function rational(n,d){
  if(d<0){n=-n;d=-d}
  let x=Math.abs(n),y=d
  while(y){const u=x%y;x=y;y=u}
  return [n/x,d/x]
}
function order([a,b],[c,d]){
  const t=a*d-b*c
  check(Number.isSafeInteger(t),"cross product")
  return t
}
function winning(slope,intercept,p,j){
  let lo=[0,1],hi=null,left=true,right=false
  const key=x=>x===p?-1:x
  for(let k=0;k<25;k++)if(j!==k){
    const a=slope[j]-slope[k],b=intercept[k]-intercept[j],allow=key(j)<key(k)
    if(a===0){
      if(b>0||b===0&&!allow)return null
    }else{
      const t=rational(b,a)
      if(a>0){
        const v=order(t,lo)
        if(v>0){lo=t;left=allow}else if(!v)left=left&&allow
      }else{
        const v=hi?order(t,hi):-1
        if(v<0){hi=t;right=allow}else if(!v)right=right&&allow
      }
      if(hi&&(order(lo,hi)>0||!order(lo,hi)&&!(left&&right)))return null
    }
  }
  return {lo,hi,left,right}
}
function sweep(input,frozen,g,k,integer,group=Array.from({length:N},(_,i)=>i)){
  const {a,b,c}=input,trace=frozen.acts.at(-1),events=new Map()
  let intervals=0,singletons=0
  const touch=(at,side,sign,d)=>{
    const key=String(at)
    if(!events.has(key))events.set(key,{at,here:[0,0,0n],after:[0,0,0n]})
    const row=events.get(key)[side]
    row[0]+=sign;row[1]+=sign*d;row[2]+=BigInt(sign)*BigInt(d)**2n
  }
  function view(i){
    const o=25*i,p=trace[g-2+k][i],s=[],h=[]
    for(let j=o;j<o+25;j++){
      s.push(a[g][j]+b[g][j])
      let v=0
      for(let r=0;r<g;r++)v+=a[r][j]+b[r][j]
      h.push(v)
    }
    const old=frozen.swaps[g-2][k*2][i]
    function delta(j){
      const actual=b[g][o+j]>b[g][o+p]?j:p
      return c[g][o+actual]-c[g][o+old]
    }
    return {s,h,p,delta}
  }
  for(const i of group){
    const {s,h,p,delta}=view(i)
    for(let j=0;j<25;j++){
      const piece=winning(s,h,p,j)
      if(!piece)continue
      intervals++
      const {lo,hi,left,right}=piece,d=delta(j)
      touch(lo,left?"here":"after",1,d)
      if(hi){
        if(!order(lo,hi))singletons++
        touch(hi,right?"after":"here",-1,d)
      }
    }
  }
  let count=0,T=0,Q=0n,peak=null,passes=0,regions=0
  const audited=[]
  const all=[...events.values()].sort((x,y)=>order(x.at,y.at))
  for(let i=0;i<all.length;i++){
    const {at,here,after}=all[i]
    for(const e of [here,after]){
      count+=e[0];T+=e[1];Q+=e[2]
      check(count===group.length&&Q>=0n,"complete cover")
      regions++
      const next=all[i+1]?.at
      const sample=e===here?at:next?[at[0]+next[0],at[1]+next[1]]:[at[0]+at[1],at[1]]
      for(let w=1;w<=8;w++){
        const hereWeight=order(at,[w,1])
        if(e===here?!hereWeight:(hereWeight<0&&(!next||order(next,[w,1])>0)))audited.push(T)
      }
      if(!peak||T>peak.T)peak={T,Q:String(Q),sample}
      const n=BigInt(group.length)
      if(BigInt(T)*10000n>n*32n*131072n&&(4n*n+45n)*BigInt(T)**2n>49n*n*Q)passes++
    }
  }
  function brute([num,den]){
    let t=0,q=0n
    for(const i of group){
      const {s,h,p,delta}=view(i)
      let chosen=p
      for(let j=0;j<25;j++){
        const z=(s[j]-s[chosen])*num+(h[j]-h[chosen])*den
        check(Number.isSafeInteger(z),"direct rank")
        if(z>0)chosen=j
      }
      const d=delta(chosen)
      t+=d;q+=BigInt(d)**2n
    }
    return {T:t,Q:String(q)}
  }
  const repeat=brute(peak.sample)
  check(repeat.T===peak.T&&repeat.Q===peak.Q,"direct peak")
  if(integer)check(audited.length===8&&audited.every((x,i)=>integer.fixed[i]===x),"integer points")
  const reset=brute([2,1])
  if(!integer)return {n:group.length,T:peak.T,Q:peak.Q,weight:peak.sample,regions,reset:reset.T}
  const bestBeyondReset=peak.T-reset.T,observedBeyondReset=integer.net-reset.T
  check(bestBeyondReset>=0,"reset feasible")
  return {g:g+1,k,intervals,singletons,regions,peak,passes,reset,bestBeyondReset,observedBeyondReset}
}

function checkTies(){
  // Three competing lines with slopes and intercepts in {-1,0,1}.
  // All their nonnegative equality points are among 0, 1/2, 1 and 2.
  const probes=[[0,1],[1,4],[1,2],[2,3],[1,1],[3,2],[2,1],[3,1]]
  let cases=0,isolated=0
  for(let code=0;code<729;code++)for(let p=0;p<3;p++){
    const s=Array(25).fill(-9),h=s.slice()
    for(let j=0;j<3;j++){
      s[j]=Math.floor(code/3**j)%3-1
      h[j]=Math.floor(code/3**(3+j))%3-1
    }
    const pieces=s.map((_,j)=>winning(s,h,p,j))
    for(const x of pieces)if(x?.hi&&!order(x.lo,x.hi))isolated++
    for(const at of probes){
      const rank=j=>at[0]*s[j]+at[1]*h[j]
      let ref=p
      for(let j=0;j<25;j++)if(rank(j)>rank(ref))ref=j
      const hit=[]
      for(const [j,u] of pieces.entries())if(u){
        const l=order(u.lo,at),r=u.hi?order(u.hi,at):1
        if((l<0||!l&&u.left)&&(r>0||!r&&u.right))hit.push(j)
      }
      check(hit.length===1&&hit[0]===ref,"equality boundary")
      cases++
    }
  }
  check(isolated>0,"singleton coverage")
  return {cases,isolated}
}

export function diagnose(input,frozen){
  const integer=reachable(input,frozen)
  const real=[2,3].flatMap(g=>[0,1].map(k=>sweep(input,frozen,g,k,integer[g-2].rows[k])))
  return {seed:frozen.lock.seed,integer,real}
}

export function validate(){
  return checkTies()
}

function corners({a,b},g,i){
  const offset=25*i
  function high(x,y){
    let energy=0
    for(let t=0;t<g;t++){
      const contrast=z=>a[t][offset+z]-b[t][offset+z]
      const v=contrast(x)-contrast(y)
      energy+=v*v
    }
    check(Number.isSafeInteger(energy),"corner energy")
    return energy>g*45000**2
  }
  return 2*Number(!high(24,0))+Number(!high(20,4))
}

// These are post-hoc bounds, including the simulator-only group identity.
// The two visible groupings use only periods strictly before the tested one.
export function stratified(input,frozen,overall){
  const classes={latent:(g,i)=>i%4,visible:(g,i)=>corners(input,g,i),
    moments:(g,i)=>frozen.w[g][i]}
  return Object.entries(classes).map(([name,label])=>{
    const entries=overall.real.map(global=>{
      const g=global.g-1,k=global.k
      const buckets=new Map()
      let matched=0
      for(let i=0;i<N;i++){
        const h=label(g,i)
        if(h===i%4)matched++
        if(!buckets.has(h))buckets.set(h,[])
        buckets.get(h).push(i)
      }
      const subgroups=[...buckets].sort(([x],[y])=>x-y).map(([category,indices])=>
        ({category,...sweep(input,frozen,g,k,null,indices)}))
      const sum=key=>subgroups.reduce((v,x)=>v+x[key],0)
      check(sum("n")===N&&sum("reset")===global.reset.T&&sum("T")>=global.peak.T,"partition")
      const T=sum("T"),Q=subgroups.reduce((v,x)=>v+BigInt(x.Q),0n)
      return {g:g+1,k,T,Q:String(Q),bestBeyondReset:T-global.reset.T,
        matched:name==="visible"?matched:null,subgroups}
    })
    return {name,entries}
  })
}
