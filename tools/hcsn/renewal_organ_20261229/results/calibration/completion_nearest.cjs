'use strict'
// Integer nearest and furthest TV witnesses when missing labels are unconstrained.
// Each count vector uses sample denominator n, each forecast uses denominator sum(a).
const sum=x=>x.reduce((s,v)=>s+v,0n)
const pos=x=>x<0n?0n:x
function check(q,why){if(!q)throw Error(why)}
function solve(n,k,a){
 check(typeof n==='bigint'&&n>0n&&Array.isArray(k)&&Array.isArray(a)&&k.length&&a.length===k.length,'shape')
 for(const x of [...k,...a])check(typeof x==='bigint'&&x>=0n,'count')
 let m=n-sum(k),d=sum(a)
 check(m>=0n&&d>0n,'mass')
 let u=k.map((x,i)=>n*a[i]-d*x),dc=sum(u.map(x=>pos(-x)))
 let y=u.map(x=>pos(x)/d),r=u.map(x=>pos(x)%d)
 let z=sum(y),extra=pos(m-z)
 if(z>m){
   let b=m
   y=y.map(v=>{let x=b<v?b:v;b-=x;return x})
 }else{
   const order=r.map((_,i)=>i).sort((i,j)=>r[i]>r[j]?-1:r[i]<r[j]?1:i-j)
   check(extra<BigInt(k.length),'remainder count')
   for(let j=0;j<Number(extra);j++)y[order[j]]++
 }
 const nearest=k.map((x,i)=>x+y[i])
 const tv=t=>sum(t.map((x,i)=>pos(x*d-n*a[i])))
 let lo=tv(nearest),gains=u.map(x=>pos(m*d-pos(x)))
 let mx=gains.reduce((j,v,i)=>v>gains[j]?i:j,0)
 const furthest=k.map((x,i)=>x+(i===mx?m:0n)),hi=tv(furthest)
 let K=BigInt(k.length)
 check(sum(nearest)===n&&sum(furthest)===n&&nearest.every((v,i)=>v>=k[i]),'completion')
 check(hi===dc+gains[mx]&&hi>=lo&&lo>=dc,'extreme')
 check((lo-dc)*K<=extra*((K-extra)*d-dc)||extra===0n&&lo===dc,'gap')
 return {n,d,k,a,m,dc,lo,hi,den:n*d,nearest,furthest,extra}
}
module.exports={solve}
