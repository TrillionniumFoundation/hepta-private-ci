'use strict'
function confirm(cash,solver){
 const {optimize,cmp}=solver
 const check=x=>{if(!x)throw Error('exact certificate')}
 const U=13,K=8,m=cash(U,K)
 const p=[2,2,3,4,1,1],q=[1,2,1,1,5,3],C=14,r=m.project(p,q,C)
 const size=(x,q)=>x.reduce((v,a,j)=>v*BigInt(a)**BigInt(q[j]),1n)
 const fit=optimize(r,p,q,C,K)
 check(size(r,q)===11664n&&size(fit.x,q)===12288n)
 let compared=0
 for(let a=1;a<=20;a++)for(let b=1;b<=20;b++)for(let w=1;w<=16;w++)for(let v=1;v<=16;v++){
    let A=BigInt(a+1)**BigInt(w)*BigInt(b)**BigInt(v)
    let B=BigInt(b+1)**BigInt(v)*BigInt(a)**BigInt(w)
    check(cmp(a,w,b,v)===(A===B?0:A>B?1:-1));compared++
 }
 const probes=[]
 for(let a of [20,200,2000,20000,200000,1000000]){
    let flag=cmp(a,2*a+1,a+1,2*a+3)
    check(flag===1)
    probes.push([a,flag])
 }
 let samples=0,better=0,moves=0,steps=0
 function all(d,s){
   if(d===1)return [[s]]
   let out=[]
   for(let a=1;a<=s-d+1;a++)for(let tail of all(d-1,s-a))out.push([a,...tail])
   return out
 }
 let seed=247
 const pick=n=>{seed=(1664525*seed+1013904223)>>>0;return seed%n}
 for(let n=11;n<=16;n++){
    const row=all(6,n),z=cash(n,K)
    for(let j=0;j<360;j++){
       let p=row[pick(row.length)],q=row[pick(row.length)],C=K+pick(K+1)
       let base=z.project(p,q,C)
       let {x,moves:m}=optimize(base,p,q,C,K)
       check(x.every((a,i)=>a*C>=p[i]*K)&&x.reduce((a,b)=>a+b,0)===n)
       let val=size(x,q)
       for(let y of row)if(y.every((a,i)=>a*C>=p[i]*K)){
          check(size(y,q)<=val);steps++
       }
       if(m){check(val>size(base,q));better++}
       samples++;moves=Math.max(moves,m)
    }
 }
 return {compared,probes,samples,better,steps,maxMoves:moves,witness:{p,q,C,K,r,fit,old:String(size(r,q)),best:String(size(fit.x,q))}}
}
module.exports=confirm
