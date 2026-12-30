'use strict'
const D=[0,1,2,3,4,5],ALL=63,PAIR=3
const check=x=>{if(!x)throw Error('invalid support projection')}
const plus=a=>a.reduce((s,v)=>s+v,0)
const top=a=>a.indexOf(Math.max(...a))
const ceil=(a,b)=>Math.floor((a+b-1)/b)
const inside=mask=>D.filter(i=>((mask>>i)&1)===1)
function valid(p){
 check(Array.isArray(p)&&p.length===6&&D.every(i=>Object.hasOwn(p,i)&&Number.isSafeInteger(p[i])&&p[i]>0))
 const z=plus(p)
 check(z>=6&&z<=2**21)
 return z
}
// The support is a caller-proved, nonempty subset of the six class indices.
// The projection has no label, score or program-source argument.
function project(p,mask=ALL){
 const U=valid(p)
 check(Number.isInteger(mask)&&mask>=1&&mask<=ALL)
 if(mask===ALL)return {x:p.slice(),num:1,den:1,tail:0,free:0}
 const S=inside(mask),T=U-6+S.length
 const pivot=S.reduce((a,i)=>p[i]>p[a]?i:a,S[0])
 const free=T-plus(S.map(i=>p[i]))
 let num=1,den=1
 for(const i of S){
  let a=p[i],b=T+1
  while(a+1<b){
   const m=Math.floor((a+b)/2)
   let needed=0
   for(const j of S)needed+=ceil(m*p[j],p[i])
   if(needed<=T)a=m;else b=m
  }
  if(a*den>num*p[i]){num=a;den=p[i]}
 }
 let x=Array(6).fill(1)
 for(const i of S)x[i]=ceil(p[i]*num,den)
 let tail=U-plus(x)
 check(tail>=0&&tail<S.length)
 x[pivot]+=tail
 check(valid(x)===U&&S.every(i=>x[i]>=p[i]&&x[i]*den>=p[i]*num))
 check(S.some(i=>x[i]*den===p[i]*num))
 check(!S.includes(top(p))||top(p)===top(x))
 return {x,num,den,tail,free}
}
// A lower-compute feasible comparator. May improve only one supported class.
function direct(p,mask=ALL){
 const U=valid(p)
 check(Number.isInteger(mask)&&mask>=1&&mask<=ALL)
 const S=inside(mask),x=p.map((a,i)=>S.includes(i)?a:1)
 let j=S.reduce((a,i)=>p[i]>p[a]?i:a,S[0])
 x[j]+=U-plus(x)
 return x
}
function typed(numberOfOperands,admitted=false){
 check(Number.isInteger(numberOfOperands)&&numberOfOperands>=0&&numberOfOperands<=2&&typeof admitted==='boolean')
 return admitted&&numberOfOperands===2?PAIR:ALL
}
// Shadow an existing cash() branch. The account uses the original, unfiltered offer for settlement.
function shadow(m,initial=m.K,limit=initial){
 const account=m.branch(initial,limit)
 let pending=null,breach=false
 function offer(p,q,mask=ALL){
  check(!breach&&!pending&&valid(p)===m.U&&valid(q)===m.U&&Number.isInteger(mask)&&mask>=1&&mask<=ALL)
  const old=account.offer(p,q),r=project(old,mask)
  pending={mask}
  return {x:r.x,control:old,num:r.num,den:r.den,free:r.free}
 }
 function post(y=null){
  check(!breach&&pending&&(y===null||(Number.isInteger(y)&&y>=0&&y<6)))
  if(y!==null&&!((pending.mask>>y)&1)){breach=true;throw Error('support violated')}
  const v=account.post(y)
  pending=null
  return v
 }
 function archive(){check(!breach&&!pending);return account.archive()}
 return {offer,post,archive,get value(){return account.value}}
}
module.exports={project,direct,typed,shadow,top,inside,ALL,PAIR}
