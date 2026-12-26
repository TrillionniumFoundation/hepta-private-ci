"use strict";
// One exact critic parameter update. Targets are fixed before this function; no actor certificate is inferred.
function makeFiniteCriticUpdateV1(q) {
  const R=q.read,T=q.text,Z=q.zero,O=q.one,add=q.add,sub=q.sub,mul=q.mul,div=q.div,cmp=q.cmp;
  function fit(x) {
    q.exactObject(x,["weights","targets","rate","bounds"]);
    const ws=q.array(x.weights,1,3),ts=q.array(x.targets,1,3),bb=q.array(x.bounds,2,2).map(R);
    if(ws.length!==ts.length||cmp(bb[0],bb[1])>=0)q.fail("critic_shape_or_bounds");
    const rate=R(x.rate);
    if(cmp(rate,Z)<=0||cmp(rate,O)>0)q.fail("critic_rate");
    const weights=ws.map(R),targets=ts.map(R);
    for(const v of [...weights,...targets])
      if(cmp(v,bb[0])<0||cmp(v,bb[1])>0)q.fail("critic_value_outside_box");
    const gradients=weights.map((w,i)=>sub(w,targets[i]));
    const next=weights.map((w,i)=>sub(w,mul(rate,gradients[i])));
    const half=div(O,add(O,O));
    const lossBefore=mul(half,q.sum(gradients.map(g=>mul(g,g))));
    const errorsAfter=next.map((w,i)=>sub(w,targets[i]));
    const lossAfter=mul(half,q.sum(errorsAfter.map(g=>mul(g,g))));
    for(const v of next)
      if(cmp(v,bb[0])<0||cmp(v,bb[1])>0)q.fail("critic_update_left_box");
    if(cmp(lossAfter,lossBefore)>0)q.fail("critic_loss_increased");
    return {weights_before:weights.map(T),targets:targets.map(T),rate:T(rate),
      gradient:gradients.map(T),weights_after:next.map(T),
      loss_before:T(lossBefore),loss_after:T(lossAfter),updates:1,
      target_gradient_stopped:true,loss:"one_half_sum_squared_fixed_target_errors"};
  }
  return Object.freeze({fit});
}
