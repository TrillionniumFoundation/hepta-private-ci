"use strict"
// Retrospective. The selector sees only old A, the proposal, prior feedback
// and old capacities. All open/decline decisions finish before any take().
const assert=require("node:assert/strict")
const G=require("./budget_gate.cjs"),D=require("./budget_dual.cjs")
const {L,init,propose,teach}=require("./meta_choice.cjs")
const {Q,S}=D
const pair=f=>[f(0),f(1)],idx=Array.from({length:32},(_,i)=>i)
const lim=k=>({nll:pair(()=>8n*k*S),brier:pair(()=>k*Q*Q),ece:pair(()=>k*Q)})
const round=x=>Number(x.toFixed(9)),sum=v=>v.reduce((a,b)=>a+b,0)
const abs=x=>x<0n?-x:x,sign=q=>2n*q>=Q,bin=q=>Number(q*10n/Q)
const modes=["frozen","same","index","flips","screen","priority","edge","hybrid"]
const changed=(a,b)=>a.some((x,h)=>x!==b[h])
const diff=(v,w)=>v.map((x,i)=>x-w[i])
function verifyRow(v){
  assert(v.length===3&&v.every(Number.isSafeInteger)&&v[0]>=v[1]&&v[1]>=v[2]&&v[2]>=0)
}
function grant(accounts,budget){
  const funds=accounts.map(a=>a.snapshot().available)
  return pair(h=>{
    const limits=lim(budget),cost=Object.keys(limits).map((k,i)=>{
      const left=funds.reduce((s,a)=>s+a[k][h],0n)
      return round(Number(limits[k][h]-left)/Number([S,Q*Q,Q][i]))
    })
    return cost
  })
}
function select(mode,A,R,feed,caps,accounts,shadow){
  const P=A.slice(),bills=Array(32).fill(null)
  const stats={attempts:0,accepted:0,screened:0,rejectedSize:0,rejectedOther:0}
  const accepted=[]
  if(mode==="same"){
    for(const i of idx){
      const b=accounts[i].open([A[i]],[R[i]],[caps[i]])
      bills[i]=b;P[i]=b.p[0]
    }
  }else if(mode!=="frozen"){
    const ac=accounts[0]
    function attempt(i,p){
      if(!caps[i]||bills[i]||!changed(A[i],p))return
      stats.attempts++
      const m=BigInt(caps[i])
      if(caps[i]>32&&p.some((v,h)=>bin(v)!==bin(A[i][h]))){
        stats.rejectedSize++;return
      }
      if(ac.maxCount(A[i],p,m)<m){stats.rejectedOther++;return}
      bills[i]=ac.open([A[i]],[p],[m]);P[i]=p
      accepted.push(i);stats.accepted++
    }
    if(mode==="index"){
      for(const i of idx)attempt(i,R[i])
    }else{
      const order=[]
      for(const i of idx){
        const n=feed[i][0],flip=pair(h=>sign(A[i][h])!==sign(R[i][h]))
        if(!n||!caps[i]||!flip.some(Boolean))continue
        const merit=sum(pair(h=>flip[h]?(2*feed[i][1+h]-n)*(sign(R[i][h])?1:-1):0))
        if(mode!=="flips"&&merit<=0){stats.screened++;continue}
        // Prefer stronger past error reduction per position. No new labels.
        const edge=pair(h=>flip[h]?(sign(R[i][h])?Q/2n:Q/2n-1n):A[i][h])
        assert(edge[0]>=edge[1])
        order.push({i,n,merit,edge})
      }
      if(mode!=="flips"&&mode!=="screen")order.sort((a,b)=>b.merit*a.n-a.merit*b.n||a.i-b.i)
      for(const r of order)attempt(r.i,mode==="edge"||mode==="hybrid"?r.edge:R[r.i])
      // Reuse the pre-outcome same-bin forecasts as independent fallback proposals.
      // The hybrid must fully pay for its own simultaneous reservations.
      if(mode==="hybrid")for(const i of idx)attempt(i,shadow[i])
    }
  }
  const bound=grant(accounts,mode==="frozen"?0n:32n)
  return {P,bills,stats,bound,accepted}
}
function blank(){
  return pair(()=>({n:0,nll:0,b:0n,bins:Array(10).fill(0n),miss:0}))
}
function add(state,p,v){
  const [n,x,y]=v
  for(let h=0;h<2;h++){
    const obj=state[h],t=h?y:x,z=p[h],a=Number(z)/Number(Q)
    obj.n+=n;obj.nll-=t*Math.log(a)+(n-t)*Math.log1p(-a)
    obj.b+=BigInt(t)*(Q-z)**2n+BigInt(n-t)*z*z
    obj.bins[bin(z)]+=BigInt(n)*z-BigInt(t)*Q
    obj.miss+=sign(z)?n-t:t
  }
}
function score(state){
  return state.map(v=>[round(v.nll),round(Number(v.b)/Number(Q*Q)),
    round(Number(v.bins.reduce((t,z)=>t+abs(z),0n))/Number(Q)),v.miss])
}
function delta(v,a){return pair(h=>diff(v[h],a[h]).map(round))}
function flips(A,P,v){
  return pair(h=>sign(A[h])===sign(P[h])?0:(2*v[h+1]-v[0])*(sign(P[h])?-1:1))
}
function upperBound(A,R,z){
  // Optimistic comparator: choose each horizon independently, see current
  // labels, ignore the proper losses and earlier reservations.
  return pair(h=>{
    let rawNet=0,rawChanges=0,blocked=0,blockedNet=0,possible=0
    const dp=Array(33).fill(0)
    for(const i of idx){
      if(sign(A[i][h])===sign(R[i][h]))continue
      const m=z.caps[i],n=z.first[i][0],gain=-flips(A[i],R[i],z.first[i])[h]
      rawChanges+=n;rawNet+=gain
      if(m>32){blocked+=n;blockedNet+=gain;continue}
      possible+=Math.max(gain,0)
      if(m>0)for(let k=32;k>=m;k--)dp[k]=Math.max(dp[k],dp[k-m]+gain)
    }
    return [rawChanges,rawNet,blocked,blockedNet,possible,dp[32]]
  })
}
// Independent recomputation from the signed residual vector and integer
// losses, without referring to any ticket or ledger balances.
function certificate(local){
  const size=local?32:1
  const balance=pair(()=>({log:0n,brier:0n,d:Array.from({length:size},()=>Array(10).fill(0n))}))
  const floor=(n,d)=>n<0n?-((-n+d-1n)/d):n/d
  const max=(x,y)=>x>y?x:y
  function report(l,b,e){return [round(Number(l)/Number(S)),round(Number(b)/Number(Q*Q)),round(Number(e)/Number(Q))]}
  return (A,P,caps,first)=>{
    const before=[],after=[]
    for(let h=0;h<2;h++){
      const state=balance[h],future=Array.from({length:size},()=>[])
      let log=state.log,brier=state.brier
      for(const i of idx){
        const a=A[i][h],p=P[i][h],m=BigInt(caps[i])
        if(a===p||!m)continue
        const l0=floor((a-p)*S,Q-p),l1=floor((p-a)*S,p)
        const b0=a*a-p*p,b1=(Q-a)**2n-(Q-p)**2n
        log+=m*max(-l0,-l1);brier+=m*max(-b0,-b1)
        const n=BigInt(first[i][0]),x=BigInt(first[i][1+h])
        state.log-=l0*(n-x)+l1*x;state.brier-=b0*(n-x)+b1*x
        future[local?i:0].push({a,p,m,n,x})
      }
      let bound=0n,real=0n
      for(let j=0;j<size;j++){
        const d=state.d[j]
        if(!future[j].length){
          const unchanged=d.reduce((s,x)=>s+abs(x),0n)
          bound+=unchanged;real+=unchanged;continue
        }
        // For local same-bin accounts each address has a single affected bin.
        if(local){
          const {a,p,m}=future[j][0]
          assert.equal(bin(a),bin(p))
          const k=bin(a)
          bound+=d.reduce((s,x,i)=>s+(i===k?max(abs(x),abs(x+m*(p-a))):abs(x)),0n)
        }else{
          let worst=0n
          for(let mask=0;mask<1024;mask++){
            const signed=(v,k)=>mask&(1<<k)?v:-v
            let v=d.reduce((s,x,i)=>s+signed(x,i),0n)
            for(const {a,p,m} of future[j]){
              const neg=signed(p,bin(p))-signed(a,bin(a))
              const pos=signed(p-Q,bin(p))-signed(a-Q,bin(a))
              v+=m*max(0n,max(neg,pos))
            }
            worst=max(worst,v)
          }
          bound+=worst
        }
        for(const {a,p,n,x} of future[j]){
          d[bin(p)]+=p*n-Q*x
          d[bin(a)]-=a*n-Q*x
        }
        real+=d.reduce((s,x)=>s+abs(x),0n)
      }
      before.push(report(log,brier,bound))
      after.push(report(state.log,state.brier,real))
    }
    return {before,after}
  }
}
function run(data,prior){
  const result={}
  for(const key of Object.keys(data).sort()){
    const d=data[key],A=L.table(d.initial).map(v=>v.map(BigInt))
    let state=d.initial,feed=d.feedback,w=init(),carry=d.initial
    const accounts={},books={},rows=[],cert={}
    for(const mode of modes){
      accounts[mode]=mode==="frozen"?[]:mode==="same"?idx.map(()=>G.ledger(lim(1n))):[D.ledger(lim(32n))]
      books[mode]=blank()
    }
    for(let j=0;j<7;j++){
      carry=L.merge(carry,feed,2)
      const carryTable=L.table(carry)
      const choice=propose(state,feed,w),R=choice.q.map(v=>v.map(BigInt))
      const caps=feed.map(v=>j?v[0]:Math.floor(v[0]/2)),plans={}
      for(const mode of modes)plans[mode]=select(mode,A,R,feed,caps,accounts[mode],plans.same?.P)
      // No current-window counts were passed to the choices above.
      const z=d.windows[j]
      assert.deepEqual(caps,z.caps);assert.equal(z.lo,2048+j*512)
      const n=sum(z.all.map(v=>v[0])),distinct=sum(z.unique.map(v=>v[0]))
      const row={n,distinct,duplicates:z.duplicates,opportunity:upperBound(A,R,z),modes:{}}
      const comparePanel=(st,table)=>{
        if(!st[0].n)return false
        const ref=L.measure(A.map(row=>row.map(Number)),table),kept=L.measure(carryTable,table)
        const avg=x=>Number((x/st[0].n).toFixed(12))
        return st.every((r,h)=>{
          const l=avg(r.nll),b=avg(Number(r.b)/Number(Q*Q))
          const e=avg(Number(r.bins.reduce((a,x)=>a+abs(x),0n))/Number(Q))
          return [ref[h],kept[h]].every(t=>l<t.nll&&b<t.brier&&e<=t.ece)
        })
      }
      for(const mode of modes){
        const b=plans[mode],P=b.P
        const auth=cert[mode]||(cert[mode]=certificate(mode==="same"))
        const opening=auth(A,P,caps,z.first)
        const changedTicks=[0,0],quota=[0,0],signed=[0,0],crossed=[0,0]
        const current=blank(),novel=blank(),tickets=[]
        let changedN=0
        for(const i of idx){
          const all=z.all[i],v=z.first[i],fresh=z.unique[i],q=z.first_unique[i]
          const off=diff(all,v),unused=diff(fresh,q),covered=v[0]
          for(const u of [all,v,fresh,q,off,unused,diff(v,q),diff(off,unused)])verifyRow(u)
          assert.equal(covered,Math.min(caps[i],all[0]))
          if(b.bills[i]&&all[0]){
            const t=b.bills[i].take(0,all[0])
            assert.equal(t.n,BigInt(covered));assert.equal(t.overflow,BigInt(off[0]))
            if(covered){assert.deepEqual(t.p,P[i]);tickets.push(()=>t.settle(v[1],v[2]))}
          }
          if(changed(A[i],P[i]))changedN+=covered
          for(let h=0;h<2;h++){
            if(bin(A[i][h])!==bin(P[i][h]))crossed[h]+=covered
            if(sign(A[i][h])!==sign(P[i][h])){
              changedTicks[h]+=covered;quota[h]+=caps[i]
              signed[h]+=flips(A[i],P[i],v)[h]
            }
          }
          for(const dst of [books[mode],current]){add(dst,P[i],v);add(dst,A[i],off)}
          add(novel,P[i],q);add(novel,A[i],unused)
        }
        b.bills.forEach(batch=>{if(batch)batch.close()})
        tickets.reverse().forEach(f=>f())
        const closed=grant(accounts[mode],mode==="frozen"?0n:32n)
        const accum=score(books[mode]),at=score(current),clean=score(novel)
        const base=row.modes.frozen||{accum,at,clean}
        const diffNow=delta(at,base.at),dif=delta(accum,base.accum)
        for(let h=0;h<2;h++){
          assert.equal(signed[h],diffNow[h][3])
          assert.deepEqual(opening.before[h],b.bound[h])
          assert.deepEqual(opening.after[h],closed[h])
          assert(quota[h]<=32)
          for(let f=0;f<3;f++){
            assert(dif[h][f]<=closed[h][f]+1e-6)
            assert(closed[h][f]<=b.bound[h][f]+1e-6)
            assert(b.bound[h][f]<=[256,32,32][f]+1e-6)
          }
          if(mode==="same"){
            const ref=prior[key].same.record[j]
            assert.equal(ref.on,changedN)
            for(const [r,k] of ["nll","brier","ece","miss"].entries())
              assert(Math.abs(ref.delta[h][k]-dif[h][r])<1e-6)
          }
          assert(-signed[h]<=row.opportunity[h][5])
        }
        row.modes[mode]={at,clean:distinct?clean:null,accum,changedN,changedTicks,crossed,quota,
          opened:b.bound,closed,stats:b.stats,accepted:b.accepted,
          fullPass:comparePanel(current,z.all),distinctPass:comparePanel(novel,z.unique),
          ...(j===6?{exact:books[mode].map(r=>[String(r.b),String(r.bins.reduce((a,x)=>a+abs(x),0n))])}:{})}
      }
      rows.push(row)
      if(j<6){w=teach(state,feed,w,z.all).after;state=choice.next;feed=z.all}
    }
    result[key]=rows
  }
  return {summary:summarize(result),windows:result}
}
function summarize(result){
  const domains=Object.values(result),rows=domains.flat(),end=domains.map(v=>v[6])
  const sums=(v,fn)=>sum(v.map(fn))
  const total=(v,m,k)=>pair(h=>[0,1,2,3].map(i=>round(sums(v,x=>x.modes[m][k][h][i]))))
  const output={positions:sums(rows,r=>r.n),distinct:sums(rows,r=>r.distinct),
    last:sums(end,r=>r.n),lastDistinct:sums(end,r=>r.distinct),
    opportunity:pair(h=>rows[0].opportunity[h].map((_,i)=>sums(rows,r=>r.opportunity[h][i]))),
    sortedDiffers:rows.filter(r=>r.modes.screen.accepted.slice().sort().join(",")!==
      r.modes.priority.accepted.slice().sort().join(",")).length,policies:{}}
  for(const m of modes){
    const observed=total(end,m,"accum"),base=total(end,"frozen","accum")
    const eventDelta=delta(observed,base)
    const gap=(v,k)=>pair(h=>sums(v,r=>!r.modes[m][k]?0:r.modes[m][k][h][3]-r.modes.frozen[k][h][3]))
    const agg=f=>pair(h=>sums(rows,r=>r.modes[m][f][h]))
    const peak=f=>pair(h=>[0,1,2].map(i=>round(Math.max(...rows.map(r=>f(r,h,i))))))
    const fails=pair(h=>rows.filter(r=>r.modes[m].at[h][3]>r.modes.frozen.at[h][3]).length)
    const good=r=>r.modes[m].fullPass&&r.modes[m].distinctPass
    output.policies[m]={
      observed,eventDelta,
      changed:sums(rows,r=>r.modes[m].changedN),flips:agg("changedTicks"),crossed:agg("crossed"),
      extraDistinct:gap(rows,"clean"),extraLast:gap(end,"at"),extraLastDistinct:gap(end,"clean"),
      moreWrong:fails,passes:rows.filter(good).length,lastPasses:end.filter(good).length,
      peakActual:peak((r,h,i)=>r.modes[m].accum[h][i]-r.modes.frozen.accum[h][i]),
      peakOpen:peak((r,h,i)=>r.modes[m].opened[h][i]),peakClosed:peak((r,h,i)=>r.modes[m].closed[h][i]),
      attempts:Object.fromEntries(Object.keys(rows[0].modes[m].stats).map(k=>[k,sums(rows,r=>r.modes[m].stats[k])]))
    }
    assert.deepEqual(eventDelta.map(v=>v[3]),gap(rows,"at"))
  }
  return output
}
module.exports=run
if(require.main===module){
  const result=run(require("./budget_counts.json"),require("./budget_cross.json"))
  console.log(JSON.stringify(result))
}
