function independentMixtureChecks(){
"use strict";let checks=0;
function check(x,m){checks++;if(!x)throw Error("independent mixture: "+m);}
function G(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b)[a,b]=[b,a%b];return a;}
function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("positive denominator");const g=G(n,d);return[n/g,d/g];}
const A=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),M=(a,b)=>Q(a[0]*b[0],a[1]*b[1]),N=a=>[-a[0],a[1]],S=(a,b)=>A(a,N(b)),E=(a,b)=>a[0]*b[1]===b[0]*a[1],L=(a,b)=>a[0]*b[1]<=b[0]*a[1];
const sum=a=>a.reduce(A,Q(0)),dot=(a,b)=>sum(a.map((x,i)=>M(x,b[i]))),square=a=>M(a,a);
function law(ys,ps){check(E(sum(ps),Q(1)),"unit law");const u=dot(ys,ps),v=S(dot(ys.map(square),ps),square(u));return{u,v,c:S(u,M(Q(1,4),v))};}
const values=[Q(0),Q(1,4),Q(1,2),Q(1)];
const probabilities=[[Q(1,2),Q(0),Q(0),Q(1,2)],[Q(0),Q(0),Q(1),Q(0)],[Q(0),Q(1,2),Q(0),Q(1,2)]],rows=probabilities.map(p=>law(values,p)),mu=rows.map(x=>x.u),ce=rows.map(x=>x.c);
function mixture(q){const ps=values.map((_,j)=>dot(q,probabilities.map(p=>p[j])));return law(values,ps);}
const rho=[Q(1,8),Q(1,16),Q(1,4)],scale=Q(9,16),vertices=rho.map((_,a)=>rho.map((v,b)=>A(v,a===b?scale:Q(0)))),vc=vertices.map(q=>mixture(q).c);
for(let a=0;a<=6;a++)for(let b=0;b<=6-a;b++){
 const p=[Q(a,6),Q(b,6),Q(6-a-b,6)],m=mixture(p),between=S(dot(p,mu.map(square)),square(dot(p,mu)));
 check(E(m.c,S(dot(p,ce),M(Q(1,4),between))),"direct output-distribution mixture identity");
 const covered=rho.map((r,i)=>A(r,M(scale,p[i]))),c=mixture(covered);
 check(E(c.c,S(dot(p,vc),M(Q(1,4),M(square(scale),between)))),"nonuniform floors exact identity");
 check(vc.some(v=>L(c.c,v)),"covered law no better than every vertex");
}
const deterministic=law([Q(1,4),Q(3,4)],[Q(1,2),Q(1,2)]);
check(E(deterministic.c,Q(31,64)),"unequal component means exact gap");
const equalMeans=law([Q(0),Q(1),Q(1,2)],[Q(1,4),Q(1,4),Q(1,2)]);
check(E(equalMeans.c,M(Q(1,2),A(Q(7,16),Q(1,2)))),"zero between-mean penalty even when component CE differ");
const identical=law([Q(0),Q(1)],[Q(1,2),Q(1,2)]);
check(E(identical.c,Q(7,16)),"any mixture of same maximizing law remains tied");
const noSlack=rho.map((_,i)=>i===0?Q(1):Q(0));
check(E(mixture(noSlack).c,rows[0].c),"s=0 singleton semantics");
const anti=law([Q(1,2),Q(1,2)],[Q(1,2),Q(1,2)]);
check(E(anti.c,Q(1,2))&&E(S(anti.c,identical.c),Q(1,16)),"same-scenario simultaneous diversification");
const z=Q(1,16),tail=Q(1,5),s=Q(11,16),L1=M(Q(2),M(s,tail));
check(E(A(z,s),Q(3,4))&&E(M(Q(5,9),L1),Q(11,72)),"covered softmax log16 gap");
// Fixed-law condition is necessary: changing candidate output with the mixing
// control destroys the convex-law conclusion. Both endpoints pay0; midpoint pays1.
const f=p=>S(Q(1),square(S(M(Q(2),p),Q(1))));
check(E(f(Q(0)),Q(0))&&E(f(Q(1)),Q(0))&&E(f(Q(1,2)),Q(1)),"action-dependent payoff counterexample outside fixed-law hypothesis");
// Positive-definite covariance KKT: mu=(1/2,1/2), Sigma=I/4,
// lambda=1/4 yields w=(1/2,1/2), nu=7/16.
const w=[Q(1,2),Q(1,2)],nu=Q(7,16);
for(const wi of w)check(E(S(Q(1,2),M(Q(1,8),wi)),nu),"interior KKT exact stationarity");
return{schema:"hepta.mixture-portfolio-independent-peer-algebra.v1",passed:true,checks,grid_points:28,nonuniform_floors:rho.map(x=>x.map(String)),residual_mass:scale.map(String),fixed_law_counterexample:{endpoint_payoffs:["0","0"],interior_payoff:"1",outside_theorem:true},calls:{H:0,models:0},scope:"Independent direct marginal enumeration and edge-case checks; universal conclusions use the reviewed algebra."};
}
