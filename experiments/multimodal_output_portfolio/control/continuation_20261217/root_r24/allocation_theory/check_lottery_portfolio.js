function checkLotteryPortfolio(){
"use strict";
const checks=[];function ok(name,c){if(!c)throw Error(name);checks.push(name);}
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;}
function R(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
const z=R(0),one=R(1),add=(a,b)=>R(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>R(a[0]*b[0],a[1]*b[1]),div=(a,b)=>R(a[0]*b[1],a[1]*b[0]),sq=a=>mul(a,a),sum=a=>a.reduce(add,z),cmp=(a,b)=>{const d=a[0]*b[1]-b[0]*a[1];return d<0n?-1:d>0n?1:0;},eq=(a,b)=>cmp(a,b)===0,P=a=>a.map(String);
function ce(values,weights){ok("normalized finite lottery "+checks.length,eq(sum(weights),one)&&weights.every(w=>cmp(w,z)>=0));const mean=sum(values.map((v,j)=>mul(v,weights[j]))),second=sum(values.map((v,j)=>mul(sq(v),weights[j]))),variance=sub(second,sq(mean));return{mean,second,variance,rhs:sub(mean,div(variance,R(4)))};}
// Polynomial proof of the Jensen gap. Every coefficient is BigInt.
const clean=p=>new Map([...p].filter(([,n])=>n!==0n)),C=n=>new Map([["",BigInt(n)]]),X=n=>new Map([[n,1n]]);
const pa=(p,q)=>{const r=new Map(p);for(const[k,v]of q)r.set(k,(r.get(k)??0n)+v);return clean(r);};
const pm=(p,q)=>{const r=new Map();for(const[k,a]of p)for(const[l,b]of q){const j=[...k.split(" ").filter(Boolean),...l.split(" ").filter(Boolean)].sort().join(" ");r.set(j,(r.get(j)??0n)+a*b);}return clean(r);};
const ps=(p,q)=>pa(p,pm(C(-1),q));
const t=X("t"),x=X("x"),y=X("y"),ot=ps(C(1),t),mix=pa(pm(t,x),pm(ot,y));
const gap=ps(pa(pm(t,pm(x,x)),pm(ot,pm(y,y))),pm(mix,mix)),expected=pm(pm(t,ot),pm(ps(x,y),ps(x,y)));
ok("formal Jensen gap t(1-t)(x-y)^2",ps(gap,expected).size===0);
const floor=R(1,16),residual=R(11,16),vertices=Array.from({length:5},(_,j)=>Array.from({length:5},(_,k)=>j===k?R(3,4):floor));
for(const[j,v]of vertices.entries())ok("coverage vertex "+j,eq(sum(v),one)&&v.filter(x=>eq(x,R(3,4))).length===1&&v.filter(x=>eq(x,floor)).length===4);
const sampleQ=[R(1,16),R(2,16),R(3,16),R(4,16),R(6,16)],lambda=sampleQ.map(q=>div(sub(q,floor),residual));
ok("coverage barycentric coordinates normalized",eq(sum(lambda),one)&&lambda.every(x=>cmp(x,z)>=0));
ok("coverage exact reconstruction",sampleQ.every((q,j)=>eq(q,sum(vertices.map((v,k)=>mul(lambda[k],v[j]))))));
function stats(worlds,weights){const vectors=worlds.map(row=>row.map(x=>R(x))),n=vectors.length,prob=Array.from({length:n},()=>R(1,n));
const marginal=Array.from({length:4},(_,j)=>ce(vectors.map(v=>v[j]),prob));
const covariance=Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>sub(sum(vectors.map(v=>div(mul(v[i],v[j]),R(n)))),mul(marginal[i].mean,marginal[j].mean))));
const portfolio=ce(vectors.map(v=>sum(v.map((x,j)=>mul(x,weights[j])))),prob);
return{marginal,covariance,portfolio};}
const worlds=Array.from({length:16},(_,n)=>Array.from({length:4},(_,j)=>(n>>j)&1)),w=Array.from({length:4},()=>R(1,4));
const independent=stats(worlds,w),correlated=stats([[0,0,0,0],[1,1,1,1]],w),complementary=stats([[0,1,0,1],[1,0,1,0]],w);
for(const[name,s]of[["independent",independent],["correlated",correlated],["complementary",complementary]])for(let j=0;j<4;j++)ok(name+" Bernoulli(.5) marginal "+j,eq(s.marginal[j].mean,R(1,2))&&eq(s.marginal[j].second,R(1,2))&&eq(s.marginal[j].rhs,R(7,16)));
for(let i=0;i<4;i++)for(let j=0;j<4;j++)ok("independent covariance "+i+","+j,eq(independent.covariance[i][j],i===j?R(1,4):z));
ok("uniform independent portfolio mean1/2 variance1/16",eq(independent.portfolio.mean,R(1,2))&&eq(independent.portfolio.variance,R(1,16)));
ok("uniform independent portfolio CE31/64",eq(independent.portfolio.rhs,R(31,64)));
ok("any independent action lottery CE7/16",eq(sub(R(1,2),div(sub(R(1,2),sq(R(1,2))),R(4))),R(7,16)));
ok("portfolio strict CE improvement3/64",eq(sub(independent.portfolio.rhs,R(7,16)),R(3,64)));
ok("same marginals correlated portfolio CE7/16",eq(correlated.portfolio.rhs,R(7,16)));
ok("same marginals complementary portfolio CE1/2",eq(complementary.portfolio.rhs,R(1,2)));

const GRID=1n<<80n,G2=GRID*GRID,G3=G2*GRID;
const h=u=>add(mul(R(9,8),u),div(mul(sq(u),u),R(64)));
function inverse(rhs){
 if(cmp(rhs,z)<0||cmp(rhs,one)>0)throw Error("h domain");
 let lo=0n,hi=GRID;
 while(hi-lo>1n){const n=(lo+hi)>>1n;if((72n*n*G2+n*n*n)*rhs[1]<=64n*G3*rhs[0])lo=n;else hi=n;}
 const low=R(lo,GRID),high=eq(h(low),rhs)?low:R(lo+1n,GRID);
 ok("exact h80 endpoint enclosure "+checks.length,cmp(h(low),rhs)<=0&&cmp(h(high),rhs)>=0);
 return[low,high];
}
const lotteryU=inverse(R(7,16)),portfolioU=inverse(R(31,64));
ok("h inverse preserves strict portfolio preference",cmp(portfolioU[0],lotteryU[1])>0);
// Explicit non-J1 counterexample to dropping per-history independence:
// both stages are forced to reuse one q. Success needs action0 then action1.
// All other terminal values0, success1, and both nodes use original h/CE.
function aliasRoot(q){const c=ce([one,z],[q[1],sub(one,q[1])]),u=inverse(c.rhs),f=v=>sub(mul(q[0],v),div(mul(mul(q[0],sub(one,q[0])),sq(v)),R(4)));return[f(u[0]),f(u[1])];}
const balanced=[R(13,32),R(13,32),floor,floor,floor],balancedBox=aliasRoot(balanced),aliasVertices=vertices.map(aliasRoot);
ok("alias balanced q satisfies full five-action floors",eq(sum(balanced),one)&&balanced.every(x=>cmp(x,floor)>=0));
for(let j=0;j<5;j++)ok("shared-row recursive counterexample beats vertex"+j,cmp(balancedBox[0],aliasVertices[j][1])>0);
// Separate hypothetical robust-objective exception. Original J1 selects a
// primary law; it does not maximize this example's min over two hidden laws.
const bernoulliRhs=p=>sub(p,div(mul(p,sub(one,p)),R(4))),robust=q=>cmp(q[0],q[1])<=0?bernoulliRhs(q[0]):bernoulliRhs(q[1]);
const balancedRobust=robust(balanced);for(let j=0;j<5;j++)ok("min-of-laws exception beats vertex"+j,cmp(balancedRobust,robust(vertices[j]))>0);
// Ideal real bounded logits +/-1.5. This does not assert a uniform Torch
// rounding-error bridge; actual continuous law separately requires all5 words>0.
let term=one,esum=one;for(let n=1;n<=20;n++){term=div(mul(term,R(3)),R(n));esum=add(esum,term);}
const tail=div(div(mul(term,R(3)),R(21)),sub(one,R(3,22))),expUpper=add(esum,tail);
ok("exp(3)<21 exact positive-series bound",cmp(expUpper,R(21))<0);
ok("ideal bounded-softmax q upper16/25",eq(div(add(one,mul(R(11),R(21,25))),R(16)),R(16,25)));
ok("ideal bounded-softmax q lower6/85",eq(div(add(one,mul(R(11),R(1,85))),R(16)),R(6,85)));
return{schema:"hepta.lottery-vs-simultaneous-portfolio.exact-check.v1",passed:true,checks:checks.length,check_names:checks,
utility:{kappa:P(R(1,4)),h_linear:P(R(9,8)),h_cubic:P(R(1,64)),inverse_grid_bits:80},
coverage:{floor:P(floor),residual:P(residual),vertices:vertices.map(v=>v.map(P)),sample_q:sampleQ.map(P),sample_barycentric:lambda.map(P)},
bernoulli:{worlds:worlds,world_probability:P(R(1,16)),allocation_weights:w.map(P),all_action_means:P(R(1,2)),all_action_second_moments:P(R(1,2)),independent_covariance:independent.covariance.map(row=>row.map(P)),lottery_CE:P(R(7,16)),simultaneous_uniform_CE:P(R(31,64)),CE_gap:P(R(3,64)),lottery_utility_interval:lotteryU.map(P),portfolio_utility_interval:portfolioU.map(P),same_marginals_correlated_portfolio_CE:P(correlated.portfolio.rhs),same_marginals_complementary_portfolio_CE:P(complementary.portfolio.rhs)},
shared_row_counterexample:{not_actual_J1:true,balanced_q:balanced.map(P),balanced_root_CE_interval:balancedBox.map(P),vertex_root_CE_intervals:aliasVertices.map(b=>b.map(P)),statement:"The same q is forced at root and child; all5 coverage vertices are strictly worse. No claim that balanced is the exact optimum or reachable by actual shared theta."},
hypothetical_min_two_laws:{not_actual_J1_objective:true,balanced_CE:P(balancedRobust),vertex_CEs:vertices.map(q=>P(robust(q)))},
ideal_real_actor_bound:{exp3_upper:P(expUpper),q_lower_strict:P(R(6,85)),q_upper_strict:P(R(16,25)),Torch_rounding_bridge:false},
scope:"Exact finite analytic examples and identities, no native/model/optimizer/registered-J1-result execution or mutation."};
}
