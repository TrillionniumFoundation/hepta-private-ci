"use strict"
// Deterministic offline tests. The small-grid oracle scans all steps and
// all quota prefixes; it does not call the module's search or credit code.
function verify(G){
  let checks=0
  const ok=(x,m)=>{checks++;if(!x)throw Error(m)}
  const fmt=x=>JSON.stringify(x,(_,a)=>typeof a==="bigint"?String(a):a)
  const eq=(x,y,m)=>ok(fmt(x)===fmt(y),m)
  const fails=fn=>{let caught=false;try{fn()}catch(e){caught=true}ok(caught,"must reject")}
  const pair=fn=>[fn(0),fn(1)]
  const same=v=>[v,v]
  const price=(n,b,e)=>({nll:same(n),brier:same(b),...(e===undefined?{}:{ece:same(e)})})
  const array=(n,f)=>Array.from({length:n},(_,i)=>f(i))
  const pairs=n=>array(n-1,i=>array(i+1,j=>[i+1,j+1])).flat()
  function enumerate(q,s,m,A,R,C){
    const out=[]
    for(let k=0;k<=m;k++){
      const p=A.map((r,i)=>pair(h=>C[i]?r[h]+Math.floor(k*(R[i][h]-r[h])/m):r[h]))
      const bins=p.every((u,i)=>u.every((v,h)=>Math.floor(10*v/q)===Math.floor(10*A[i][h]/q)))
      const nll=[0,0],brier=[0,0],ece=[0,0]
      for(let i=0;i<p.length;i++){
        ok(0<p[i][1]&&p[i][1]<=p[i][0]&&p[i][0]<q,"nested oracle")
        for(let h=0;h<2;h++){
          const a=A[i][h],b=p[i][h]
          nll[h]+=C[i]*Math.max(0,Math.ceil((a-b)*s/b),Math.ceil((b-a)*s/(q-b)))
          brier[h]+=C[i]*Math.max(0,b*b-a*a,(q-b)**2-(q-a)**2)
        }
      }
      const count=Array(C.length).fill(0)
      function prefix(i){
        if(i<C.length){
          for(count[i]=0;count[i]<=C[i];count[i]++)prefix(i+1)
        }else for(let h=0;h<2;h++){
          const d=Array(10).fill(0)
          p.forEach((v,j)=>d[Math.floor(10*A[j][h]/q)]+=count[j]*(v[h]-A[j][h]))
          ece[h]=Math.max(ece[h],d.reduce((x,y)=>x+Math.abs(y),0))
        }
      }
      prefix(0)
      out.push({p,k,nll,brier,ece,bins})
    }
    return out
  }
  function compare(X,A,R,C,b,list){
    const good=list.filter(z=>(!b.ece||z.bins)&&Object.keys(b).every(f=>z[f].every((v,h)=>v<=b[f][h])))
    const best=good.at(-1)
    ok(good.length===best.k+1,"prefix of steps")
    const got=X.plan(A,R,C,b)
    ok(got.k===BigInt(best.k),"maximal step")
    ok(got.p.every((v,i)=>v.every((x,h)=>x===BigInt(best.p[i][h]))),"exact mixture")
    for(let f of Object.keys(b))ok(got.reserve[f].every((v,h)=>v===BigInt(best[f][h])),"exact reserve")
  }
  const small=G.make({Q:6,S:11,M:5})
  let scalar=0,counts=0,group=0,delays=0
  for(const a of pairs(6))for(const r of pairs(6)){
    const list=enumerate(6,11,5,[a],[r],[1])
    const amounts=[0,1,5,64]
    for(const i of amounts)for(const j of amounts)for(const u of amounts)for(const v of amounts){
      compare(small,[a],[r],[1],{nll:[i,j],brier:[u,v]},list)
      scalar++
    }
    for(let n=0;n<=4;n++)for(let x=0;x<=n;x++)for(let y=0;y<=x;y++){
      const g=small.settleCredit(a,r,n,x,y)
      for(let h=0;h<2;h++){
        const hits=h?y:x,A=a[h],P=r[h]
        const delta=hits*((6-A)**2-(6-P)**2)+(n-hits)*(A*A-P*P)
        const exact=hits*Math.log(P/A)+(n-hits)*Math.log((6-P)/(6-A))
        const lower=hits*Math.floor(11*(P-A)/P)+(n-hits)*Math.floor(11*(A-P)/(6-P))
        ok(g.brier[h]===BigInt(delta)&&g.nll[h]===BigInt(lower),"aggregate credit")
        ok(Number(g.nll[h])/11<=exact+1e-12,"log lower bound")
      }
      counts++
    }
  }
  const medium=G.make({Q:32,S:97,M:4})
  const options=[[[17,9],[18,9]],[[17,9],[16,9]],[[17,8],[18,7]],[[17,9],[16,7]],
    [[18,17],[16,16]],[[18,16],[19,17]],[[17,9],[20,9]],[[9,4],[8,5]]]
  const limits=[price(99,999),price(0,999),price(99,0),price(99,999,0),price(99,999,1),
    price(99,999,2),price(99,999,6),{nll:[12,60],brier:[200,51],ece:[1,2]}]
  for(const [a,r] of options)for(const [b,t] of options)for(let i=0;i<3;i++)for(let j=0;j<3;j++){
    const A=[a,b],R=[r,t],C=[i,j],list=enumerate(32,97,4,A,R,C)
    for(const funds of limits){compare(medium,A,R,C,funds,list);group++}
  }
  const tiny=G.make({Q:16,S:1024,M:4})
  const start={nll:[147,94],brier:[17,9]},a=[8,4],r=[12,8]
  const first=tiny.choose(a,r,start)
  eq(first,{k:1n,p:[9n,5n],reserve:{nll:[147n,94n],brier:[17n,9n]}},"first")
  const paths=[]
  for(const [x,y] of [[0,0],[1,0],[1,1]]){
    const acct=tiny.ledger(start),batch=acct.open([a],[r],[1])
    const ticket=batch.take(0,3)
    ok(ticket.n===1n&&ticket.overflow===2n,"cap")
    eq(ticket.a,[8n,4n],"overflow anchor")
    const extra=batch.take(0)
    ok(extra.n===0n&&extra.overflow===1n,"exhausted")
    eq(extra.p,extra.a,"zero quota is baseline")
    fails(()=>extra.settle(0,0))
    eq(batch.close().available,price(0n,0n),"hold until label")
    fails(()=>batch.take(0));fails(()=>batch.close())
    const absent=acct.open([a],[r],[1])
    ok(absent.k===0n,"no double use");absent.close()
    const before=acct.snapshot()
    fails(()=>ticket.settle(0,1));fails(()=>ticket.settle(2,2))
    eq(before,acct.snapshot(),"invalid label atomic")
    ticket.settle(x,y);fails(()=>ticket.settle(x,y))
    const after=acct.snapshot()
    eq(after.available,after.actual,"released")
    if(!x)eq(after.available,price(0n,0n),"worst")
    if(y)eq(after.available,{nll:[260n,298n],brier:[32n,32n]},"surplus")
    paths.push({x,y,funds:after.available,next:acct.plan([a],[r],[1]).k})
  }
  // Simultaneous pending windows. Before labels the ECE reservation
  // ranges over all allowed Issue/Close orders, including only one side.
  const large=price(1000,5000,2)
  const h=medium.ledger(large)
  const left=h.open([[17,9]],[[18,9]],[2])
  const right=h.open([[17,9]],[[16,9]],[2])
  ok(left.k===4n&&right.k===4n,"opposite quotas")
  eq(h.snapshot().held.ece,[2n,0n],"interval not sum")
  const tk=left.take(0,2)
  eq(h.snapshot().actual.ece,[0n,2n],"one side consumed")
  const rev=right.take(0,1)
  eq(h.snapshot().actual.ece,[1n,2n],"partial cancellation")
  right.close();left.close();rev.settle(1,0);tk.settle(1,1)
  eq(h.snapshot().held,price(0n,0n,0n),"all released")
  const frozen=medium.ledger(price(1000,5000,0))
  ok(frozen.plan([[17,9],[17,9]],[[18,9],[16,9]],[1,1]).k===0n,"cannot rely on future offset")
  // Same bin alone need not protect calibration. Both horizons use the same examples.
  function counter(q,a,b){
    function evaluate(u){
      const sum=u[0]+u[1]
      return {brier:(q-u[0])**2+u[1]**2,likelihood:u[0]*(q-u[1]),ece:Math.abs(sum-q)/(2*q)}
    }
    ok([...a,...b].every(z=>Math.floor(10*z/q)===5),"bin five")
    const x=evaluate(a),y=evaluate(b)
    ok(y.brier<x.brier&&y.likelihood>x.likelihood,"two proper scores")
    return [x.ece,y.ece]
  }
  const calibration=[counter(16,[8,8],[9,8]),counter(32,[17,17],[18,16])]
  eq(calibration,[[0,1/32],[1/32,1/32]],"calibration counterexample")
  function permutations(items){
    return !items.length?[[]]:items.flatMap((v,i)=>permutations(items.filter((_,j)=>i!==j)).map(a=>[v,...a]))
  }
  // Four pending positions, all legal joint outcomes and settlement orders.
  const schedule=permutations([0,1,2,3])
  for(const order of schedule)for(let outcomes=0;outcomes<81;outcomes++){
    const book=medium.ledger(large)
    const L=book.open([[17,9]],[[18,9]],[2]),R=book.open([[17,9]],[[16,9]],[2])
    const tickets=[L.take(0),R.take(0),R.take(0),L.take(0)]
    R.close()
    const running={nll:[1000n,1000n],brier:[5000n,5000n],ece:[2n,2n]}
    for(const [t,i] of order.entries()){
      const k=Math.floor(outcomes/3**i)%3,x=+(k>0),y=+(k>1)
      const {p,a}=tickets[i]
      const value=tickets[i].settle(x,y)
      if(t===1)L.close()
      for(let h=0;h<2;h++){
        const isHit=h?y:x,A=isHit?a[h]:32n-a[h],B=isHit?p[h]:32n-p[h]
        running.nll[h]+=BigInt(Math.floor(97*Number(B-A)/Number(B)))
        running.brier[h]+=(32n-A)**2n-(32n-B)**2n
        ok(value.brier[h]===(32n-A)**2n-(32n-B)**2n,"ticket credit")
      }
      const current=book.snapshot()
      eq(current.actual,running,"order independent")
      for(const f in running)for(let h=0;h<2;h++)
        ok(current.available[f][h]>=0n&&current.held[f][h]>=0n&&
          current.available[f][h]+current.held[f][h]===running[f][h],"ledger invariant")
    }
    eq(book.snapshot().held,price(0n,0n,0n),"nothing pending")
    delays++
  }
  // Multiple partial groups; close can precede the outstanding ticket.
  const partial=medium.ledger(large),A=[[17,9],[17,8]],R=[[18,9],[17,7]],caps=[1,1]
  const opened=partial.open(A,R,caps),only=opened.take(0)
  A[0][0]=1;R[0][0]=0;caps[0]=99
  ok(only.a[0]===17n&&only.p[0]===18n,"copied")
  fails(()=>{opened.p[0][0]=1n})
  fails(()=>{partial.snapshot().actual.ece[0]=-1n})
  const unspent=opened.close()
  eq(unspent.held.ece,[0n,0n],"close releases unused bin reserve")
  ok(unspent.held.nll[0]>0n,"close keeps unreported")
  only.settle(1,0)
  eq(partial.snapshot().held,price(0n,0n,0n),"resolved")
  // Nonzero signed displacement, arbitrary pending quota use, and a new batch.
  // The oracle checks all legal prefixes of the two remaining reservations.
  let overlap=0
  for(const sign of [-1,1])for(const issued of [0,1,2])for(const limit of [2,3,4]){
    const d=medium.ledger(price(100000,100000,limit))
    const open=d.open([[17,9]],[[17+sign,9]],[2])
    const earlier=issued?open.take(0,issued):null
    for(const leftCap of [0,1,2])for(const rightCap of [0,1,2]){
      for(const leftGoal of [16,17,18,19,20])for(const rightGoal of [16,18]){
        const result=d.plan([[17,9],[17,9]],[[leftGoal,9],[rightGoal,9]],[leftCap,rightCap])
        let best=-1,reserve=-1
        for(let k=0;k<=4;k++){
          const dl=leftCap?Math.floor((leftGoal-17)*k/4):0
          const dr=rightCap?Math.floor((rightGoal-17)*k/4):0
          if(Math.floor((17+dl)*10/32)!==5)continue
          let risk=0
          for(let h=issued;h<=2;h++)for(let l=0;l<=leftCap;l++)for(let r=0;r<=rightCap;r++)
            risk=Math.max(risk,Math.abs(sign*h+dl*l+dr*r))
          if(risk<=limit){best=k;reserve=risk-2}
        }
        ok(result.k===BigInt(best)&&result.reserve.ece[0]===BigInt(reserve),"pending bin envelope")
        overlap++
      }
    }
    open.close()
    if(earlier)earlier.settle(issued,0)
    eq(d.snapshot().held,price(0n,0n,0n),"overlap cleared")
  }
  // Real scale: near boundaries, large products and ties at all steps.
  const Q=G.Q,S=G.S
  checkScales()
  function checkScales(){
    ok(Q===2n**32n&&S===2n**20n&&G.M===4096n,"default scale")
    const A=[Q-1n,1n],R=[Q/2n,Q/2n],budget=price(1n<<112n,1n<<112n)
    eq(G.choose(A,R,budget).p,R,"wide arithmetic")
    const v=G.choose(A,R,price(0,0))
    ok(v.k===0n,"zero exposure")
    ok(G.choose(A,A,price(0,0,0)).k===G.M,"constant")
    const tinyDelta=G.choose([1000,999],[1001,1000],price(0,0,0))
    ok(tinyDelta.k===4095n,"flat step")
    eq(tinyDelta.p,[1000n,999n],"flat keeps probabilities")
    const hi=[Q-1n,Q-1n],lo=[1n,1n],n=65536n
    const g=G.settleCredit(hi,lo,n,n,n)
    eq(g.nll,same(-n*S*(Q-2n)),"large log")
    eq(g.brier,same(n*(1n-(Q-1n)**2n)),"large Brier")
    const F=price(-g.nll[0],-g.brier[0])
    const exact=G.ledger(F),batch=exact.open([hi],[lo],[n])
    ok(batch.k===G.M,"full limit")
    const ticket=batch.take(0,n)
    batch.close();ticket.settle(n,n)
    eq(exact.snapshot().available,price(0n,0n),"large debit")
    ok(G.plan([hi],[lo],[n],price(-g.nll[0]-1n,-g.brier[0])).k<G.M,"one short")
    const A32=array(32,i=>[Q-1n-BigInt(i),1n+BigInt(i)])
    const R32=array(32,i=>[Q-3n-BigInt(i),3n+BigInt(i)])
    const B=G.ledger(price(1n<<64n,1n<<84n,1n<<16n))
    const z=B.open(A32,R32,Array(32).fill(1024))
    ok(z.k===G.M,"full 32 addresses")
    const all=A32.map((_,i)=>z.take(i,1024))
    z.close()
    for(const t of all.reverse())t.settle(801,233)
    eq(B.snapshot().held,price(0n,0n,0n),"batch resolved")
  }
  for(const config of [{Q:1},{S:0},{M:-1},{Q:3.5},{S:Infinity},{M:"4"}])fails(()=>G.make(config))
  for(const bad of [[0,0],[16,1],[1,2],[1],[3,NaN],[Number.MAX_SAFE_INTEGER+1,2],[11,2.5]])
    fails(()=>tiny.choose(bad,r,start))
  fails(()=>tiny.plan([],[],[],start))
  fails(()=>tiny.plan([a],[r],[-1],start))
  fails(()=>tiny.plan([a],[r],[],start))
  fails(()=>tiny.plan([a],[r],[1],price(5,-1)))
  fails(()=>tiny.settleCredit(a,r,2,3,1))
  fails(()=>tiny.settleCredit(a,r,1,0,1))
  const z=tiny.ledger(start).open([a],[r],[2])
  fails(()=>z.take(-1));fails(()=>z.take(1));fails(()=>z.take(0,0));z.close()
  // Different comparators with zero tolerances have no common robust move.
  const unopposed=pairs(6).filter(z=>[[3,2],[4,2]].every(u=>{
    for(const [x,y] of [[0,0],[1,0],[1,1]])
      if(small.settleCredit(u,z,1,x,y).brier.some(t=>t<0n))return false
    return true
  }))
  ok(!unopposed.length,"incompatible references")
  return JSON.parse(fmt({checks,singleGrid:scalar,nestedHistograms:counts,batchGrid:group,
    settlementOrders:schedule.length,delayCases:delays,overlap,first,paths,calibration,productionActions:0}))
}
if(typeof module!=="undefined")module.exports=verify
if(typeof require!=="undefined"&&require.main===module)
  console.log(JSON.stringify(verify(require("./budget_gate.cjs"))))
