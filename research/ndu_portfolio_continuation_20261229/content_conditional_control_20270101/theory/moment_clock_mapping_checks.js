"use strict";
/* Read-only algebra/diagnostics for unscaled-Phi -> native unit-step mapping.
 * No model, native library, HIA invocation, external data, file write or fit.
 */
function runChecks() {
  const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const t=a%b;a=b;b=t;}return a;};
  const Q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return {n:n/g,d:d/g};};
  const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d);
  const sub=(a,b)=>Q(a.n*b.d-b.n*a.d,a.d*b.d);
  const mul=(a,b)=>Q(a.n*b.n,a.d*b.d);
  const div=(a,b)=>Q(a.n*b.d,a.d*b.n);
  const abs=a=>Q(a.n<0n?-a.n:a.n,a.d);
  const eq=(a,b)=>a.n*b.d===b.n*a.d;
  const describe=a=>({numerator:a.n.toString(),denominator:a.d.toString(),approx:Number(a.n)/Number(a.d)});
  const f64=x=>{
    if(typeof x!=="number"||!Number.isFinite(x))throw Error("finite binary64 required");
    const b=new DataView(new ArrayBuffer(8));b.setFloat64(0,x,false);
    const word=b.getBigUint64(0,false),e=Number((word>>52n)&2047n),m=word&((1n<<52n)-1n);
    let n=e===0?m:(1n<<52n)|m,shift=(e===0?-1022:e-1023)-52;if(word>>63n)n=-n;
    return shift>=0?Q(n<<BigInt(shift)):Q(n,1n<<BigInt(-shift));
  };
  const hex=x=>{const b=new DataView(new ArrayBuffer(8));b.setFloat64(0,x,false);return b.getBigUint64(0,false).toString(16).padStart(16,"0");};
  const requireCheck=(ok,name)=>{if(!ok)throw Error("failed: "+name);return {name,passed:true};};
  const exactProducts=(h,rho,lambda,cost,costBound)=>{
    const names=["rho","lambda","reward_magnitude","reward_bound"];
    const inputs=[rho,lambda,cost,costBound];
    const rows=Object.fromEntries(names.map((name,i)=>{
      const ideal=mul(f64(h),f64(inputs[i])),rounded=h*inputs[i];
      return [name,{ideal:describe(ideal),mapped_f64:rounded,mapped_word:hex(rounded),
        absolute_mapping_error:describe(abs(sub(f64(rounded),ideal))),exact:eq(f64(rounded),ideal)}];
    }));
    return {physical_step_word:hex(h),native_delta_word:hex(1),products:rows,
      all_binary64_products_exact:Object.values(rows).every(x=>x.exact)};
  };
  const penaltyUnscaled=(v,beta)=>beta*v/(Math.sqrt(1+v)+1);
  const penaltyNative=(v,beta,delta)=>beta*v/(Math.sqrt(1+v/delta)+1);
  const moments=(ys,counts)=>{
    const total=counts.reduce((a,b)=>a+b,0),mean=ys.reduce((s,y,i)=>s+counts[i]*y/total,0);
    const variance=ys.reduce((s,y,i)=>s+counts[i]*(y-mean)**2/total,0);
    return {mean,variance};
  };
  const unscaled=(ys,counts,h,rho,beta,cost)=>{
    const {mean,variance}=moments(ys,counts);
    return (mean-penaltyUnscaled(variance,beta)-h*cost)/(1+h*rho);
  };
  const native=(ys,counts,delta,rho,beta,reward)=>{
    const {mean,variance}=moments(ys,counts);
    return (mean-penaltyNative(variance,beta,delta)+delta*reward)/(1+delta*rho);
  };
  const h=.25,rho=.2,beta=.1,cost=.01;
  const checks=[];
  const firstUnscaled=div(f64(beta),Q(2)),firstNative=div(f64(beta),Q(2));
  const secondUnscaled=div(Q(-f64(beta).n,f64(beta).d),Q(8));
  const secondNative=div(Q(-f64(beta).n,f64(beta).d),mul(Q(8),f64(h)));
  checks.push(requireCheck(eq(firstUnscaled,firstNative),"same beta matches first variance Taylor coefficient"));
  checks.push(requireCheck(!eq(secondUnscaled,secondNative),"nonunit physical delta fails second variance Taylor coefficient"));
  const mappings=[exactProducts(.25,.2,.005,.01,.02),exactProducts(.3,.2,.005,.01,.02)];
  checks.push(requireCheck(mappings[0].all_binary64_products_exact,"dyadic quarter-step mapped products exact"));
  checks.push(requireCheck(!mappings[1].all_binary64_products_exact,"general binary64 step requires mapping error"));
  const oneStep=[[-1,0],[-2,0]].map(ys=>{
    const target=unscaled(ys,[1,1],h,rho,beta,cost);
    const physicalDelta= native(ys,[1,1],h,rho,beta,-cost);
    const normalized=native(ys,[1,1],1,h*rho,beta,-h*cost);
    const v=moments(ys,[1,1]).variance;
    return {outcomes:ys,counts:[1,1],variance:v,target,naive_physical_delta:physicalDelta,
      normalized_unit_step:normalized,naive_minus_target:physicalDelta-target,
      normalized_minus_target:normalized-target,
      beta_required_for_this_variance:beta*(Math.sqrt(1+v/h)+1)/(Math.sqrt(1+v)+1)};
  });
  checks.push(requireCheck(oneStep.every(x=>x.normalized_minus_target===0),"unit-step exact coefficient diagnostics agree"));
  checks.push(requireCheck(oneStep.every(x=>x.naive_minus_target>0),"delta<1 apparent gain is objective mismatch"));
  checks.push(requireCheck(Math.abs(oneStep[0].beta_required_for_this_variance-oneStep[1].beta_required_for_this_variance)>.01,"one adjusted beta cannot match two tested variances"));
  const riskFreeTarget=unscaled([-1,0],[1,1],h,rho,0,cost);
  const riskFreeNative=native([-1,0],[1,1],h,rho,0,-cost);
  checks.push(requireCheck(riskFreeTarget===riskFreeNative,"beta0 admits the physical-delta mapping"));
  const utilityScale=.5;
  const scaledNative=native([-utilityScale,0],[1,1],h,rho,beta/utilityScale,-h/utilityScale*cost)/utilityScale;
  checks.push(requireCheck(scaledNative===oneStep[0].target,"lambda0 utility rescaling preserves the whole equation"));
  const lam=f64(.005),scale=f64(utilityScale),delta=f64(h),targetLambda=mul(f64(h),lam);
  const adjustedLambda=div(targetLambda,mul(delta,scale));
  const nativeQuadratic=mul(mul(delta,adjustedLambda),scale);
  const nativeQuartic=mul(nativeQuadratic,mul(scale,scale));
  checks.push(requireCheck(eq(nativeQuadratic,targetLambda)&&!eq(nativeQuartic,targetLambda),"positive logcosh curvature prevents nontrivial utility rescaling"));
  const leaves=[[-1,0],[-.75,-.25]];
  const childrenTarget=leaves.map(y=>unscaled(y,[1,1],h,rho,beta,cost));
  const childrenMapped=leaves.map(y=>native(y,[1,1],1,h*rho,beta,-h*cost));
  const rootTarget=unscaled(childrenTarget,[1,1],h,rho,beta,cost);
  const rootMapped=native(childrenMapped,[1,1],1,h*rho,beta,-h*cost);
  checks.push(requireCheck(rootTarget===rootMapped,"two-period complete tree preserves layer count and value"));
  const q=1,kappa=.125;
  const fees={
    counts:[3,1],net_outcomes:[-.5,-.625],base_continuation:-.5,
    target_joint_fee:unscaled([-.5,-.625],[3,1],h,rho,beta,cost),
    mean_fee_only:unscaled([-.5],[1],h,rho,beta,cost+q*kappa)
  };
  fees.mean_fee_only_minus_target=fees.mean_fee_only-fees.target_joint_fee;
  checks.push(requireCheck(fees.mean_fee_only_minus_target>0,"averaging random fees loses risk"));
  const A=q*kappa*kappa;
  const limits={A,unscaled_risk_rate_limit:beta*A/2,
    physical_delta_scaled_risk_rate_limit:beta*A/(Math.sqrt(1+A)+1),
    sequence:[4,8,12,16].map(power=>{
      const step=2**(-power),variance=step*q*(1-step*q)*kappa*kappa;
      return {physical_step:step,unscaled_risk_per_time:penaltyUnscaled(variance,beta)/step,
        naive_scaled_risk_per_time:penaltyNative(variance,beta,step)/step};
    })
  };
  checks.push(requireCheck(limits.unscaled_risk_rate_limit>limits.physical_delta_scaled_risk_rate_limit,"continuous limits remain distinct"));
  return {
    schema:"hepta.unscaled-to-native-unit-step-mapping-checks.v1",
    source_ref:"00b776c041b6861273df65d41462869a76b9d17e",
    status:"EXACT_ALGEBRA_AND_BINARY64_DIAGNOSTICS_CHECKED",
    checks,mappings,one_step_diagnostics:oneStep,
    two_period_tree:{children_target:childrenTarget,children_mapped:childrenMapped,root_target:rootTarget,root_mapped:rootMapped},
    random_fee_counterexample:fees,continuous_limit_diagnostics:limits,
    exact_taylor_coefficients:{first:describe(firstUnscaled),unscaled_second:describe(secondUnscaled),physical_delta_second:describe(secondNative)},
    risk_free_diagnostic:{target:riskFreeTarget,native:riskFreeNative},
    zero_curvature_utility_rescaling_diagnostic:{scale:utilityScale,target:oneStep[0].target,mapped_back:scaledNative},
    scalar_equation_evaluations:17,
    iterative_H_solves:0,neural_model_calls:0,native_kernel_calls:0,
    numerical_diagnostics_are_outward_intervals:false,
    scope:"Exact product/Taylor rational checks plus lambda=0 closed-form scalar diagnostics; not a native point/enclosure/Cell integration qualification."
  };
}
if(typeof module!=="undefined") module.exports=runChecks;
if(typeof require!=="undefined"&&require.main===module) process.stdout.write(JSON.stringify(runChecks(),null,2)+"\n");
