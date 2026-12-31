"use strict"
// A reference-relative ledger. All probabilities and loss credits are integers.
// No labels enter planning. A caller must supply a real bound on its exposure.
function make(opts={}){
  function check(x,msg){if(!x)throw new Error(msg)}
  function int(x){
    check(typeof x==="bigint"||Number.isSafeInteger(x),"exact integer required")
    return BigInt(x)
  }
  const nat=x=>{const a=int(x);check(a>=0n,"negative amount");return a}
  const Q=nat(opts.Q===undefined?1n<<32n:opts.Q)
  const S=nat(opts.S===undefined?1n<<20n:opts.S)
  const M=nat(opts.M===undefined?4096n:opts.M)
  check(Q>=2n&&S>0n&&M>0n,"scale")
  const map=(n,fn)=>Array.from({length:n},(_,i)=>fn(i))
  const pair=fn=>map(2,fn),abs=x=>x<0n?-x:x,max=(a,b)=>a>b?a:b
  function read(v){
    check(Array.isArray(v)&&v.length===2,"two coordinates")
    return pair(i=>nat(v[i]))
  }
  function probability(v){
    const x=read(v)
    check(x[0]<Q&&x[0]>=x[1]&&x[1]>0n,"ordered open probabilities")
    return x
  }
  const freeze=v=>{
    if(v&&typeof v==="object"&&!Object.isFrozen(v)){
      for(const x of Object.values(v))freeze(x)
      Object.freeze(v)
    }
    return v
  }
  function grant(nll,brier,ece){
    return ece===undefined?{nll,brier}:{nll,brier,ece}
  }
  function budget(v){
    check(v&&typeof v==="object","budget required")
    return grant(read(v.nll),read(v.brier),v.ece===undefined?undefined:read(v.ece))
  }
  const bin=x=>Number(10n*x/Q)
  const floor=(n,d)=>n>=0n?n/d:-((-n+d-1n)/d)
  function credit(a,p,y){
    if(!y){a=Q-a;p=Q-p}
    return [floor(S*(p-a),p),(p-a)*(2n*Q-p-a)]
  }
  function charge(a,p){
    const r=credit(a,p,p<a)
    return [-r[0],-r[1]]
  }
  function receipts(a,p,n,x,y){
    check(n>=x&&x>=y&&y>=0n,"non-nested labels")
    const sums=pair(h=>{
      const hits=h===0?x:y,yes=credit(a[h],p[h],true),no=credit(a[h],p[h],false)
      return pair(i=>hits*yes[i]+(n-hits)*no[i])
    })
    return grant(pair(h=>sums[h][0]),pair(h=>sums[h][1]))
  }
  function settleCredit(a,p,n,x,y){
    return receipts(probability(a),probability(p),nat(n),nat(x),nat(y))
  }
  // Each bin stores committed signed displacement, and negative/positive
  // displacement still possible from issued quotas but not yet predicted.
  const bins=()=>pair(()=>map(10,()=>[0n,0n,0n]))
  function shift(tmp,a,p,m,issue=false){
    for(let h=0;h<2;h++){
      const row=tmp[h][bin(a[h])],d=(p[h]-a[h])*m
      if(issue)row[0]+=d
      row[d<0n?1:2]+=issue?-d:d
    }
  }
  const risk=(t,h)=>t[h].reduce((s,[v,l,u])=>s+max(abs(v+l),abs(v+u)),0n)
  const spent=(t,h)=>t[h].reduce((s,[v])=>s+abs(v),0n)
  function ledger(initial){
    const cap=budget(initial),track=cap.ece!==undefined
    let intervals=bins()
    const free=grant(cap.nll.slice(),cap.brier.slice())
    const held=grant([0n,0n],[0n,0n])
    const fields=["nll","brier"]
    function snapshot(){
      const result={available:{},held:{},actual:{}}
      for(const f of fields){
        result.available[f]=free[f].slice()
        result.held[f]=held[f].slice()
        result.actual[f]=pair(h=>free[f][h]+held[f][h])
      }
      if(track){
        result.available.ece=pair(h=>cap.ece[h]-risk(intervals,h))
        result.held.ece=pair(h=>risk(intervals,h)-spent(intervals,h))
        result.actual.ece=pair(h=>cap.ece[h]-spent(intervals,h))
      }
      return freeze(result)
    }
    function prepare(A,R,C){
      check(Array.isArray(A)&&A.length&&Array.isArray(R)&&Array.isArray(C)&&
        A.length===R.length&&C.length===A.length,"batch shape")
      const a=map(A.length,i=>probability(A[i])),r=map(A.length,i=>probability(R[i]))
      const m=map(A.length,i=>nat(C[i]))
      const prev=track?pair(h=>risk(intervals,h)):null
      function test(k){
        const tmp=track?intervals.map(v=>v.map(row=>row.slice())):null
        const reserve=grant([0n,0n],[0n,0n])
        const p=[]
        for(let i=0;i<a.length;i++){
          const candidate=pair(h=>m[i]===0n?a[i][h]:((M-k)*a[i][h]+k*r[i][h])/M)
          for(let h=0;h<2;h++){
            if(track&&bin(a[i][h])!==bin(candidate[h]))return null
            const [n,b]=charge(a[i][h],candidate[h])
            reserve.nll[h]+=m[i]*n
            reserve.brier[h]+=m[i]*b
            if(reserve.nll[h]>free.nll[h]||reserve.brier[h]>free.brier[h])return null
          }
          if(track)shift(tmp,a[i],candidate,m[i])
          p.push(candidate)
        }
        if(track){
          const worst=pair(h=>risk(tmp,h))
          if(worst.some((v,h)=>v>cap.ece[h]))return null
          reserve.ece=pair(h=>worst[h]-prev[h])
        }
        return {p,reserve,tmp}
      }
      let lo=0n,hi=M+1n,best=test(0n)
      check(best,"invalid existing ledger")
      while(hi-lo>1n){
        const k=(lo+hi)/2n,z=test(k)
        if(z){lo=k;best=z}else hi=k
      }
      return {a,m,tmp:best.tmp,decision:freeze({k:lo,p:best.p,reserve:best.reserve})}
    }
    function plan(A,R,C){return prepare(A,R,C).decision}
    function open(A,R,C){
      const {a,m,tmp,decision}=prepare(A,R,C)
      const {p,reserve}=decision
      for(const f of fields)for(let h=0;h<2;h++){
        free[f][h]-=reserve[f][h];held[f][h]+=reserve[f][h]
      }
      if(track)intervals=tmp
      let closed=false
      function release(i,n,gain){
        for(let h=0;h<2;h++){
          const z=charge(a[i][h],p[i][h])
          for(let j=0;j<2;j++){
            const f=fields[j],d=n*z[j]
            held[f][h]-=d
            free[f][h]+=d+(gain?gain[f][h]:0n)
          }
        }
      }
      function take(i,count=1n){
        check(!closed,"batch closed")
        check(Number.isSafeInteger(i)&&i>=0&&i<a.length,"address")
        const requested=nat(count)
        check(requested>0n,"empty request")
        const n=requested<m[i]?requested:m[i],overflow=requested-n
        m[i]-=n
        if(track)shift(intervals,a[i],p[i],n,true)
        let pending=n>0n
        function settle(x,y){
          check(pending,"empty or settled ticket")
          const gain=receipts(a[i],p[i],n,nat(x),nat(y))
          pending=false;release(i,n,gain)
          return freeze(gain)
        }
        return freeze({n,overflow,p:n?p[i]:a[i],a:a[i],settle})
      }
      function close(){
        check(!closed,"batch closed")
        closed=true
        for(let i=0;i<a.length;i++)if(m[i]){
          if(track){
            for(let h=0;h<2;h++){
              const d=(p[i][h]-a[i][h])*m[i]
              intervals[h][bin(a[i][h])][d<0n?1:2]-=d
            }
          }
          release(i,m[i],null)
        }
        return snapshot()
      }
      return freeze({...decision,take,close})
    }
    return freeze({plan,open,snapshot})
  }
  function plan(A,R,C,funds){return ledger(funds).plan(A,R,C)}
  function choose(a,r,funds){
    const z=plan([a],[r],[1n],funds)
    return freeze({...z,p:z.p[0]})
  }
  return freeze({Q,S,M,plan,choose,ledger,settleCredit,make})
}
if(typeof module!=="undefined")module.exports=make()
