"use strict"
// Two nested Bernoulli horizons. Scores and cumulative budgets are integers.
// A single fixed P can cross a calibration bin. Search count, never cross-bin k.
function make(opts={}){
  const check=(x,m)=>{if(!x)throw Error(m)}
  function nat(x){
    check(typeof x==="bigint"||Number.isSafeInteger(x),"exact integer")
    const a=BigInt(x);check(a>=0n,"negative amount");return a
  }
  const Q=nat(opts.Q===undefined?1n<<32n:opts.Q),S=nat(opts.S===undefined?1n<<20n:opts.S)
  check(Q>=2n&&S>0n,"scale")
  const min=(a,b)=>a<b?a:b,max=(a,b)=>a>b?a:b
  const map=(n,f)=>Array.from({length:n},(_,i)=>f(i)),pair=f=>map(2,f)
  const size=1<<10,zeros=()=>pair(()=>Array(size).fill(0n))
  const freeze=x=>{
    if(x&&typeof x==="object"&&!Object.isFrozen(x)){
      Object.values(x).forEach(freeze);Object.freeze(x)
    }
    return x
  }
  function read(v){
    check(Array.isArray(v)&&v.length===2,"pair")
    return pair(i=>nat(v[i]))
  }
  function prob(v){
    const z=read(v)
    check(Q>z[0]&&z[0]>=z[1]&&z[1]>0n,"nested probability")
    return z
  }
  function tilt(a,r,k,m=4096n){
    a=prob(a);r=prob(r);k=nat(k);m=nat(m);check(m>0n&&k<=m,"tilt")
    return freeze(pair(h=>((m-k)*a[h]+k*r[h])/m))
  }
  const funds=()=>({nll:[0n,0n],brier:[0n,0n]})
  const fields=["nll","brier"]
  const floor=(x,d)=>x<0n?-((-x+d-1n)/d):x/d
  const bin=x=>Number(10n*x/Q)
  const cache=new Map()
  function index(a,p){
    const i=bin(a),j=bin(p),key=i*10+j
    if(!cache.has(key))cache.set(key,Uint8Array.from({length:size},(_,s)=>((s>>i)&1)*2+((s>>j)&1)))
    return cache.get(key)
  }
  function coord(a,p){
    const d=p-a,e=p+a
    const nll=[floor(-S*d,Q-p),floor(S*d,p)]
    const brier=[-d*e,d*(2n*Q-e)]
    const cases=map(4,c=>{
      const u=c&2?1n:-1n,v=c&1?1n:-1n
      const base=v*p-u*a,diff=Q*(u-v),pending=base+max(0n,diff)
      return {base,diff,pending,quota:max(0n,pending)}
    })
    return {nll,brier,cases,code:index(a,p)}
  }
  function describe(A,P,C,pool){
    check(Array.isArray(A)&&A.length&&Array.isArray(P)&&A.length===P.length,"addresses")
    if(!pool)check(Array.isArray(C)&&C.length===A.length,"capacities")
    const rows=map(A.length,i=>{
      const a=prob(A[i]),p=prob(P[i])
      return {a,p,v:pair(h=>coord(a[h],p[h])),m:pool?1n:nat(C[i])}
    })
    const cost=funds(),dual=zeros()
    for(const {m,v} of rows)if(m)for(let h=0;h<2;h++){
      const r=v[h]
      for(const f of fields){
        const charge=-min(...r[f])
        cost[f][h]=pool?max(cost[f][h],charge):cost[f][h]+m*charge
      }
      for(let s=0;s<size;s++){
        const spend=r.cases[r.code[s]].quota
        dual[h][s]=pool?max(dual[h][s],spend):dual[h][s]+m*spend
      }
    }
    return {rows,cost,dual}
  }
  function ledger(b){
    check(b&&typeof b==="object","budget")
    const free={nll:read(b.nll),brier:read(b.brier)},cap=read(b.ece),held=funds()
    // booked includes not-yet-issued capacity. sent contains only issued terms.
    const booked=zeros(),sent=zeros(),peak=a=>a.reduce(max,0n)
    function snapshot(){
      const available=funds(),reserved=funds(),actual=funds()
      for(const f of fields)for(let h=0;h<2;h++){
        available[f][h]=free[f][h];reserved[f][h]=held[f][h]
        actual[f][h]=free[f][h]+held[f][h]
      }
      available.ece=pair(h=>cap[h]-peak(booked[h]))
      actual.ece=pair(h=>cap[h]-peak(sent[h]))
      reserved.ece=pair(h=>actual.ece[h]-available.ece[h])
      return freeze({available,held:reserved,actual})
    }
    function limit(z,bound){
      let n=nat(bound)
      for(let h=0;h<2;h++){
        for(const f of fields){
          const d=z.cost[f][h]
          if(d)n=min(n,free[f][h]/d)
        }
        for(let s=0;s<size&&n;s++){
          const d=z.dual[h][s]
          if(d)n=min(n,(cap[h]-booked[h][s])/d)
        }
      }
      return n
    }
    function maxCopies(A,P,C,bound){return limit(describe(A,P,C,false),bound)}
    function maxCount(a,p,bound){return maxCopies([a],[p],[1n],bound)}
    function maxShared(A,P,bound){return limit(describe(A,P,null,true),bound)}
    function start(z,n,pool){
      check(limit(z,n)===n,"insufficient reserve")
      const {rows,cost,dual}=z
      const reserve=funds()
      const old=pair(h=>peak(booked[h]))
      for(let h=0;h<2;h++){
        for(const f of fields){
          const d=n*cost[f][h]
          reserve[f][h]=d;free[f][h]-=d;held[f][h]+=d
        }
        for(let s=0;s<size;s++)booked[h][s]+=n*dual[h][s]
      }
      reserve.ece=pair(h=>peak(booked[h])-old[h])
      let remaining=n,closed=false,used=false
      // Convert an unissued quota to a real pending prediction, or remove it.
      function move(i,t,issue){
        if(!t)return
        for(let h=0;h<2;h++){
          const r=i===null?null:rows[i].v[h]
          for(const f of fields){
            const local=r?-min(...r[f]):0n
            const old=pool?cost[f][h]:local
            const release=t*(old-(issue?local:0n))
            held[f][h]-=release;free[f][h]+=release
          }
          for(let s=0;s<size;s++){
            const w=r?r.cases[r.code[s]]:null
            const prior=pool?dual[h][s]:w.quota
            const next=issue?w.pending:0n
            booked[h][s]+=t*(next-prior)
            sent[h][s]+=t*next
          }
        }
      }
      function take(i,request=1n){
        check(!closed,"batch closed")
        check(Number.isSafeInteger(i)&&i>=0&&i<rows.length,"address")
        const amount=nat(request);check(amount>0n,"empty request")
        const row=rows[i],t=min(amount,pool?remaining:row.m)
        used=true
        if(pool)remaining-=t;else row.m-=t
        move(i,t,true)
        let pending=t>0n
        // N can include overflow assigned to the reference. Unknown selected
        // hits are optimized over every subset of size t, not imputed.
        function settleRange(N,X,Y){
          check(pending,"empty or settled ticket")
          N=nat(N);X=nat(X);Y=nat(Y)
          check(N>=t&&N>=X&&X>=Y,"label counts")
          const gain=funds(),bounds=[]
          for(let h=0;h<2;h++){
            const r=row.v[h],hits=h===0?X:Y
            const lo=max(0n,hits+t-N),hi=min(hits,t)
            bounds.push([lo,hi])
            for(const f of fields){
              const [u,v]=r[f]
              const g=t*u+(v-u)*(v<u?hi:lo)
              gain[f][h]=g
              const d=-t*min(u,v)
              held[f][h]-=d;free[f][h]+=d+g
            }
            for(let s=0;s<size;s++){
              const w=r.cases[r.code[s]]
              const update=t*(w.base-w.pending)+w.diff*(w.diff>0n?hi:lo)
              booked[h][s]+=update;sent[h][s]+=update
            }
          }
          pending=false
          return freeze({...gain,bounds})
        }
        function settle(x,y){return settleRange(t,x,y)}
        return freeze({a:row.a,p:t?row.p:row.a,n:t,overflow:amount-t,settle,settleRange})
      }
      // Retrospective aggregate-only close. Do not invent the addresses
      // or labels of the first arrivals. Cannot mix this with observed take().
      function settleWindow(counts){
        check(!closed&&!used,"requires untouched batch")
        check(Array.isArray(counts)&&counts.length===rows.length,"window shape")
        const hist=map(rows.length,i=>{
          const a=counts[i]
          check(Array.isArray(a)&&a.length===3,"row")
          const N=nat(a[0]),X=nat(a[1]),Y=nat(a[2])
          check(N>=X&&X>=Y,"window labels")
          return {N,X,Y}
        })
        const total=hist.reduce((s,v)=>s+v.N,0n)
        const t=pool?min(n,total):hist.reduce((s,v,i)=>s+min(rows[i].m,v.N),0n)
        const desc=(a,b)=>a[0]===b[0]?0:a[0]>b[0]?-1:1
        // Labeled counts of each value. For local caps fill independently;
        // for a shared cap choose over the union of all address classes.
        function extreme(values,high){
          function fill(items,k){
            items.sort(high?desc:(a,b)=>desc(b,a))
            let answer=0n
            for(const [u,count] of items){
              if(!k)break
              const r=min(k,count);answer+=u*r;k-=r
            }
            return answer
          }
          if(pool)return fill(values.flat(),t)
          return values.reduce((s,items,i)=>s+fill(items,min(hist[i].N,rows[i].m)),0n)
        }
        const miss=rows.map(({a,p},i)=>{
          const {N,X,Y}=hist[i],d=pair(h=>BigInt(Number(2n*p[h]>=Q)-Number(2n*a[h]>=Q)))
          return [[d[0]+d[1],N-X],[-d[0]+d[1],X-Y],[-d[0]-d[1],Y]]
        })
        const extraMiss=[extreme(miss,false),extreme(miss,true)]
        const gain=funds(),support=zeros()
        for(let h=0;h<2;h++){
          const optimize=(values,high)=>extreme(rows.map(({v},i)=>{
            const [a,b]=values(v[h]),r=hist[i],hits=h?r.Y:r.X
            return [[a,r.N-hits],[b,hits]]
          }),high)
          for(const f of fields)gain[f][h]=optimize(r=>r[f],false)
          for(let s=0;s<size;s++)support[h][s]=optimize(r=>{
            const u=r.cases[r.code[s]];return [u.base,u.base+u.diff]
          },true)
        }
        closed=true
        for(let h=0;h<2;h++){
          for(const f of fields){
            const amount=n*cost[f][h]
            held[f][h]-=amount;free[f][h]+=amount+gain[f][h]
          }
          for(let s=0;s<size;s++){
            const d=support[h][s]
            booked[h][s]+=d-n*dual[h][s];sent[h][s]+=d
          }
        }
        return freeze({n:t,overflow:total-t,extraMiss,...gain})
      }
      function close(){
        check(!closed,"batch closed")
        closed=true
        if(pool)move(null,remaining,false)
        else rows.forEach((r,i)=>move(i,r.m,false))
        return snapshot()
      }
      return freeze({reserve,take,close,settleWindow})
    }
    function open(A,P,C){return start(describe(A,P,C,false),1n,false)}
    function openShared(A,P,K){return start(describe(A,P,null,true),nat(K),true)}
    function support(){return freeze({booked:booked.map(v=>v.slice()),sent:sent.map(v=>v.slice())})}
    return freeze({open,openShared,maxCount,maxShared,maxCopies,snapshot,support})
  }
  return freeze({Q,S,make,tilt,ledger})
}
if(typeof module!=="undefined")module.exports=make()
