"use strict";

function verifyDyadicPlan(planRaw, mixRaw, ceRaw, oldRaw) {
 const C=[],abs=n=>n<0n?-n:n,gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;};
 const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
 const p=x=>F(x[0],x[1]), add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]), sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]), mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]), div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const eq=(a,b)=>a[0]===b[0]&&a[1]===b[1],ge=(a,b)=>a[0]*b[1]>=b[0]*a[1],gt=(a,b)=>a[0]*b[1]>b[0]*a[1];
 const ck=(id,ok,detail={})=>C.push({id,passed:!!ok,...detail}),out=a=>a.map(String);
 const same=(id,a,b)=>ck(id,eq(a,b),{actual:out(a),expected:out(b)});
 const plan=JSON.parse(planRaw),mix=JSON.parse(mixRaw),ce=JSON.parse(ceRaw),old=JSON.parse(oldRaw),K=1n<<64n,H=1n<<63n,U32=1n<<32n;
 ck("prior_pair",Array.isArray(plan.root_prior)&&plan.root_prior.length===2&&eq(p(plan.root_prior),F(1,8)));ck("fixed_word_bits",plan.fixed_seed_word_bits===64);ck("root_count",plan.root_rows.length===16);
 const oldHi=F(old.ce_interval.upper.numerator,old.ce_interval.upper.denominator);
 const rootDetails=[];
 for(const r of plan.root_rows){
  const tag=r.domain+"/"+r.context_for_audit_only;
  const m=mix.roots.find(x=>x.domain===r.domain&&x.context===r.context_for_audit_only);
  if(!m)throw Error("matching root");
  const ps=p(m.member_floor_differences[0].weight),got=p(r.probability_A_on_success);
  if(r.draw_seed_word){
   const T=(K*ps[0]+ps[1]-1n)/ps[1],named=BigInt(r.threshold_unsigned_decimal);
   ck(tag+"/threshold",T===named,{threshold:String(T)});
   same(tag+"/p64",got,F(T,K));ck(tag+"/upward_less_one_ulp",ge(got,ps)&&gt(F(1,K),sub(got,ps)));
   ck(tag+"/two_u32",BigInt(r.threshold_hi_u32)===T/U32&&BigInt(r.threshold_lo_u32)===T%U32);
   ck(tag+"/signed_biased_threshold",BigInt(r.signed_biased_order_threshold_i64)===T-H);
   for(const u of [0n,T-1n,T,K-1n]){
    const signed=u>=H?u-K:u, answer=T<H?(signed>=0n&&signed<T):T===H?signed>=0n:(signed>=0n||signed<T-K);
    ck(tag+"/signed_boundary_"+String(u),answer===(u<T));
    ck(tag+"/halves_boundary_"+String(u),(u/U32<T/U32||(u/U32===T/U32&&u%U32<T%U32))===(u<T));
   }
   const fs=m.member_floor_differences.map(x=>x.floor_differences.map(p));
   let low=F(0),high=F(1);
   for(let i=0;i<4;i++){
    const slope=sub(fs[0][i],fs[1][i]);
    if(slope[0]>0n){const bound=div(F(-fs[1][i][0],fs[1][i][1]),slope);if(ge(bound,low))low=bound;}
    else if(slope[0]<0n){const bound=div(F(-fs[1][i][0],fs[1][i][1]),slope);if(ge(high,bound))high=bound;}
    else ck(tag+"/flat_floor_"+i,ge(fs[1][i],F(0)));
   }
   same(tag+"/full_floor_interval_low",low,ps);same(tag+"/full_floor_interval_high",high,F(1));
   for(let i=0;i<4;i++){
    const kap=p(r.original_rows[i].original_kappa),qa=add(kap,fs[0][i]),qb=add(kap,fs[1][i]);
    const qs=add(mul(got,qa),mul(sub(F(1),got),qb));
    same(tag+"/success_mean_"+i,qs,p(r.original_rows[i].U64_success_mean));
    same(tag+"/error_mean_"+i,qa,p(r.original_rows[i].reported_error_mean));
   }
   rootDetails.push({domain:r.domain,context:r.context_for_audit_only,p_star:out(ps),p64:out(got),T:String(T)});
  }else same(tag+"/single_probability",got,F(1));
  same(tag+"/error_probability",p(r.probability_A_on_error),F(1));
  for(const q of r.original_rows)ck(tag+"/endpoints_floor_"+q.modality,ge(p(q.U64_success_mean),p(q.original_kappa))&&ge(p(q.reported_error_mean),p(q.original_kappa)));
 }
 for(const domain of ["public_history","actor_feature"]){
  const d=ce.domains[domain],L=p(d.cost_interval[0]),Jlo=p(d.CE_interval[0]);
  for(const mode of ["successful_uniform_word","arbitrary_preaction_reported_errors"]){
   const b=plan.net_bounds_from_existing_CE_translation[domain][mode],delta=p(b.true_cost_increase_bound),loss=div(delta,L),newLo=sub(Jlo,loss),gain=sub(newLo,oldHi);
   same(domain+"/"+mode+"/loss",loss,p(b.CE_loss_bound_delta_over_L));
   same(domain+"/"+mode+"/new_CE_lower",newLo,p(b.new_CE_lower));
   same(domain+"/"+mode+"/gain",gain,p(b.gain_lower_vs_saved_old_upper));
   same(domain+"/"+mode+"/post_Q32_fee",sub(gain,F(1,1n<<32n)),p(b.strict_additional_fee_ceiling_after_Q32));
   const rq=sub(gain,F(1,1n<<31n));
   same(domain+"/"+mode+"/requantized_fee",rq,p(b.strict_additional_fee_ceiling_with_requantization));
   ck(domain+"/"+mode+"/one_over_32_strictly_sufficient",gt(rq,F(1,32)));
  }
 }
 return{schema:"hepta.p50.u64-column.narrow-peer-checks.v1",passed:C.every(x=>x.passed),count:C.length,checks:C,roots:rootDetails,scope:{root_prior_and_endpoints:true,full_face_enumeration_rerun:false,face_gcd_numeric_table_recomputed:false,gcd_theorem_hand_checked:true,new_exp_log_LP_DP_or_sampling:0,controller_run:false,actual_random_source_certified:false}};
}

"use strict";

function checkPrimaryCosts(planText,mixText,catalogText,ceText){
 const records=[],A=n=>n<0n?-n:n,G=(a,b)=>{a=A(a);b=A(b);while(b){[a,b]=[b,a%b];}return a;};
 const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d<=0n)throw Error("denominator");const g=G(n,d);return[n/g,d/g];};
 const P=a=>F(a[0],a[1]),plus=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),minus=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]),times=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const equal=(id,a,b)=>records.push({id,passed:a[0]===b[0]&&a[1]===b[1],actual:a.map(String),expected:b.map(String)});
 const blend=(w,a,b)=>plus(times(w,a),times(minus(F(1),w),b));
 const plan=JSON.parse(planText),mix=JSON.parse(mixText),catalog=JSON.parse(catalogText),ce=JSON.parse(ceText),totals={};
 for(const domain of ["public_history","actor_feature"])totals[domain]=[F(0),F(0),F(0),F(0)];
 for(const r of plan.root_rows){
  const tag=r.domain+"/"+r.context_for_audit_only;
  const root=catalog.roots.find(c=>c.domain===r.domain&&c.context===r.context_for_audit_only),old=mix.roots.find(c=>c.domain===r.domain&&c.context===r.context_for_audit_only);
  const a=root.columns.find(c=>c.id===r.column_A),b=r.column_B?root.columns.find(c=>c.id===r.column_B):a;
  if(!a||!b||a.kind!=="policy"||b.kind!=="policy")throw Error("policy lookup");
  const al=P(a.cost),au=P(a.upper_cost),bl=P(b.cost),bu=P(b.upper_cost),w=P(old.member_floor_differences[0].weight),nw=P(r.probability_A_on_success);
  equal(tag+"/error_low",al,P(r.cost_on_error[0]));equal(tag+"/error_high",au,P(r.cost_on_error[1]));
  equal(tag+"/success_low",blend(nw,al,bl),P(r.cost_on_success[0]));equal(tag+"/success_high",blend(nw,au,bu),P(r.cost_on_success[1]));
  for(let i=0;i<4;i++){
   equal(tag+"/quality_A_"+i,P(a.quality[i]),P(r.original_rows[i].reported_error_mean));
   equal(tag+"/quality_mix_"+i,blend(nw,P(a.quality[i]),P(b.quality[i])),P(r.original_rows[i].U64_success_mean));
  }
  let de=F(0),ds=F(0);
  if(r.draw_seed_word){
   const lower=minus(al,bu);records.push({id:tag+"/strict_positive_cost_slope",passed:lower[0]>0n,lower:lower.map(String)});
   const upper=minus(au,bl);de=times(minus(F(1),w),upper);ds=times(minus(nw,w),upper);
  }
  equal(tag+"/delta_error",de,P(r.worst_true_cost_increase_vs_saved_mixture));
  const vals=[blend(w,al,bl),blend(w,au,bu),ds,de];
  for(let i=0;i<4;i++)totals[r.domain][i]=plus(totals[r.domain][i],times(F(1,8),vals[i]));
 }
 for(const domain of Object.keys(totals)){
  const t=totals[domain],b=plan.net_bounds_from_existing_CE_translation[domain];
  equal(domain+"/original_global_low",t[0],P(ce.domains[domain].cost_interval[0]));
  equal(domain+"/original_global_high",t[1],P(ce.domains[domain].cost_interval[1]));
  equal(domain+"/global_success_delta",t[2],P(b.successful_uniform_word.true_cost_increase_bound));
  equal(domain+"/global_error_delta",t[3],P(b.arbitrary_preaction_reported_errors.true_cost_increase_bound));
 }
 return {schema:"hepta.p50.u64-column.primary-cost-narrow-check.v1",passed:records.every(x=>x.passed),count:records.length,records,source_catalog:"ef1c745680997e0a0c9cd32179e5259553114438",scope:"selected A/B only; no full face enumeration or new exponential"};
}
