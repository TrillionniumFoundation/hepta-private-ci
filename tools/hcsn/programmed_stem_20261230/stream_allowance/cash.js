'use strict'
// Deterministic small integer probability simplex. No score labels passed into project().
function cash(units=1048576,scale=1048576,solver=null) {
 const U=units,K=scale
 const need=x=>{if(!x)throw Error('invalid probability ledger')}
 const sum=a=>a.reduce((x,y)=>x+y,0)
 const index=[0,1,2,3,4,5]
 need(Number.isSafeInteger(U)&&Number.isSafeInteger(K)&&U>=6&&K>=1&&Math.max(U,K)<=2**21)
 function valid(p){
   need(p.length===6&&p.every(v=>Number.isInteger(v)&&v>0)&&sum(p)===U)
 }
 function allocate(v,remaining,active,out){
    const z=sum(active.map(i=>v[i]))
    need(z>0)
    let free=remaining
    for(const i of active){
       const a=Math.floor(v[i]*remaining/z)
       out[i]+=a;free-=a
    }
    const residual=i=>v[i]*remaining%z
    const order=active.slice().sort((i,j)=>residual(j)-residual(i)||i-j)
    need(free>=0&&free<active.length)
    for(let j=0;j<free;j++)out[order[j]]++
    valid(out)
    return out
 }
 function simplex(v){
    const z=sum(v)
    need(v.length===6&&v.every(x=>Number.isFinite(x)&&x>0)&&Math.abs(z-1)<1e-9)
    return allocate(v,U-6,index,Array(6).fill(1))
 }
 function project(p,q,C){
    valid(p);valid(q)
    need(Number.isInteger(C)&&K<=C&&C<=2*K)
    if(C===K)return p.slice()
    let lower=p.map(x=>Math.floor((x*K+C-1)/C))
    let active=index
    let r=Array(6).fill(0),remaining=U
    for(let round=0;round<6;round++){
       const z=sum(active.map(i=>q[i]))
       const clamped=active.filter(i=>remaining*q[i]<z*lower[i])
       if(!clamped.length)break
       need(clamped.length<active.length)
       for(let i of clamped){r[i]=lower[i];remaining-=lower[i]}
       active=active.filter(i=>r[i]===0)
    }
    const ans=allocate(q,remaining,active,r)
    need(ans.every((x,i)=>x>=lower[i]&&x*C>=p[i]*K))
    return solver?solver.optimize(ans,p,q,C,K).x:ans
 }
 function branch(initial,limit=initial){
    need(Number.isInteger(initial)&&Number.isInteger(limit)&&K<=initial&&initial<=limit&&limit<=2*K)
    let C=initial,pending=null,version=0,record=[]
    function offer(base,candidate){
       need(!pending)
       let p=base.slice(),r=project(p,candidate,C)
       pending={p,r}
       return r.slice()
    }
    function post(y){
       need(pending&&(y===null||Number.isInteger(y)&&y>=0&&y<6))
       const {p,r}=pending
       const next=i=>Math.floor(C*r[i]/p[i])
       const after=Math.min(limit,y===null?Math.min(...index.map(next)):next(y))
       need(after>=K)
       pending=null
       record.push({old:C,next:after})
       C=after;version++
       return C
    }
    function archive(){
       need(!pending)
       const snapshot={C,steps:record.length,version}
       // Never restore a spent balance to the live trajectory.
       let b=C
       for(let j=record.length-1;j>=0;j--){
          need(record[j].next===b);b=record[j].old
       }
       need(b===initial)
       return snapshot
    }
    return {offer,post,archive,get value(){return C}}
 }
 return {simplex,branch,project,U,K}
}
if(typeof module!=='undefined')module.exports=cash
