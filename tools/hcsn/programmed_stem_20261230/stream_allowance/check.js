'use strict'
function audit(cash) {
 const check=v=>{if(!v)throw Error('failed counterexample check')}
 const U=10,K=8,m=cash(U,K)
 function all(d,s){
    if(d===1)return [[s]]
    let a=[]
    for(let v=1;v<=s-d+1;v++)for(let t of all(d-1,s-v))a.push([v,...t])
    return a
 }
 const rows=all(6,U)
 let states=0,unchanged=0,transitions=0,refusals=0
 let max=0,strict=0,witness=null
 function fail(fn){let failed=false;try{fn()}catch{failed=true}check(failed);refusals++}
 for(const p of rows)for(let C=K;C<=2*K;C++){
    let feasible=rows.filter(r=>r.every((v,i)=>BigInt(v)*BigInt(C)>=BigInt(K)*BigInt(p[i])))
    if(C===K)check(feasible.length===1)
    for(const q of rows){
       let a=m.branch(C,2*K),out=a.offer(p,q)
       states++
       check(feasible.some(r=>r.every((v,i)=>v===out[i])))
       const same=out.every((v,i)=>p[i]===v)
       if(same)unchanged++
       if(C===K)check(same)
       if(q.every((v,i)=>v*C>=p[i]*K))check(q.every((v,i)=>out[i]===v))
       let old=out.slice()
       out[0]=0
       const floor=old.map((x,i)=>Number(BigInt(x)*BigInt(C)/BigInt(p[i])))
       check(a.post(null)===Math.min(2*K,...floor))
       check(a.archive().steps===1)
       for(let y=0;y<6;y++){
          let b=m.branch(C,2*K)
          b.offer(p,q)
          check(b.post(y)===Math.min(2*K,floor[y]))
          transitions++
       }
       // The integer remainder rule gives a feasible rounding, not necessarily a discrete KL optimum.
       let div=r=>q.reduce((s,x,i)=>s+x*Math.log(x/r[i]),0)/U
       const diff=div(old)-Math.min(...feasible.map(div))
       if(diff>1e-11)strict++
       if(diff>max){max=diff;witness=[p,q,C,old]}
    }
 }
 let l=m.branch(10)
 fail(()=>l.post(null));l.offer(rows[0],rows[1])
 fail(()=>l.offer(rows[0],rows[1]))
 fail(()=>l.archive())
 fail(()=>l.post(-1))
 l.post(1)
 fail(()=>m.project(rows[0],rows[1],K-1))
 fail(()=>m.project(rows[0],rows[1].map(()=>0),K))
 fail(()=>m.branch(K,K-1))
 return {states,transitions,unchanged,refusals,strict,max,witness}
}
if(typeof module!=='undefined')module.exports=audit
