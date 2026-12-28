"use strict";
function runDriverShiftReference() {
 const caps={atoms:34,drivers:32,cases:12,rational_operations:200000,gcd_steps:1000000,q_entry_integer_bits:1024};
 const count={rational_operations:0,gcd_steps:0,peak_q_entry_integer_bits:0};
 const checks=[],results=[];let current=null,first_error=null;
 const bits=x=>(x<0n?-x:x).toString(2).length;
 function Q(n,d=1n){
  n=BigInt(n);d=BigInt(d);
  if(++count.rational_operations>caps.rational_operations)throw Error("rational_budget");
  if(d===0n)throw Error("zero_denominator");
  if(d<0n){n=-n;d=-d;}
  count.peak_q_entry_integer_bits=Math.max(count.peak_q_entry_integer_bits,bits(n),bits(d));
  if(count.peak_q_entry_integer_bits>caps.q_entry_integer_bits)throw Error("q_entry_integer_bound");
  let a=n<0n?-n:n,b=d;
  while(b){if(++count.gcd_steps>caps.gcd_steps)throw Error("gcd_budget");const z=a%b;a=b;b=z;}
  return {n:n/a,d:d/a};
 }
 const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
 const sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
 const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
 const div=(a,b)=>Q(a.n*b.d,a.d*b.n);
 const eq=(a,b)=>a.n===b.n&&a.d===b.d;
 const cmp=(a,b)=>{const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;};
 const abs=a=>a.n<0n?Q(-a.n,a.d):a;
 const parse=s=>{const a=String(s).split("/");if(a.length>2)throw Error("rational_syntax");return Q(a[0],a[1]??"1");};
 const zero=Q(0),one=Q(1),four=Q(4),minusFour=Q(-4),E=Q(5,4);
 const sum=xs=>xs.reduce(add,zero),sq=a=>mul(a,a);
 const repr=a=>a.n.toString()+"/"+a.d.toString();
 const enc=x=>Array.isArray(x)?x.map(enc):x&&typeof x==="object"&&"n" in x&&"d" in x?repr(x):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,enc(v)])):x;
 const ck=(id,ok)=>{checks.push({id,pass:!!ok});if(!ok)throw Error("check:"+id);};
 const mean=(p,x)=>sum(x.map((v,i)=>mul(p[i],v)));
 const bounded=x=>cmp(x,minusFour)>=0&&cmp(x,zero)<=0;
 const phi=m=>div(mul(E,m),sub(one,div(mul(sub(E,one),m),four)));
 function moments(q,p,u,v){
  const r=u.map((x,i)=>sub(x,v[i])),b=mean(q,r);
  const centered=r.map(x=>sub(x,b)),w=p.map((x,i)=>div(x,q[i]));
  const ratioCentered=w.map(x=>sub(x,one));
  const chi=mean(q,ratioCentered.map(sq)),variance=mean(q,centered.map(sq));
  const cov=mean(q,centered.map((x,i)=>mul(x,ratioCentered[i])));
  const mu=mean(p,u),mv=mean(p,v),bias=sub(mu,mv);
  return {r,b,centered,w,chi,variance,cov,mu,mv,bias};
 }
 function pushforward(p,features){
  const map=new Map();
  for(let i=0;i<p.length;i++){
   const key=features[i].map(repr).join(",");
   map.set(key,add(map.get(key)||zero,p[i]));
  }
  return [...map.entries()].sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)
    .map(([feature,mass])=>({feature,mass}));
 }
 function sameLaw(a,b){
  return a.length===b.length&&a.every((x,i)=>x.feature===b[i].feature&&eq(x.mass,b[i].mass));
 }
 try{
  const q=Array.from({length:34},()=>Q(1,34));
  const features=Array.from({length:34},(_,i)=>Array.from({length:32},(_,j)=>sub(Q(i===j?1:0),q[j])));
  const u=Array.from({length:34},(_,i)=>Q(i<32?-2:i===32?-1:-3));
  const v=Array.from({length:34},()=>Q(-2)),qLaw=pushforward(q,features);
  ck("basis_shape_fixed",features.length===34&&features.every(x=>x.length===32));
  ck("driver_fibers_33",qLaw.length===33);
  ck("two_tail_features_identical",features[32].every((x,j)=>eq(x,features[33][j])));
  ck("q_mass_one",eq(sum(q),one));
  ck("fixed_u_bounded",u.every(bounded));
  ck("q_means_equal_minus2",eq(mean(q,u),Q(-2))&&eq(mean(q,v),Q(-2)));
  const qr=u.map((x,i)=>sub(x,v[i]));
  for(let j=0;j<32;j++){
   ck("driver_"+j+"_q_centered",eq(mean(q,features.map(x=>x[j])),zero));
   ck("residual_orthogonal_driver_"+j,eq(mean(q,qr.map((x,i)=>mul(x,features[i][j]))),zero));
  }
  const fixed=["0","1/68","-1/68","1/136","-1/136","1/34","-1/34","1/272"];
  for(const deltaText of fixed){
   const delta=parse(deltaText),p=q.slice();
   p[32]=add(q[32],delta);p[33]=sub(q[33],delta);
   current={id:"34_atoms_delta_"+deltaText,kind:"fixed_driver_distribution_shift",delta,q,p,u,v,features};
   ck(current.id+"_p_domain",p.every(x=>cmp(x,zero)>=0)&&eq(sum(p),one));
   const m=moments(q,p,u,v),pLaw=pushforward(p,features);
   current.moments=m;current.q_feature_law=qLaw;current.p_feature_law=pLaw;
   ck(current.id+"_entire_feature_law_same",sameLaw(qLaw,pLaw));
   ck(current.id+"_q_bias_zero",eq(m.b,zero));
   ck(current.id+"_q_residual_variance",eq(m.variance,Q(1,17)));
   ck(current.id+"_chi_exact",eq(m.chi,mul(Q(68),sq(delta))));
   ck(current.id+"_bias_exact",eq(m.bias,mul(Q(2),delta)));
   ck(current.id+"_change_of_measure_identity",eq(m.bias,add(m.b,m.cov)));
   ck(current.id+"_cauchy_schwarz_equality",eq(sq(m.bias),mul(m.chi,m.variance)));
   ck(current.id+"_same_domain",bounded(m.mu)&&bounded(m.mv));
   const full=phi(m.mu),projected=phi(m.mv),error=sub(full,projected);
   const boundSquared=mul(sq(E),mul(m.chi,m.variance));
   ck(current.id+"_riccati_bound",cmp(sq(error),boundSquared)<=0);
   ck(current.id+"_sign_preserved",cmp(full,projected)===cmp(delta,zero));
   const best=cmp(full,projected)>=0?full:projected;
   const regret=sub(best,full);
   current.actions={A:full,B:projected,q_tie_break:"A",selected:"A",best_action:cmp(delta,zero)>0?"A":cmp(delta,zero)<0?"B":"tie",regret};
   current.riccati={E,full,projected,error,bound_squared:boundSquared};
   ck(current.id+"_regret_correct_side",(cmp(delta,zero)>=0&&eq(regret,zero))||(cmp(delta,zero)<0&&cmp(regret,zero)>0));
   if(deltaText==="1/68"){
    ck(current.id+"_exact_mu",eq(m.mu,Q(-67,34)));
    ck(current.id+"_exact_flow_A",eq(full,Q(-1340,611)));
    ck(current.id+"_exact_flow_B",eq(projected,Q(-20,9)));
    ck(current.id+"_exact_flow_difference",eq(error,Q(160,5499)));
    ck(current.id+"_exact_unsquared_bound",eq(mul(E,abs(m.bias)),Q(5,136)));
   }
   results.push(enc({...current,complete:true}));current=null;
  }
  const clipQ=[Q(1,3),Q(1,3),Q(1,3)],clipU=[Q(-4),Q(0),Q(0)];
  const originalV=[Q(-10,3),Q(-4,3),Q(2,3)],clipV=[Q(-10,3),Q(-4,3),Q(0)];
  const g=[Q(-1),Q(0),Q(1)];
  const originalResidual=clipU.map((x,i)=>sub(x,originalV[i]));
  ck("original_projection_mean_zero",eq(mean(clipQ,originalResidual),zero));
  ck("original_projection_driver_orthogonal",eq(mean(clipQ,originalResidual.map((x,i)=>mul(x,g[i]))),zero));
  ck("original_projection_leaves_domain",!originalV.every(bounded)&&clipV.every(bounded));
  for(const spec of [
   {id:"clipped_q_equals_p",p:[Q(1,3),Q(1,3),Q(1,3)],bias:Q(2,9),chi:zero},
   {id:"clipped_changed_p",p:[Q(1,6),Q(2,3),Q(1,6)],bias:Q(7,9),chi:Q(1,2)}
  ]){
   current={id:spec.id,kind:"clipping_has_reference_bias",q:clipQ,p:spec.p,u:clipU,original_projection:originalV,v:clipV,g};
   const m=moments(clipQ,spec.p,clipU,clipV);current.moments=m;
   ck(spec.id+"_laws",eq(sum(spec.p),one)&&spec.p.every(x=>cmp(x,zero)>0));
   ck(spec.id+"_q_bias_nonzero",eq(m.b,Q(2,9)));
   ck(spec.id+"_centered_variance",eq(m.variance,Q(56,81)));
   ck(spec.id+"_bias",eq(m.bias,spec.bias));
   ck(spec.id+"_chi",eq(m.chi,spec.chi));
   ck(spec.id+"_identity",eq(m.bias,add(m.b,m.cov)));
   ck(spec.id+"_centered_cs",cmp(sq(sub(m.bias,m.b)),mul(m.chi,m.variance))<=0);
   ck(spec.id+"_means_in_domain",bounded(m.mu)&&bounded(m.mv));
   const full=phi(m.mu),projected=phi(m.mv),error=abs(sub(full,projected));
   const residualBeyondBias=sub(div(error,E),abs(m.b));
   ck(spec.id+"_generalized_riccati_bound",
      cmp(residualBeyondBias,zero)<=0||cmp(sq(residualBeyondBias),mul(m.chi,m.variance))<=0);
   if(spec.id==="clipped_q_equals_p"){
    ck(spec.id+"_zero_chi_nonzero_error",eq(m.chi,zero)&&cmp(error,zero)>0);
    ck(spec.id+"_naive_zero_bias_bound_fails",cmp(sq(m.bias),mul(m.chi,m.variance))>0);
   }else{
    ck(spec.id+"_exact_centered_square",eq(sq(sub(m.bias,m.b)),Q(25,81)));
    ck(spec.id+"_exact_chi_variance",eq(mul(m.chi,m.variance),Q(28,81)));
   }
   current.riccati={E,full,projected,absolute_error:error};
   results.push(enc({...current,complete:true}));current=null;
  }
  const monQ=[Q(1,3),Q(1,3),Q(1,3)],monP=[Q(4,5),Q(1,10),Q(1,10)];
  const monG=[Q(-1),Q(0),Q(1)],monX=[Q(-2),Q(-2),Q(-2)],monY=[Q(-2),Q(-2),Q(-1)];
  const apply=(matrix,vector)=>matrix.map(row=>sum(row.map((a,j)=>mul(a,vector[j]))));
  const leftWeights=(p,matrix)=>matrix[0].map((_,j)=>sum(p.map((x,i)=>mul(x,matrix[i][j]))));
  const monVariance=mean(monQ,monG.map(sq));
  const projector=monG.map(gi=>monG.map((gj,j)=>mul(monQ[j],add(one,div(mul(gi,gj),monVariance)))));
  const alpha=leftWeights(monP,projector),px=apply(projector,monX),py=apply(projector,monY);
  current={id:"negative_projection_weights_break_order",kind:"fixed_policy_vs_nodewise_max",q:monQ,p:monP,g:monG,projector,effective_weights:alpha,x:monX,y:monY,projected_x:px,projected_y:py};
  ck(current.id+"_q_variance",eq(monVariance,Q(2,3)));
  ck(current.id+"_constant_preserved",projector.every(row=>eq(sum(row),one)));
  ck(current.id+"_driver_preserved",apply(projector,monG).every((a,i)=>eq(a,monG[i])));
  for(let i=0;i<3;i++)for(let j=0;j<3;j++)
   ck(current.id+"_idempotent_"+i+"_"+j,eq(sum(projector[i].map((a,k)=>mul(a,projector[k][j]))),projector[i][j]));
  ck(current.id+"_weights_exact",alpha.every((a,i)=>eq(a,[Q(41,60),Q(20,60),Q(-1,60)][i])));
  ck(current.id+"_dominating_y",monY.every((a,i)=>cmp(a,monX[i])>=0));
  ck(current.id+"_all_values_in_domain",[...monX,...monY,...px,...py].every(bounded));
  const xMean=mean(monP,px),yMean=mean(monP,py);
  ck(current.id+"_x_mean",eq(xMean,Q(-2)));
  ck(current.id+"_y_mean",eq(yMean,Q(-121,60)));
  ck(current.id+"_order_reversed",cmp(yMean,xMean)<0);
  ck(current.id+"_riccati_order_reversed",cmp(phi(yMean),phi(xMean))<0);
  current.means={x:xMean,y:yMean};current.riccati={E,x:phi(xMean),y:phi(yMean)};
  results.push(enc({...current,complete:true}));current=null;
  const groups=[0,1,1];
  const conditional=groups.map(gi=>groups.map((gj,j)=>gi===gj?div(monQ[j],sum(monQ.filter((_,k)=>groups[k]===gi))):zero));
  const positiveAlpha=leftWeights(monP,conditional),cx=apply(conditional,monX),cy=apply(conditional,monY);
  current={id:"public_partition_preserves_order",kind:"nonnegative_conditional_expectation_projection",q:monQ,p:monP,groups,projector:conditional,effective_weights:positiveAlpha,x:monX,y:monY,projected_x:cx,projected_y:cy};
  ck(current.id+"_all_weights_nonnegative",conditional.every(row=>row.every(a=>cmp(a,zero)>=0)));
  ck(current.id+"_row_stochastic",conditional.every(row=>eq(sum(row),one)));
  for(let i=0;i<3;i++)for(let j=0;j<3;j++)
   ck(current.id+"_idempotent_"+i+"_"+j,eq(sum(conditional[i].map((a,k)=>mul(a,conditional[k][j]))),conditional[i][j]));
  ck(current.id+"_effective_weights_exact",positiveAlpha.every((a,i)=>eq(a,monP[i])));
  ck(current.id+"_values_bounded",[...cx,...cy].every(bounded));
  const cxMean=mean(monP,cx),cyMean=mean(monP,cy);
  ck(current.id+"_coordinate_order",cy.every((a,i)=>cmp(a,cx[i])>=0));
  ck(current.id+"_mean_increase_exact",eq(sub(cyMean,cxMean),Q(1,10)));
  ck(current.id+"_riccati_order",cmp(phi(cyMean),phi(cxMean))>0);
  current.means={x:cxMean,y:cyMean};current.riccati={E,x:phi(cxMean),y:phi(cyMean)};
  results.push(enc({...current,complete:true}));current=null;
  ck("all_twelve_declared_cases",results.length===caps.cases);
 }catch(error){first_error={name:error.name,message:error.message};}
 return {schema:"hepta.ndu.driver-shift-reference.v1",complete:first_error===null,first_error,
  caps,count,checks,passed:checks.filter(x=>x.pass).length,failed:checks.filter(x=>!x.pass).length,
  cases:results,partial:enc(current),executions:1,RNG_words:0,H_jobs:0,Rust_tests:0,native_calls:0,
  training_runs:0,natural_data_admission:false,source_frozen_before_execution:true,
  scope:"twelve fixed exact rational cases; no LDL replay, optimizer, sampled confidence, or native qualification"};
}
