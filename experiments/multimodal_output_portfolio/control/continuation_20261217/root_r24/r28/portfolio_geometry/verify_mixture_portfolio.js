function verifyMixturePortfolio(){
"use strict";
let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m);};
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),sub=(a,b)=>add(a,[-b[0],b[1]]),mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
const eq=(a,b)=>a[0]*b[1]===b[0]*a[1],le=(a,b)=>a[0]*b[1]<=b[0]*a[1],sum=a=>a.reduce(add,Q(0));
const dot=(a,b)=>sum(a.map((x,i)=>mul(x,b[i]))),sq=x=>mul(x,x),pair=x=>x.map(String),quarter=Q(1,4);
const stats=(ys,ps)=>{const mu=dot(ys,ps),m2=dot(ys.map(sq),ps),v=sub(m2,sq(mu));return {mu,m2,variance:v,ce:sub(mu,mul(quarter,v))};};
const laws=[stats([Q(1,8)],[Q(1)]),stats([Q(0),Q(1)],[Q(1,2),Q(1,2)]),stats([Q(7,8)],[Q(1)]),stats([Q(1,4),Q(3,4)],[Q(1,4),Q(3,4)]),stats([Q(1,2)],[Q(1)])];
const mus=laws.map(x=>x.mu),m2s=laws.map(x=>x.m2),ces=laws.map(x=>x.ce);
const mix=q=>{const mu=dot(q,mus),m2=dot(q,m2s),v=sub(m2,sq(mu));return {mu,m2,variance:v,ce:sub(mu,mul(quarter,v))};};
const max=a=>a.reduce((x,y)=>le(x,y)?y:x),rho=Array(5).fill(Q(1,16)),scale=Q(11,16);
const vertices=Array.from({length:5},(_,a)=>rho.map((r,i)=>add(r,i===a?scale:Q(0))));
const vcs=vertices.map(x=>mix(x).ce),compositions=[];
function grid(prefix,left,k){if(k===1){compositions.push([...prefix,left]);return;}for(let n=0;n<=left;n++)grid([...prefix,n],left-n,k-1);}
grid([],8,5);need(compositions.length===495,"complete denominator-eight five-action grid");
for(const counts of compositions){
 const p=counts.map(n=>Q(n,8)),m=mix(p),between=stats(mus,p).variance;
 need(eq(m.ce,sub(dot(p,ces),mul(quarter,between))),"exact total-variance mixture identity");
 need(le(m.ce,max(ces)),"free mixture bounded by best component");
 const q=rho.map((r,i)=>add(r,mul(scale,p[i]))),mq=mix(q);
 need(eq(mq.ce,sub(dot(p,vcs),mul(mul(quarter,sq(scale)),between))),"exact covered-vertex identity");
 need(le(mq.ce,max(vcs)),"covered mixture bounded by best covered vertex");
 need(eq(sum(q),Q(1))&&q.every((x,i)=>le(rho[i],x)),"covered probabilities feasible");
}
need(eq(stats([Q(1,4),Q(3,4)],[Q(1,2),Q(1,2)]).ce,Q(31,64)),"unequal deterministic-mean mixture strict gap");
const individual=stats([Q(0),Q(1)],[Q(1,2),Q(1,2)]);
need(eq(individual.ce,Q(7,16)),"single anti-correlated component certainty equivalent");
const simultaneous=stats([Q(1,2),Q(1,2)],[Q(1,2),Q(1,2)]);
need(eq(simultaneous.ce,Q(1,2)),"simultaneous half allocation removes scenario risk");
need(eq(sub(simultaneous.ce,individual.ce),Q(1,16)),"strict simultaneous diversification gain");
for(let n=0;n<=16;n++){
 const w=Q(n,16),v=sub(w,Q(1,2)),actual=stats([w,sub(Q(1),w)],[Q(1,2),Q(1,2)]);
 need(eq(actual.ce,sub(Q(1,2),mul(quarter,sq(v)))),"exact simultaneous portfolio parabola");
 need(le(actual.ce,Q(1,2)),"interior half allocation global maximum");
}
const B=(y,m)=>sub(mul(add(Q(1),mul(Q(1,2),m)),y),mul(quarter,sq(y)));
for(let i=0;i<=8;i++)for(let j=0;j<=8;j++){const b=B(Q(i,8),Q(j,8));need(le(Q(0),b)&&le(b,Q(5,4)),"probability coefficient interval");}
need(eq(mul(Q(8,9),Q(5,8)),Q(5,9)),"utility total-variation Lipschitz constant");
need(eq(add(Q(1,16),Q(11,16)),Q(3,4)),"actual five-action covered vertex");
const qDistance=mul(mul(Q(2),scale),Q(1,5));
need(eq(qDistance,Q(11,40))&&eq(mul(Q(5,9),qDistance),Q(11,72)),"gap log16 bound example");
return {schema:"hepta.mixture-versus-simultaneous-resource-allocation.v1",passed:true,checks,exact_grid_points:compositions.length,fixed_action_count:5,floor:pair(Q(1,16)),residual_mass:pair(scale),component_CE:ces.map(pair),covered_vertex_CE:vcs.map(pair),examples:{unequal_mean_mixture_CE:pair(Q(31,64)),single_or_random_anticorrelated_CE:pair(individual.ce),simultaneous_half_CE:pair(simultaneous.ce),simultaneous_gain:pair(Q(1,16))},bounds:{CE_L1:pair(Q(5,8)),U_L1:pair(Q(5,9)),log16_five_action_upper:pair(Q(11,72))},scope:"Exact finite checks accompany algebraic proofs with fixed conditional laws. No common-theta optimum, media-byte averaging, native model or scientific superiority claim.",H_calls:0,model_calls:0};
}