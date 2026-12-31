"use strict"
// Retrospective cost/latency accounting. Input is published aggregates only.
function utility(L,ops,old,dev,recent,tables,first){
  function check(x,m){if(!x)throw Error(m)}
  function eq(a,b,m){check(JSON.stringify(a)===JSON.stringify(b),m)}
  const sum=a=>a.reduce((x,y)=>x+y,0)
  const names=["reset","half","carry"],digits=(v,w)=>{
    const before=L.vector(v)
    return L.vector(w).filter((a,i)=>a!==before[i]).length
  }
  const cut=x=>Number(x.toFixed(10))
  const axes=["nll","brier","miss","ece"]
  const signed=(x,y,f)=>x[f]-y[f]
  const keys=Object.keys(old).sort()
  eq(keys,Object.keys(tables).sort(),"scope");check(keys.length===5,"sources")
  const rounds={old:[],recent:[],continuous:[]}
  const clocks=[],switched=[]
  for(let k of keys){
    const base=tables[k].initial,initial=L.table(base),a=old[k].outcomes,b=tables[k].windows
    const start=first.domains[k].by
    const full=a.map(z=>z.actual).concat(b.map(t=>t.full))
    const distinct=a.map(z=>z.unique).concat(b.map(t=>t.distinct))
    const root=dev[k].root.concat(recent[k].modes.root)
    for(const [part,lo,hi] of [["old",0,3],["recent",3,6],["continuous",0,6]]){
      let state=names.map(()=>base),halfOnce=base,carryOnce=base
      for(let j=lo;j<hi;j++){
        const z=full[j],sub=distinct[j],feed=j?full[j-1]:start
        const score=v=>[z,sub].map(y=>L.measure(L.table(v),y))
        const anchor=score(base)
        const ledger={}
        function record(name,scores,w=0,undo=0,prep=0,tested=0){
          for(let f=0;f<2;f++)for(let h=0;h<2;h++){
            const {n,yes}=scores[f][h],r=anchor[f][h]
            check(n===r.n&&yes===r.yes,"paired")
          }
          ledger[name]={scores,w,undo,prep,tested}
        }
        record("anchor",anchor)
        for(let i=0;i<3;i++){
          const name=names[i],p=state[i],q=L.merge(p,feed,i),c=digits(p,q)
          const now=score(q),later=score(p)
          record(name,now,c)
          record(name+"Delay",later,j>lo?rounds[part].at(-1).ledger[name].w:0,0,c)
          if(j<3){
            const frozen=a[j].arms[name]
            eq(c,frozen.changed,"digit count")
            eq(now,[frozen.after,frozen.afterNew],"old forecast")
            eq(later,[frozen.before,frozen.beforeNew],"old parent")
          }
          if(j===lo&&i===1)halfOnce=q
          if(j===lo&&i===2)carryOnce=q
          const quality=now.every((panel,index)=>ops.wins(panel,later[index])&&ops.wins(panel,anchor[index]))
          const kept=ops.keep(L.measure(L.table(q),base),L.measure(initial,base))
          ledger[name].gate=[quality,kept,quality&&kept]
          if(j<3)eq(quality&&kept,a[j].arms[name].commit,"old gate")
          state[i]=q
        }
        record("once",score(halfOnce),j===lo?digits(base,halfOnce):0)
        record("onceCarry",score(carryOnce),j===lo?digits(base,carryOnce):0)
        if(part!=="continuous"){
          const t=root[j]
          eq([t.a.anchor,t.b.anchor],anchor,"root anchor")
          eq(t.from,2048+512*j,"root offset")
          record("root",[t.a.after,t.b.after],t.decision.changes,0,0,t.decision.tested)
          record("rootDelay",[t.a.current,t.b.current],j>lo?root[j-1].decision.changes:0,0,t.decision.changes,t.decision.tested)
          if(part==="recent"){
            const idx=j-3,f=b[idx],r=recent[k].modes.rollback[idx]
            eq(L.merge(f.train,f.valid,2),feed,"preceding feedback")
            for(const [mode,entry] of [["rollback",r],["root",t]]){
              const P=f[mode],{rate,mask,changes}=entry.decision
              const child=L.merge(P,f.train,rate).map((v,i)=>mask&(1<<(i>>2))?v:P[i])
              eq(digits(P,child),changes,"selected edits")
              eq(score(P),[entry.a.current,entry.b.current],"parent scores")
              eq(score(child),[entry.a.after,entry.b.after],"selected scores")
              const good=[entry.a,entry.b].every(s=>ops.wins(s.after,s.current)&&ops.wins(s.after,s.anchor))
              eq(good&&entry.retention,entry.pass,"gate")
              if(idx<2)eq(b[idx+1][mode],mode==="root"||entry.pass?child:P,"successor")
              if(mode==="rollback")clocks.push({p:L.table(P),q:L.table(child),z})
            }
            const {changes,tested}=r.decision,used=[r.a.after,r.b.after],parent=[r.a.current,r.b.current]
            const last=idx?recent[k].modes.rollback[idx-1]:null
            record("live",used,changes,r.pass?0:changes,0,tested)
            record("shadow",parent,last?.pass?last.decision.changes:0,0,changes,tested)
            // Explicitly invalid: test outcomes decide which model "already" served them.
            record("hindsight",r.pass?used:parent,r.pass?changes:0,0,changes,tested)
            const dif=f=>cut(.5*sum(r.a.current.map((e,h)=>e.n*signed(e,r.a.after[h],f))))
            switched.push({source:k,from:r.from,n:r.a.current[0].n,proposal:changes,pass:r.pass,
              nll:dif("nll"),brier:dif("brier"),miss:sum(r.a.after.map((v,h)=>v.miss-r.a.current[h].miss))})
          }
        }
        rounds[part].push({source:k,j,ledger})
      }
    }
  }
  function summary(rows,f){
    const strategies=Object.keys(rows[0].ledger)
    const ref=rows.map(r=>r.ledger.anchor.scores[f])
    const n=sum(ref.map(s=>s[0].n))
    const sources=keys.map(k=>rows.filter(r=>r.source===k).length)
    check(sources.every(x=>x===rows.length/5),"full denominator")
    const stats={}
    for(const key of strategies){
      const s=rows.map(r=>r.ledger[key])
      const w=sum(s.map(r=>r.w)),undo=sum(s.map(r=>r.undo)),prepared=sum(s.map(r=>r.prep))
      const search=sum(s.map(r=>r.tested)),steps=s.filter(r=>r.w>0).length
      const z={write:w,undo,prepared,search,steps}
      if(s[0].gate)z.jointGate=[0,1,2].map(i=>s.filter(e=>e.gate[i]).length)
      for(let field of axes){
        const factor=r=>field==="miss"?1:r.n
        const total=[0,1].map(h=>sum(s.map(r=>factor(r.scores[f][h])*r.scores[f][h][field])))
        const mean=total.map(t=>field==="miss"?t:cut(t/n))
        const gains=s.map((r,i)=>.5*sum(ref[i].map((b,h)=>factor(b)*signed(b,r.scores[f][h],field))))
        const gain=sum(gains)
        if(field==="miss"){z.miss={count:mean,extra:cut(-2*gain)};continue}
        if(field==="ece"){z.ece={windowMean:mean};continue}
        z[field]={mean,gain:cut(gain)}
        if(field==="nll"||field==="brier"){
          const loss=gains.filter(x=>x<0)
          const perSource=keys.map(k=>sum(gains.filter((_,i)=>rows[i].source===k)))
          z[field].losingWindows=loss.length
          z[field].losingSources=perSource.filter(x=>x<0).length
          z[field].worst= cut(Math.min(...gains))
          z[field].perSource=perSource.map(cut)
          z[field].unitLimit=w+undo?cut(gain/(w+undo)):null
        }
      }
      stats[key]=z
    }
    // Affine gain envelope as c >= 0 varies. Proposal-search overhead
    // is optimistically zero. Omit the retrospective hindsight policy.
    function frontier(field,scratch){
      const lines=Object.keys(stats).filter(k=>k!=="hindsight").map(k=>{
        const v=stats[k]
        return {k,w:v.write+v.undo+(scratch?v.prepared:0),g:v[field].gain}
      })
      const hull=[]
      for(const a of lines){
        let lo=0,hi=Infinity
        for(const b of lines){
          if(a.w===b.w){if(a.g<b.g)hi=-1;continue}
          const c=(a.g-b.g)/(a.w-b.w)
          if(a.w>b.w)hi=Math.min(c,hi)
          else lo=Math.max(c,lo)
        }
        if(lo<=hi)hull.push({policy:a.k,lo:cut(lo),hi:Number.isFinite(hi)?cut(hi):null})
      }
      return hull.sort((a,b)=>a.lo-b.lo)
    }
    return {n,windows:rows.length,stats,
      active:{nll:frontier("nll",false),brier:frontier("brier",false)},
      withPreparation:{nll:frontier("nll",true),brier:frontier("brier",true)}}
  }
  const reports={}
  for(const [k,v] of Object.entries(rounds))reports[k]={all:summary(v,0),distinct:summary(v,1)}
  eq([reports.old.all.n,reports.old.distinct.n,reports.recent.all.n,reports.recent.distinct.n],
    [60115,60101,61946,59507],"position totals")
  function delay(field){
    const N=reports.recent.all.n
    const start=reports.recent.all.stats.live[field].gain
    const end=reports.recent.all.stats.shadow[field].gain
    const records=clocks.map(({p,q,z})=>{
      const a=[]
      function loss(u,y){return field==="brier"?(u-y)**2:y?-Math.log(u):-Math.log1p(-u)}
      for(let i=0;i<32;i++)for(const [u,v,n] of [[0,0,z[i][0]-z[i][1]],[1,0,z[i][1]-z[i][2]],[1,1,z[i][2]]]){
        if(!n)continue
        const delta=.5*sum([u,v].map((y,h)=>loss(p[i][h]/2**32,y)-loss(q[i][h]/2**32,y)))
        a.push([delta,n])
      }
      return a.sort((x,y)=>x[0]-y[0])
    })
    // d is a common event delay inside each window. Label order is unavailable.
    // Independent permutations of positions are an outer bound for feasible order.
    const last=Math.max(...records.map(a=>sum(a.map(r=>r[1]))))
    const lower=Array(last+1).fill(0),upper=lower.slice(),mean=lower.slice()
    for(const a of records){
      const n=sum(a.map(r=>r[1])),v=sum(a.map(r=>r[0]*r[1]))
      const inc=a.flatMap(([delta,k])=>Array(k).fill(delta))
      let l=0,u=0
      for(let d=0;d<=last;d++){
        lower[d]+=l;upper[d]+=u;mean[d]+=v*Math.min(d/n,1)
        if(d<n){l+=inc[d];u+=inc[n-d-1]}
      }
    }
    check(Math.abs((start-end)-mean[last])<2e-7,"clock reconciliation")
    const point=d=>({d,lo:cut(start-upper[d]),random:cut(start-mean[d]),hi:cut(start-lower[d])})
    const trace=[...new Set([0,1,8,64,256,512,1024,2048,3072,4096,last])].map(point)
    const firstVsShadow=upper.findIndex(x=>start-x<=end+2e-7)
    const firstVsAnchor=upper.findIndex(x=>start-x<=2e-7)
    let worst=upper.indexOf(Math.max(...upper))
    const edges=[firstVsShadow-1,firstVsShadow,firstVsAnchor-1,firstVsAnchor].map(point)
    const A=reports.recent.all.stats.live,B=reports.recent.all.stats.shadow
    const cross=(start-end)/(A.write+A.undo-B.write)
    return {trace,firstVsShadow,firstVsAnchor,edges,worst:point(worst),liveVsShadowUnit:cut(cross)}
  }
  const current=reports.recent.all.stats
  check(switched.filter(x=>x.pass).length===4&&switched.filter(x=>x.proposal).length===13,"proposal ledger")
  check(sum(switched.filter(x=>!x.pass).map(x=>x.proposal))===current.live.undo,"undo")
  check(sum(switched.filter(x=>!x.pass).map(x=>x.miss))===current.live.miss.extra-current.shadow.miss.extra,"unrecovered")
  return {sources:keys,reports,switched,delay:{nll:delay("nll"),brier:delay("brier")}}
}
if(typeof module!=="undefined")module.exports=utility
if(typeof require!=="undefined"&&require.main===module){
  const P=require("./lifetime_model.cjs")()
  const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch)
  const ops=require("./progress_select.cjs")(L)
  console.log(JSON.stringify(utility(L,ops,require("./progress_first.json"),require("./progress_select_dev.json"),
    require("./progress_select_first.json"),require("./progress_select_counts.json"),require("./dogo_scores.json"))))
}
