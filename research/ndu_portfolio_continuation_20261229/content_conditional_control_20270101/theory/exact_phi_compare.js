"use strict";
/* Exact ordering of two finite-law Phi values from rational moments.
   No inverse H, floating sqrt, model, file access or owner capability.
   This arithmetic helper does not authenticate a law or a cost contract. */
function exactPhiCompare(meanA, varianceA, meanB, varianceB, beta) {
  const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const r=a%b;a=b;b=r;}return a;};
  const f=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive denominator required");const g=gcd(n,d);return {n:n/g,d:d/g};};
  const get=x=>{if(!x||typeof x!=="object"||typeof x.n!=="string"||typeof x.d!=="string"||x.n.length>512||x.d.length>512||!/^(-?[1-9][0-9]*|0)$/.test(x.n)||!/^[1-9][0-9]*$/.test(x.d))throw Error("bounded canonical rational strings required");return f(x.n,x.d);};
  const add=(x,y)=>f(x.n*y.d+y.n*x.d,x.d*y.d);
  const sub=(x,y)=>f(x.n*y.d-y.n*x.d,x.d*y.d);
  const mul=(x,y)=>f(x.n*y.n,x.d*y.d);
  const cmp=(x,y)=>{const z=x.n*y.d-y.n*x.d;return z<0n?-1:z>0n?1:0;};
  const sign=x=>cmp(x,f(0));
  let ma=get(meanA),mb=get(meanB),va=get(varianceA),vb=get(varianceB),be=get(beta);
  if(sign(va)<0||sign(vb)<0||sign(be)<0)throw Error("variance and beta must be nonnegative");
  const dm=sub(ma,mb);
  if(sign(be)===0||cmp(va,vb)===0)return sign(dm);
  let reverse=1;
  if(cmp(va,vb)<0){[ma,mb]=[mb,ma];[va,vb]=[vb,va];reverse=-1;}
  const delta=sub(ma,mb);
  if(sign(delta)<=0)return -reverse;
  const d=f(delta.n*be.d,delta.d*be.n);
  const a=add(f(1),va),b=add(f(1),vb);
  const d2=mul(d,d),e=sub(sub(a,b),d2);
  if(sign(e)<=0)return reverse;
  const comparisonPolynomial=sub(mul(mul(f(4),d2),b),mul(e,e));
  const order=sign(comparisonPolynomial);
  return order===0?0:reverse*order;
}
if(typeof module!=="undefined") module.exports=exactPhiCompare;
