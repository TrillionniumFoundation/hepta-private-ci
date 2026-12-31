'use strict'
// All arguments are frozen aggregate counts. No dialogue loader is used.
const a=require('node:assert/strict')
const {play}=require('./star_score.cjs')
const {L}=require('./meta_choice.cjs')
const Q=2**32,q=BigInt(Q),pair=f=>[f(0),f(1)]
const eight=f=>Array.from({length:8},(_,i)=>f(i))
const sum=v=>v.reduce((s,x)=>s+x,0),num=t=>sum(t.map(x=>x[0]))
const round=x=>Number(x.toFixed(9)),diff=(r,b)=>r.map((v,i)=>round(v-b[i]))
const rules=['fixed24','fixed8','fixed72','carry']
const plus=(s,f)=>s.map((v,i)=>v.map((x,j)=>x+f[i][j]))
const restrict=(t,fn)=>t.map((x,i)=>fn(i)?x:[0,0,0])
function experts(counts){
  // Independent reconstruction of the child probabilities from the shared parent.
  const parent=L.table(Array.from({length:32},(_,i)=>
    counts[2*i].map((v,h)=>v+counts[2*i+1][h])))
  return [24n,8n,72n,0n].map(m=>counts.map(([n,x,y],i)=>{
    const z=parent[i>>1]
    if(!m)return z
    return pair(h=>Number((m*BigInt(z[h])+q*BigInt(h?y:x))/(m+BigInt(n))))
  }))
}
// Freeze the child sample size. Replace its historical success frequency
// by the corresponding parent's empirical rate, without rounding that rate.
function countOnly(counts,carry){
  return counts.map(([n],i)=>{
    const sib=counts[i^1],m=BigInt(n+sib[0]),size=BigInt(n)
    if(!m)return carry[i]
    const r=pair(h=>(8n*BigInt(carry[i][h])*m+q*size*BigInt(counts[i][h+1]+sib[h+1]))/((8n+size)*m))
    a(r[0]<q&&r[1]>0n&&r[0]>=r[1])
    return r.map(Number)
  })
}
function choose(e,v){return e[0].map((_,i)=>e[v[i>>3]][i])}
function score(T,w,h){
  let log=0,b=0n,mistakes=0
  const bins=Array(10).fill(0n)
  for(const [i,r] of w.entries()){
    const n=r[0],x=r[h+1],p=T[i][h]/Q,z=BigInt(T[i][h])
    a(T[i][0]>=T[i][1]&&z>0n&&z<q&&x<=n&&r[1]>=r[2]&&r[2]>=0)
    log-=x*Math.log(p)+(n-x)*Math.log1p(-p)
    b+=BigInt(x)*(q-z)**2n+BigInt(n-x)*z*z
    mistakes+=p>=0.5?n-x:x
    bins[Number(10n*z/q)]+=z*BigInt(n)-q*BigInt(x)
  }
  const e=bins.reduce((s,v)=>s+(v<0n?-v:v),0n)
  return {b,metrics:[log,Number(b)/Q**2,Number(e)/Q,mistakes]}
}
function advance(w,cost,t){
  return eight(c=>{
    const count=num(t.slice(8*c,8*c+8))
    const dominates=(x,y)=>Number(x[0]<y[0]&&x[1]<y[1])
    return cost[c].map((r,j)=>{
      const votes=count<16?0:sum(cost[c].map(s=>dominates(r,s)-dominates(s,r)))
      return (Math.trunc(w[c][j]*3/4)||0)+votes*2
    })
  })
}
function decide(cost){
  return cost.map(v=>v.reduce((k,x,i)=>x<v[k]?i:k,0))
}
function independent(d,observed,vec){
  let w=eight(()=>rules.map(()=>0)),counts=plus(d.initial,d.feedback)
  const cost=eight(()=>rules.map(()=>0n)),fixed=experts(d.initial)[3],development=[]
  for(const [j,z] of d.windows.entries()){
    const row=observed[j],e=experts(counts),picks=decide(w.map(r=>r.map(x=>-x)))
    a.deepEqual(row.running,counts);a.deepEqual(row.prior,w);a.deepEqual(row.picks,picks)
    const T=choose(e,picks)
    a.deepEqual(row.pred,T)
    const tables={adaptive:T,hold:fixed,...Object.fromEntries(rules.map((k,i)=>[k,e[i]]))}
    for(const [k,u] of Object.entries(tables)){
      for(const [field,r] of [['main',z.all],['unique',z.unique]]){
        a.deepEqual(pair(h=>score(u,r,h).metrics.map(round)),row[field][k])
      }
      if(j===7&&k in vec)a.deepEqual(u,vec[k])
    }
    if(j===7){
      const byContext=decide(cost)
      const global=decide([rules.map((_,j)=>cost.reduce((s,c)=>s+c[j],0n))])[0]
      a.deepEqual(row.next,w)
      return {picks,byContext,global,development,
        tables:{...tables,countOnly8:countOnly(counts,e[3]),globalDev:choose(e,eight(()=>global)),contextDev:choose(e,byContext)}}
    }
    const step=eight(c=>e.map(v=>pair(h=>score(v.slice(8*c,8*c+8),z.all.slice(8*c,8*c+8),h).b)))
    for(let c=0;c<8;c++)for(let k=0;k<4;k++)cost[c][k]+=step[c][k][0]+step[c][k][1]
    w=advance(w,step,z.all)
    a.deepEqual(row.next,w)
    counts=plus(counts,z.all)
    development.push({picks,points:num(z.all),dropped:num(z.all)-num(z.unique),pass:row.gates.adaptive})
  }
  throw Error('eight windows required')
}
// Alter marginal labels with all counts held fixed. Both extreme label
// assignments respect the two-horizon order at every address.
function probes(d,observed){
  let tests=0
  const same=r=>[r.running,r.pred,r.picks,r.prior,...['screen','priority'].map(k=>
    [r.unspent[k].open,r.unspent[k].rows])]
  for(let j=0;j<8;j++)for(const y of [0,1]){
    const copy=JSON.parse(JSON.stringify(d))
    const mutate=t=>t.forEach(r=>{r[1]=r[2]=r[0]*y})
    for(const k of ['all','first','unique','first_unique'])mutate(copy.windows[j][k])
    if(j===7)for(const b of copy.blocks)b.forEach(mutate)
    const out=play(copy,true)
    a.deepEqual(out.slice(0,j),observed.slice(0,j))
    a.deepEqual(same(out[j]),same(observed[j]))
    tests++
  }
  return tests
}

function compare(d,T,U,h){
  const w=d.windows.at(-1).all
  const delta=W=>diff(score(T,W,h).metrics,score(U,W,h).metrics)
  const changes=[0,0,0],inside=eight(()=>[0,0,0])
  for(const [i,a] of w.entries()){
    const t=T[i][h],u=U[i][h]
    const flags=[t!==u,Math.floor(10*t/Q)!==Math.floor(10*u/Q),(t>=Q/2)!==(u>=Q/2)]
    flags.forEach((v,k)=>{if(v){changes[k]+=a[0];inside[i>>3][k]+=a[0]}})
  }
  const overall=delta(w)
  const context=eight(c=>{
    const part=restrict(w,i=>i>>3===c)
    const omit=restrict(w,i=>i>>3!==c)
    return {points:num(part),changes:inside[c],within:delta(part),omit:delta(omit)}
  })
  const blocks=d.blocks.map(b=>delta(b[0]))
  const sensitivity=[0,1,3].map(k=>{
    const vals=blocks.map(x=>x[k]).sort((a,b)=>a-b)
    const win=vals.filter(x=>x<0).length,loss=vals.filter(x=>x>0).length
    let j=0,u=overall[k]
    while(j<vals.length&&u<=0&&vals[j]<0)u-=vals[j++]
    return {win,loss,tie:34-win-loss,dropBest:round(overall[k]-vals[0]),
      toHarm:overall[k]<0&&u>0?j:null}
  })
  return {overall,changes,context,sensitivity}
}
function audit(name,d,archived,vectors,totals){
  const rows=play(d,true),last=rows.at(-1),z=d.windows.at(-1)
  a.deepEqual(rows.map(({pred,running,...r})=>r),archived)
  a.equal(d.blocks.length,34);a.equal(z.hi-z.lo,34*30)
  const sizes=[d.initial,d.feedback,...d.windows.map(w=>w.all)].map(num)
  if(name==='full'){
    a.deepEqual(sizes,totals.events.map(v=>v['Wizard.pick_suggestion']+v['Wizard.utter']))
  }
  const active=[...d.prefix.map(v=>1024-v[1][1]),...d.windows.map(w=>w.hi-w.lo-w.missing[1])]
  const selected=totals.levels.map(v=>name==='full'?sum(Object.values(v)):v.Complete)
  const noReply=selected.map((n,j)=>n-active[j])
  a(noReply.every(x=>x>=0))
  const {tables,...policy}=independent(d,rows,vectors)
  const contrasts={}
  for(const k of ['carry','fixed8','fixed24','fixed72','globalDev','contextDev']){
    contrasts[k]=pair(h=>compare(d,tables.adaptive,tables[k],h))
    if(k in last.blocks)for(let h=0;h<2;h++){
      const l=contrasts[k][h].sensitivity
      for(const [i,v] of last.blocks[k][h].entries()){
        a.deepEqual([l[i].win,l[i].loss,l[i].tie],[v.win,v.loss,v.tie])
      }
    }
  }
  const path=['carry','countOnly8','fixed8','adaptive']
  const decomposition=pair(h=>{
    const steps=path.map(k=>score(tables[k],z.all,h).metrics)
    const transitions=steps.slice(1).map((v,i)=>diff(v,steps[i]))
    for(const [k,v] of contrasts.carry[h].overall.entries())
      a(Math.abs(sum(transitions.map(c=>c[k]))-v)<3e-9)
    const splits=eight(c=>{
      const x=restrict(z.all,i=>(i>>3)===c)
      const A=score(tables.fixed8,x,h),B=score(tables.countOnly8,x,h)
      return diff(A.metrics,B.metrics)
    })
    return {path,transitions,splits}
  })
  a.deepEqual(z.all,z.unique)
  return {sizes,total:sum(sizes),noReply,selected:sum(selected),active:sum(active),activeFiles:active.at(-1),
    tailDuplicates:z.duplicates,probeCount:probes(d,rows),passed:rows.filter(r=>r.gates.adaptive).length,
    ...policy,decomposition,contrasts}
}
function run(){
  const vectors=require('./star_vectors.json'),totals=require('./star_totals.json')
  const report={rules}
  for(const name of ['full','finished']){
    report[name]=audit(name,require('./star_'+name+'.json'),require('./star_'+name+'_results.json'),
      vectors[name],totals)
  }
  return report
}
module.exports=run
if(require.main===module)console.log(JSON.stringify(run()))
