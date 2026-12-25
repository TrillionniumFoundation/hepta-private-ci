"use strict";
// Fixed rational hand checks only. No imports, model, AD, exp/log, optimizer or H.
function gcd(a,b){a=a<0n?-a:a;b=b<0n?-b:b;while(b){const c=a%b;a=b;b=c;}return a;}
function Q(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero_denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];}
const add=(a,b)=>Q(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
const neg=a=>[-a[0],a[1]],sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>Q(a[0]*b[0],a[1]*b[1]);
const div=(a,b)=>Q(a[0]*b[1],a[1]*b[0]),cmp=(a,b)=>a[0]*b[1]<b[0]*a[1]?-1:a[0]*b[1]>b[0]*a[1]?1:0;
const sum=a=>a.reduce(add,Q(0)),dot=(a,b)=>sum(a.map((x,i)=>mul(x,b[i]))),mean=a=>div(sum(a),Q(a.length));
const max=a=>a.reduce((u,v)=>cmp(u,v)>=0?u:v),min=a=>a.reduce((u,v)=>cmp(u,v)<=0?u:v);
const textQ=a=>String(a[0])+"/"+String(a[1]),eq=(a,b)=>cmp(a,b)===0;
const eps=Q(1,512),one=Q(1),remain=sub(one,eps),zero=Q(0);
function vertex(n,i){return Array.from({length:n},(_,j)=>add(div(remain,Q(n)),j===i?eps:zero));}
function support(v){return add(mul(remain,mean(v)),mul(eps,max(v)));}
function low(v){return add(mul(remain,mean(v)),mul(eps,min(v)));}
const results=[];
function check(name,ok,values){if(!ok)throw Error(name);results.push({name,passed:true,values});}
const v=[Q(-2),Q(3),Q(1,2)], vv=v.map((_,i)=>dot(vertex(3,i),v));
check("support_and_min_vertices",eq(support(v),max(vv))&&eq(low(v),min(vv)),{sup:textQ(support(v)),inf:textQ(low(v))});
const base=[Q(1),Q(1,2)],next=[Q(7,8),Q(5,8)],delta=next.map((x,i)=>sub(x,base[i]));
const level=sub(support(next),support(base)),relative=support(delta);
check("level_improves_but_same_mu_fails",eq(level,Q(-1,4096))&&eq(relative,Q(1,4096)),{level_difference:textQ(level),same_mu_worst_delta:textQ(relative)});
check("zero_update_not_strict",eq(support([zero,zero]),zero),{strict_improvement:false});
const dp=[Q(1,16),Q(1,32),Q(1,64)],mix=[Q(1,6),Q(1,3),Q(1,2)];
const value=dot(mix,dp.map((_,i)=>dot(vertex(3,i),dp)));
check("all_positive_vertices_convex_mixture",cmp(low(dp),zero)>0&&cmp(value,low(dp))>=0,{min_vertex:textQ(low(dp)),one_mixture:textQ(value)});
const b=[Q(1),Q(1,2)],d=[Q(3,20),Q(1,10)],a=b.map((x,i)=>add(x,d[i]));
const ds=[0,1].map(i=>dot(vertex(2,i),d)),ratios=[0,1].map(i=>div(dot(vertex(2,i),a),dot(vertex(2,i),b)));
check("delta_and_ratio_worst_indices_differ",cmp(ds[0],ds[1])>0&&cmp(ratios[1],ratios[0])>0,{delta_worst:0,ratio_worst:1});
const theta=Q(1,8),center=Q(1,2),noise=[Q(1,4),Q(-1,4)];
const m=[add(center,theta),sub(center,theta)],values=[],gradients=[];
for(const z of noise){const h=[add(m[0],z),sub(m[1],z)],i=cmp(h[0],h[1])>=0?0:1;values.push(support(h));gradients.push(mul(eps,i===0?one:neg(one)));}
check("same_batch_noisy_max_gradient_bias",eq(mean(gradients),zero)&&eq(sub(mean(values),support(m)),Q(1,4096)),{true_max_derivative:textQ(eps),expected_selected_derivative:textQ(mean(gradients)),value_bias:textQ(sub(mean(values),support(m)))});
check("fresh_selected_gradient_still_lagged_objective",eq(mean(gradients),zero)&&!eq(mean(gradients),eps),{unbiased_for:"frozen_selected_linear_component",not_for:"exact_current_max"});
const nu=[Q(1,4),Q(3,4)],pi=[Q(1,3),Q(2,3)],mu=nu.map(x=>add(div(remain,Q(2)),mul(eps,x))),g=[Q(2),Q(-1)];
const expectation=sum(pi.map((p,i)=>mul(p,div(mul(mu[i],g[i]),p))));
check("history_fixed_context_importance",eq(expectation,dot(mu,g)),{expectation:textQ(expectation)});
const leaf=[Q(2),Q(-1),Q(3)],proposal=[Q(1,4),Q(1,4),Q(1,2)];
check("leaf_inverse_probability_sum",eq(sum(proposal.map((p,i)=>mul(p,div(leaf[i],p)))),sum(leaf)),{exact_gradient:textQ(sum(leaf))});
const gp=[Q(1),Q(-2),Q(3)],lam=[Q(1,4),Q(1,2)],gc=[gp[0],gp[2]];
const direct=add(mean(gp),sum(lam.map((l,i)=>mul(l,dot(vertex(2,i),gc)))));
const coefficients=[Q(1,3),Q(1,3),Q(1,3)];
for(let i=0;i<2;i++)for(let j=0;j<2;j++){const index=j===0?0:2;coefficients[index]=add(coefficients[index],mul(lam[i],vertex(2,i)[j]));}
const weighted=mean(coefficients.map((c,i)=>mul(Q(3),mul(c,gp[i]))));
check("different_training_pool_and_constraint_cohort",eq(weighted,direct),{gradient:textQ(direct),pool_size:3,cohort_size:2});
const penalty0=zero,penalty1=add(Q(-1),Q(1,2));
check("finite_multiplier_cap_does_not_enforce_feasibility",cmp(penalty1,penalty0)<0,{cap:"1/2",minimizer:1,hard_constraint:"theta<=0",violated:true});
const perContext=5792+288+3776+8704+5504+8704;
check("fixed_forward_mac_plan",perContext===32768&&600*64*perContext===1258291200,{per_context:perContext,per_batch:64*perContext,training:600*64*perContext,full_initial_final:2156*646432,total:600*64*perContext+2156*646432,path_max:5792+8704,path_limit:18000});
const stopped=mul(Q(1,2),div(add(one,Q(1,2)),Q(2)));
check("adaptive_sample_mean_bias",eq(stopped,Q(3,8))&&!eq(stopped,Q(1,2)),{adaptive_mean:textQ(stopped),target:"1/2"});
return {schema:"hepta.robust-root.same-mu-theory.fixed-hand-checks.v1",scope:"13 synthetic exact-rational JS hand checks only; no candidate execution",passed:true,cases:results.length,results};
