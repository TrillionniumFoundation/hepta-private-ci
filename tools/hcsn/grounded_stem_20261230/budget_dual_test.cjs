"use strict"
// Independent primal oracle on small integer grids. Enumerates legal
// counts and order-free prefixes, then forms residuals directly.
function verify(D){
  let assertions=0,states=0,rangeCases=0,sharedCases=0,orders=0,optimalCounts=0,signChecks=0
  const ok=(c,m)=>{assertions++;if(!c)throw Error(m)}
  const fail=fn=>{let bad=false;try{fn()}catch(e){bad=true}ok(bad,"expected error")}
  const fmt=x=>JSON.stringify(x,(_,z)=>typeof z==="bigint"?String(z):z)
  const eq=(a,b,m)=>ok(fmt(a)===fmt(b),m)
  const array=(n,f)=>Array.from({length:n},(_,i)=>f(i)),both=f=>array(2,f)
  const uniform=(n,b,e)=>({nll:[n,n],brier:[b,b],ece:[e,e]})
  const grid=D.make({Q:32,S:100}),budget=uniform(10000,20000,1000)
  const pairs=[
    [[15,13],[16,14]],[[16,14],[15,13]],[[16,8],[18,9]],[[19,16],[20,15]],
    [[17,5],[9,7]],[[4,3],[31,1]],[[9,3],[9,3]],[[24,16],[5,5]]
  ]
  const zero={nll:[0,0],brier:[0,0],ece:[0,0]}
  const blank=()=>({nll:[0,0],brier:[0,0],d:both(()=>Array(10).fill(0))})
  function outcomes(n){
    const labels=[]
    for(let x=0;x<=n;x++)for(let y=0;y<=x;y++)labels.push([n,x,y])
    return labels
  }
  function fixed(t,a,p,n,x,y){
    const v=blank()
    for(let h=0;h<2;h++){
      const hits=h?y:x,u=a[h],w=p[h]
      v.nll[h]=hits*Math.floor(100*(w-u)/w)+(n-hits)*Math.floor(100*(u-w)/(32-w))
      v.brier[h]=hits*((32-u)**2-(32-w)**2)+(n-hits)*(u*u-w*w)
      v.d[h][Math.floor(10*w/32)]+=n*w-32*hits
      v.d[h][Math.floor(10*u/32)]-=n*u-32*hits
    }
    return {...v,t}
  }
  function records(i,n,type,whole){
    const [a,p]=pairs[i],group=[]
    for(let m=type==="quota"?0:n;m<=n;m++)for(let [_,x,y] of outcomes(m)){
      if(whole){
        const [N,X,Y]=whole
        // A selected histogram must fit in all three actual label classes.
        if(m-x>N-X||x-y>X-Y||y>Y)continue
      }
      group.push(fixed(type,a,p,m,x,y))
    }
    return group
  }
  function oracle(groups,view="available",signs=false){
    const extreme={nll:[Infinity,Infinity],brier:[Infinity,Infinity],ece:[0,0]}
    const dual=signs?both(()=>Array(1024).fill(-Infinity)):null
    function visit(i,v){
      if(i===groups.length){
        states++
        for(let h=0;h<2;h++){
          const d=v.d[h]
          extreme.nll[h]=Math.min(extreme.nll[h],v.nll[h])
          extreme.brier[h]=Math.min(extreme.brier[h],v.brier[h])
          extreme.ece[h]=Math.max(extreme.ece[h],d.reduce((s,x)=>s+Math.abs(x),0))
          if(signs)for(let s=0;s<1024;s++){
            const value=d.reduce((t,x,j)=>t+((s>>j)&1?x:-x),0)
            dual[h][s]=Math.max(dual[h][s],value)
          }
        }
        return
      }
      for(const z of groups[i]){
        const next=blank()
        for(let h=0;h<2;h++){
          const charge=view==="available"||z.t==="closed"
          next.nll[h]=v.nll[h]+(charge?z.nll[h]:0)
          next.brier[h]=v.brier[h]+(charge?z.brier[h]:0)
          if(view==="actual"&&z.t==="quota")next.d[h]=v.d[h]
          else next.d[h]=v.d[h].map((x,j)=>x+z.d[h][j])
        }
        visit(i+1,next)
      }
    }
    visit(0,blank())
    return {extreme,dual}
  }
  function compare(account,groups,all=false){
    const snap=account.snapshot(),dual=all?account.support():null
    for(const view of ["available","actual"]){
      const z=oracle(groups,view,all)
      for(let k of Object.keys(z.extreme))for(let h=0;h<2;h++){
        const expected=budget[k][h]+(k==="ece"?-1:1)*z.extreme[k][h]
        ok(snap[view][k][h]===BigInt(expected),"primal "+view+" "+k+" "+h)
        ok(snap.available[k][h]>=0n&&snap.held[k][h]>=0n&&snap.actual[k][h]===
          snap.available[k][h]+snap.held[k][h],"balance")
      }
      if(all)for(let h=0;h<2;h++)for(let s=0;s<1024;s++){
        ok(dual[view==="actual"?"sent":"booked"][h][s]===BigInt(z.dual[h][s]),"direct signs")
        signChecks++
      }
    }
  }
  const rows=ids=>[ids.map(i=>pairs[i][0]),ids.map(i=>pairs[i][1])]
  // Every address pair, simultaneous opening, partial use, an overlapping
  // second batch and delayed settlement, including opposite bin crossings.
  for(let i=0;i<pairs.length;i++)for(let j=0;j<pairs.length;j++){
    const l=grid.ledger(budget),batch=l.open(...rows([i,j]),[2,1])
    compare(l,[records(i,2,"quota"),records(j,1,"quota")],i===0&&j===1)
    const t=batch.take(0,1),u=batch.take(1,3)
    ok(u.n===1n&&u.overflow===2n,"overflow")
    const second=l.open(...rows([1]),[1])
    compare(l,[records(i,1,"pending"),records(i,1,"quota"),records(j,1,"pending"),records(1,1,"quota")])
    batch.close()
    u.settleRange(3,2,1)
    const pending=second.take(0);second.close()
    compare(l,[records(i,1,"pending"),records(j,1,"closed",[3,2,1]),records(1,1,"pending")],i===4&&j===2)
    pending.settle(1,0);t.settle(0,0)
    compare(l,[records(i,1,"closed",[1,0,0]),records(j,1,"closed",[3,2,1]),records(1,1,"closed",[1,1,0])])
  }
  // Unknown prefix labels inside a known larger histogram.
  for(let i=0;i<4;i++)for(let N=1;N<=4;N++)for(let n=1;n<=N;n++)for(const z of outcomes(N)){
    const l=grid.ledger(budget),b=l.open(...rows([i]),[n]),t=b.take(0,N)
    b.close()
    const value=t.settleRange(...z),events=records(i,n,"closed",z)
    compare(l,[events])
    const valid=outcomes(n).filter(([m,x,y])=>m-x<=N-z[1]&&x-y<=z[1]-z[2]&&y<=z[2])
    for(let h=0;h<2;h++){
      const hits=valid.map(a=>a[h+1])
      eq(value.bounds[h],[BigInt(Math.min(...hits)),BigInt(Math.max(...hits))],"possible hits")
    }
    rangeCases++
  }
  // First arrivals without per-address caps. Each unused slot can
  // receive either address, any joint label, or no arrival.
  const pool=(i,j)=>records(i,1,"quota").concat(records(j,1,"quota"))
  for(let i=0;i<8;i++)for(let j=0;j<8;j++){
    const l=grid.ledger(budget),b=l.openShared(...rows([i,j]),2)
    compare(l,[pool(i,j),pool(i,j)],i===5&&j===7)
    const t=b.take(1)
    compare(l,[pool(i,j),records(j,1,"pending")])
    if((i+j)%2){
      const u=b.take(0,2)
      ok(u.overflow===1n&&u.n===1n,"shared limit")
      u.settle(1,1)
      compare(l,[records(i,1,"closed",[1,1,1]),records(j,1,"pending")])
    }
    b.close();t.settle(1,0)
    const done=[records(j,1,"closed",[1,1,0])]
    if((i+j)%2)done.push(records(i,1,"closed",[1,1,1]))
    compare(l,done)
    sharedCases++
  }
  function brute(funds,groups){
    let best=-1
    for(let n=0;n<=3;n++){
      const z=oracle(groups(n)).extreme
      if([0,1].every(h=>z.ece[h]<=funds.ece[h]&&-z.nll[h]<=funds.nll[h]&&-z.brier[h]<=funds.brier[h]))best=n
    }
    return BigInt(best)
  }
  const limits=[uniform(0,0,0),uniform(1000,10000,32),uniform(22,110,200),uniform(1000,10000,300),
    {nll:[67,99],brier:[300,200],ece:[94,20]}]
  for(let i=0;i<8;i++)for(let j=0;j<8;j++)for(const funds of limits){
    const l=grid.ledger(funds),args=rows([i,j])
    const single=brute(funds,n=>[records(i,n,"quota")])
    const copies=brute(funds,n=>[records(i,n,"quota"),records(j,n,"quota")])
    const shared=brute(funds,n=>array(n,()=>pool(i,j)))
    ok(l.maxCount(...pairs[i],3)===single,"count")
    ok(l.maxCopies(...args,[1,1],3)===copies,"copies")
    ok(l.maxShared(...args,3)===shared,"pool")
    if(copies<3n)fail(()=>l.open(...args,[copies+1n,copies+1n]))
    if(shared<3n)fail(()=>l.openShared(...args,shared+1n))
    eq(l.snapshot().held,uniform(0n,0n,0n),"failed open atomic")
    optimalCounts+=3
  }
  // All orderings of three delayed tickets, with every nested outcome.
  const outcomes1=outcomes(1)
  for(const order of [[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]])for(let code=0;code<27;code++){
    const l=grid.ledger(budget),b=l.open(...rows([0,1,3]),[1,1,1])
    const ids=[0,1,3],tickets=ids.map((_,j)=>b.take(j)),groups=ids.map(i=>records(i,1,"pending"))
    b.close()
    for(const i of order){
      const z=outcomes1[Math.floor(code/3**i)%3]
      tickets[i].settle(z[1],z[2]);groups[i]=records(ids[i],1,"closed",z);compare(l,groups)
    }
    orders++
  }
  // Aggregate-only closure: enumerate every legal selected subset of
  // a complete small window, with either local or shared capacities.
  let windows=0
  const smallWindows=[[[3,2,1],[2,1,1]],[[2,2,0],[3,1,1]],[[1,0,0],[2,2,1]],[[0,0,0],[3,1,0]]]
  for(const ids of [[0,1],[3,5],[4,7],[2,6]])for(const hist of smallWindows)
    for(let k=0;k<=3;k++)for(const pooled of [false,true]){
      const l=grid.ledger(budget),caps=[k,1],args=rows(ids)
      const batch=pooled?l.openShared(...args,k):l.open(...args,caps)
      const items=[]
      for(let i=0;i<2;i++){
        const [n,x,y]=hist[i]
        for(let j=0;j<n;j++)items.push([i,Number(j<x),Number(j<y)])
      }
      const alternatives=[],err=[]
      for(let mask=0;mask<(1<<items.length);mask++){
        const kept=items.filter((v,j)=>mask&(1<<j))
        if(pooled?kept.length!==Math.min(k,items.length):
          [0,1].some(i=>kept.filter(z=>z[0]===i).length!==Math.min(hist[i][0],caps[i])))continue
        const value=blank()
        let extra=0
        for(const [i,x,y] of kept){
          const [a,p]=pairs[ids[i]]
          const z=fixed("closed",a,p,1,x,y)
          for(let h=0;h<2;h++){
            value.nll[h]+=z.nll[h];value.brier[h]+=z.brier[h]
            for(let j=0;j<10;j++)value.d[h][j]+=z.d[h][j]
            const label=h?y:x
            extra+=Number(Number(p[h]>=16)!==label)-Number(Number(a[h]>=16)!==label)
          }
        }
        alternatives.push({...value,t:"closed"});err.push(extra)
      }
      const result=batch.settleWindow(hist)
      compare(l,[alternatives],windows===4||windows===5)
      eq(result.extraMiss,[BigInt(Math.min(...err)),BigInt(Math.max(...err))],"joint misses")
      ok(result.n+result.overflow===BigInt(items.length),"denominator")
      fail(()=>batch.settleWindow(hist));fail(()=>batch.close());fail(()=>batch.take(0))
      windows++
    }
  const untouched=grid.ledger(budget),tmp=untouched.openShared(...rows([0,1]),1)
  const saved=untouched.snapshot()
  fail(()=>tmp.settleWindow([[1,2,1],[1,1,0]]));eq(saved,untouched.snapshot(),"bad window")
  const tok=tmp.take(0);fail(()=>tmp.settleWindow(smallWindows[0]))
  tmp.close();tok.settle(1,1)
  // A settled displacement has direction. The pooled remaining scalar
  // ECE slack alone would reject a second safe use of the same proposal.
  const oriented=grid.ledger(uniform(10000,10000,63))
  const initial=oriented.maxCount(...pairs[0],10)
  const b1=oriented.open(...rows([0]),[1]),t1=b1.take(0)
  b1.close()
  const blocking=oriented.maxCount(...pairs[0],10)
  t1.settle(0,0)
  const slack=oriented.snapshot().available.ece[0]
  const next=oriented.maxCount(...pairs[0],10)
  eq([initial,blocking,slack,next],[1n,0n,32n,1n],"direction releases")
  const pre=oriented.open(...rows([0]),[1])
  compareRelease()
  function compareRelease(){
    ok(pre.reserve.ece[0]===31n,"incremental reserve")
    pre.close()
    ok(oriented.maxCount(...pairs[0],10)===next,"unused returns")
  }
  const b0=uniform(1000,10000,32),l0=grid.ledger(b0)
  const steps=array(21,k=>l0.maxCount([6,6],grid.tilt([6,6],[26,26],k,20),1))
  eq(steps,[1n,...Array(19).fill(0n),1n],"non-monotone crossing")
  const one=grid.ledger(uniform(10000,10000,33))
  const b=one.open(...rows([0]),[1])
  const ticket=b.take(0);b.close()
  ok(one.maxCount(...pairs[0],1)===0n,"pending liability")
  const before=one.snapshot()
  fail(()=>ticket.settleRange(0,0,0));fail(()=>ticket.settle(0,1))
  eq(one.snapshot(),before,"bad settlement atomic")
  ticket.settle(1,1)
  fail(()=>ticket.settle(0,0));fail(()=>b.take(0));fail(()=>b.close())
  // A one-unit probability shift crossing 0.5 requires at least Q units.
  const big=D.Q,lo=[big/2n-1n,big/2n-1n],hi=[big/2n,big/2n]
  const bound=big+1n
  const rich=(e)=>uniform(1n<<90n,1n<<100n,e)
  const large=D.ledger(rich(bound*65536n))
  ok(large.maxCount(lo,hi,65537)===65536n,"exact Q32 threshold")
  const job=large.open([lo],[hi],[65536n]),full=job.take(0,65538)
  eq(full.a,lo,"anchor");ok(full.overflow===2n,"overflow 32")
  job.close()
  const receipt=full.settleRange(65538,32769,20000)
  eq(receipt.bounds,[[32767n,32769n],[19998n,20000n]],"Q32 range")
  const zeroLedger=D.ledger(rich(0))
  ok(zeroLedger.maxCount(lo,hi,1)===0n,"single integer crosses")
  ok(zeroLedger.maxCount(hi,hi,65536)===65536n,"identity")
  const z=zeroLedger.open([lo],[hi],[0]),none=z.take(0)
  eq(none.p,none.a,"overflow fallback");fail(()=>none.settle(0,0));z.close()
  const ca=[big-1n,big-1n],cp=[1n,1n]
  const f=D.ledger(rich(1n<<64n)),g=f.open([ca],[cp],[65536])
  const q=g.take(0,65536);g.close()
  const gain=q.settle(65536,65536)
  ok(gain.nll[0]===-65536n*D.S*(big-2n)&&
     gain.brier[1]===65536n*(1n-(big-1n)**2n),"wide signed loss")
  const z32=grid.ledger(uniform(100000,1000000,100000))
  const all=array(32,i=>i%pairs.length),args=rows(all)
  const zjob=z32.open(...args,Array(32).fill(1))
  const tq=all.map((_,i)=>zjob.take(i))
  zjob.close();tq.reverse().forEach((u,i)=>u.settle(1,i%2))
  eq(z32.snapshot().held,uniform(0n,0n,0n),"32 addresses")
  const rejects=[
    ()=>D.make({Q:1}),()=>D.make({S:0}),()=>D.ledger({nll:[0,0],brier:[0,0]}),
    ()=>grid.tilt([4,7],[4,4],1),()=>grid.tilt([1,1],[32,1],0),()=>grid.tilt([4,2],[4,4],-1),
    ()=>l0.maxCount([5,4],[9,4],Number.MAX_SAFE_INTEGER+1),()=>l0.open([],[],[]),
    ()=>l0.open(...rows([3]),[-1]),()=>l0.open(...rows([0]),[]),()=>l0.openShared(...rows([0]),-1),
    ()=>{full.a[0]=3n},()=>{one.snapshot().actual.ece[0]=0n},()=>{f.support().sent[0][1]=2n}
  ]
  rejects.forEach(fail)
  return JSON.parse(fmt({assertions,states,signChecks,rangeCases,sharedCases,optimalCounts,orders,windows,
    release:{initial,blocking,slack,next},crossing:{Q:32,A:6,R:26,M:20,ece:32,feasibleSteps:steps.flatMap((x,i)=>x?[i]:[])},
    q32:{unitFlipReserve:bound,permitted:65536,hitBounds:receipt.bounds},productionActions:0}))
}
if(typeof module!=="undefined")module.exports=verify
if(typeof require!=="undefined"&&require.main===module)
  console.log(JSON.stringify(verify(require("./budget_dual.cjs"))))
