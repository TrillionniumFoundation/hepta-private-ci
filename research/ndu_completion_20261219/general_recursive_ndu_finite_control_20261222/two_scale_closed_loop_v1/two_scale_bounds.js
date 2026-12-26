"use strict";
// Reduces supplied finite-model certificates only. It does not certify law, resource or objective identities.
function makeTwoScaleBoundsV1(q) {
  const R=q.read,T=q.text,Z=q.zero,O=q.one,add=q.add,sub=q.sub,mul=q.mul,div=q.div,cmp=q.cmp;
  function nn(s){const v=R(s);if(cmp(v,Z)<0)q.fail("negative_bound");return v;}
  function tracking(x) {
    q.exactObject(x,["initial","alpha","kappa","backup_error","fit_error","target_drift","steps"]);
    const e0=nn(x.initial),a=R(x.alpha),k=R(x.kappa),eta=nn(x.backup_error);
    const xi=nn(x.fit_error),drift=nn(x.target_drift);
    q.integer(x.steps,0,64,"tracking_steps");
    if(cmp(a,Z)<=0||cmp(a,O)>0||cmp(k,Z)<0||cmp(k,O)>=0)q.fail("tracking_coefficients");
    const contraction=sub(O,mul(a,sub(O,k))),input=add(add(mul(a,eta),xi),drift);
    const floor=div(input,sub(O,contraction)),bounds=[T(e0)];
    let e=e0;
    for(let i=0;i<x.steps;i++){e=add(mul(contraction,e),input);bounds.push(T(e));}
    return {contraction:T(contraction),additive_error:T(input),error_floor:T(floor),
      bounds,final:T(e),iterations:x.steps,meaning:"weighted_norm_upper_bound_not_observed_critic_error"};
  }
  function joint(x) {
    q.exactObject(x,["within_gain_lower","model_gain_lower","threshold","same_objective",
      "same_root_mu","common_information","lifted_incumbent","new_comparison",
      "new_resources","actor_gap_certified"]);
    const G=R(x.within_gain_lower),S=R(x.model_gain_lower),tau=nn(x.threshold);
    const names=["same_objective","same_root_mu","common_information","lifted_incumbent",
      "new_comparison","new_resources","actor_gap_certified"],missing=[];
    for(const name of names)if(!q.bool(x[name]))missing.push(name);
    const gain=add(G,S),nondecrease=cmp(G,Z)>=0,strict=cmp(gain,tau)>0;
    return {within_gain_lower:T(G),model_gain_lower:T(S),joint_gain_lower:T(gain),
      missing,within_nondecrease:nondecrease,strict_joint_gain:strict,
      accepted:missing.length===0&&nondecrease&&strict,
      reason:missing.length?"missing_certificate":!nondecrease?"within_model_decrease":
        !strict?"no_certified_joint_gain":null,
      scope:"conditional_on_every_supplied_bound_and_identity_certificate"};
  }
  return Object.freeze({tracking,joint});
}
