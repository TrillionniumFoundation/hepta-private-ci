"use strict";
// Numeric reductions of supplied certificates only; no model, state or budget proof is inferred.
function makeApproxNduBoundsV1(q) {
  const Z=q.zero, O=q.one, R=q.read, T=q.text, add=q.add, sub=q.sub, mul=q.mul;
  const div=q.div, cmp=q.cmp, obj=q.exactObject, arr=q.array;
  function nn(s) { const x=R(s); if(cmp(x,Z)<0)q.fail("negative_bound"); return x; }
  function max(xs) { let v=Z; for(const x of xs)if(cmp(x,v)>0)v=x; return v; }
  function positive(x) { return cmp(x,Z)>0?x:Z; }
  function policyError(x) {
    obj(x,["residual","defect","lipschitz","child_error"]);
    const r=nn(x.residual), e=nn(x.defect), L=nn(x.lipschitz), c=nn(x.child_error);
    return {error:T(add(add(r,e),mul(L,c)))};
  }
  function optimalityRow(x) {
    obj(x,["rho","alpha","selected","actions"]);
    const rho=nn(x.rho), alpha=nn(x.alpha);
    const aa=arr(x.actions,1,3);
    const selected=q.integer(x.selected,0,aa.length-1,"selected_index");
    const actions=aa.map(a=>{
      obj(a,["defect","lipschitz","opt_child_error","actor_child_error"]);
      return {e:nn(a.defect),L:nn(a.lipschitz),v:nn(a.opt_child_error),u:nn(a.actor_child_error)};
    });
    const a=actions[selected];
    const optimal=add(rho,max(actions.map(z=>add(z.e,mul(z.L,z.v)))));
    const actor=add(add(add(rho,alpha),a.e),mul(a.L,a.u));
    return {optimal_error:T(optimal),actor_error:T(actor),conditional_gap_bound:T(add(optimal,actor))};
  }
  function incumbentRow(x) {
    obj(x,["estimate","critic","defect","lipschitz","child_error","self_error","child_loss"]);
    const estimate=R(x.estimate), critic=R(x.critic), e=nn(x.defect), L=nn(x.lipschitz);
    const child=nn(x.child_error), self=nn(x.self_error), loss=nn(x.child_loss);
    const observed=sub(estimate,critic);
    const margin=sub(sub(sub(observed,e),mul(L,child)),self);
    return {estimated_advantage:T(observed),advantage_lower:T(margin),
      conditional_loss_bound:T(positive(sub(mul(L,loss),margin))),
      conditional_local_nondecrease:cmp(margin,Z)>=0};
  }
  function resourceRow(x) {
    obj(x,["estimated","upper_defect","budget"]);
    const estimates=arr(x.estimated,1,4), defects=arr(x.upper_defect,1,4), budgets=arr(x.budget,1,4);
    if(defects.length!==estimates.length||budgets.length!==estimates.length)q.fail("resource_dimension");
    const upper=[], margin=[];
    let feasible=true;
    for(let i=0;i<estimates.length;i++){
      const u=add(R(estimates[i]),nn(defects[i])), m=sub(R(budgets[i]),u);
      upper.push(T(u));margin.push(T(m));if(cmp(m,Z)<0)feasible=false;
    }
    return {upper,margin,conditional_feasible:feasible};
  }
  function compareRoots(x) {
    obj(x,["candidate","candidate_error","incumbent","incumbent_error","threshold"]);
    const c=R(x.candidate),ce=nn(x.candidate_error),i=R(x.incumbent),ie=nn(x.incumbent_error),t=nn(x.threshold);
    const lower=sub(sub(c,ce),add(i,ie));
    return {gain_lower:T(lower),strict_gain_if_both_policies_certified:cmp(lower,t)>0};
  }
  function noiseRegressionBound(x) {
    obj(x,["kappa","covariance_error","rhs_error","noise_bound","continuation_bound"]);
    const k=nn(x.kappa),s=nn(x.covariance_error),b=nn(x.rhs_error),M=nn(x.noise_bound),Y=nn(x.continuation_bound);
    if(cmp(k,Z)<=0||cmp(s,k)>=0)q.fail("covariance_uncertified");
    const remaining=sub(k,s);
    return {z_error:T(add(div(b,remaining),div(mul(s,mul(M,Y)),mul(k,remaining))))};
  }
  function backupDefect(x) {
    obj(x,["tv","span","step","driver_error","driver_z_lipschitz","z_error"]);
    const tv=nn(x.tv),S=nn(x.span),h=nn(x.step),f=nn(x.driver_error),L=nn(x.driver_z_lipschitz),z=nn(x.z_error);
    if(cmp(tv,O)>0)q.fail("tv_range");
    return {backup_error:T(add(mul(tv,S),mul(h,add(f,mul(L,z)))))};
  }
  return Object.freeze({policyError,optimalityRow,incumbentRow,resourceRow,compareRoots,noiseRegressionBound,backupDefect});
}
