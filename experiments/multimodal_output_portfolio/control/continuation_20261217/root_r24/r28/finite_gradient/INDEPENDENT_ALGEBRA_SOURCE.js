function verifyFiniteNDULocalIdentities(){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("independent finite NDU identities: "+m);};
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>add(a,[-b[0],b[1]]);
const mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]);
const eq=(a,b)=>a[0]*b[1]===b[0]*a[1],pair=a=>a.map(String),one=Q(1);
const hpmin=Q(9,8),hppmax=Q(3,32),valueLipschitz=div(one,hpmin);
const reciprocal=mul(div(hppmax,mul(hpmin,hpmin)),valueLipschitz);
const Rchange=add(valueLipschitz,mul(Q(3,2),reciprocal));
const Dchange=add(mul(Q(3),valueLipschitz),mul(Q(5,4),reciprocal));
const b=Q(4,3),a=Q(10,9),bias2=add(mul(add(one,b),Dchange),mul(Rchange,a));
need(eq(valueLipschitz,Q(8,9)),"value inverse factor");
need(eq(reciprocal,Q(16,243)),"inverse-derivative Lipschitz");
need(eq(Rchange,Q(80,81)),"risk-ratio Lipschitz");
need(eq(Dchange,Q(668,243)),"score-coefficient Lipschitz");
need(eq(bias2,Q(5476,729)),"two-level critic-error coefficient");
need(eq(mul(a,add(one,b)),Q(70,27)),"two-level bounded-score magnitude");
// Polynomial variables are [y, mu, secondMoment]. No numerical sample is used.
const term=(e,c)=>new Map([[e.join(","),c]]);
const constant=c=>term([0,0,0],c);
function pAdd(A,B){const out=new Map(A);for(const[k,v]of B){const w=add(out.get(k)||Q(0),v);if(w[0]===0n)out.delete(k);else out.set(k,w);}return out;}
const pScale=(A,c)=>new Map([...A].map(([k,v])=>[k,mul(v,c)]).filter(([,v])=>v[0]!==0n));
const pSub=(A,B)=>pAdd(A,pScale(B,Q(-1)));
function pMul(A,B){let out=new Map();for(const[ka,a]of A)for(const[kb,b]of B){const ea=ka.split(",").map(Number),eb=kb.split(",").map(Number);out=pAdd(out,term(ea.map((x,i)=>x+eb[i]),mul(a,b)));}return out;}
const y=term([1,0,0],one),mu=term([0,1,0],one),m2=term([0,0,1],one);
const variance=pSub(m2,pMul(mu,mu));
const B=pSub(pMul(pAdd(constant(one),pScale(mu,Q(1,2))),y),pScale(pMul(y,y),Q(1,4)));
const Bbar=pSub(pMul(pAdd(constant(one),pScale(mu,Q(1,2))),mu),pScale(m2,Q(1,4)));
const centered=pSub(pSub(y,mu),pScale(pSub(pMul(pSub(y,mu),pSub(y,mu)),variance),Q(1,4)));
need(pSub(pSub(B,Bbar),centered).size===0,"exact centered probability polynomial identity");
// Scalar local CE directional derivative includes dp and dy with sum(dp)=0.
const p=[Q(1,2),Q(1,2)],ys=[Q(227,512),Q(355,512)],dp=[Q(-1),Q(1)],dy=[Q(1),Q(-2)];
const sum=a=>a.reduce(add,Q(0)),avg=sum(p.map((v,i)=>mul(v,ys[i])));
const moment=sum(p.map((v,i)=>mul(v,mul(ys[i],ys[i]))));
const dmu=sum(p.map((v,i)=>add(mul(v,dy[i]),mul(dp[i],ys[i]))));
const dm2=sum(p.map((v,i)=>add(mul(dp[i],mul(ys[i],ys[i])),mul(Q(2),mul(v,mul(ys[i],dy[i]))))));
const dCE=sub(dmu,mul(Q(1,4),sub(dm2,mul(Q(2),mul(avg,dmu)))));
const U=Q(1,2),hp=add(Q(9,8),mul(Q(3,64),mul(U,U)));
const viaA=sum(p.map((v,i)=>mul(div(mul(v,sub(one,mul(Q(1,2),sub(ys[i],avg)))),hp),dy[i])));
const viaB=sum(ys.map((v,i)=>mul(div(sub(mul(add(one,mul(Q(1,2),avg)),v),mul(Q(1,4),mul(v,v))),hp),dp[i])));
need(eq(avg,Q(291,512)),"exact fixture mean");
need(eq(sub(moment,mul(avg,avg)),Q(1,64)),"exact fixture variance");
need(eq(dCE,Q(-5,32)),"polynomial directional CE");
need(eq(viaA,Q(-104,291))&&eq(viaB,Q(64,291)),"separate dy and dp terms");
need(eq(add(viaA,viaB),div(dCE,hp))&&eq(div(dCE,hp),Q(-40,291)),"complete common-parameter derivative");
return {schema:"hepta.finite-ndu-independent-local-identities.v1",passed:true,checks,
 constants:{value_lipschitz:pair(valueLipschitz),reciprocal_hprime_lipschitz:pair(reciprocal),R_lipschitz:pair(Rchange),D_lipschitz:pair(Dchange),critic_bias_B2:pair(bias2),score_magnitude_B2:pair(mul(a,add(one,b)))},
 centered_probability_identity:"zero exact polynomial remainder in y,mu,m2",
 shared_parameter:{mean:pair(avg),variance:pair(sub(moment,mul(avg,avg))),CE_direction:pair(dCE),dy:pair(viaA),dp:pair(viaB),total:pair(div(dCE,hp))},
 qualification_scope:"algebra only; fixed-support fixed-partition smooth primitives; no native, model, provider or H execution"};
}