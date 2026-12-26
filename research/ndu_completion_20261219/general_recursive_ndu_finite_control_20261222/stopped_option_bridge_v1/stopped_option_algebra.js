"use strict";
// Closed-form stopped-flow reference for four fixed finite fixtures; no IO/model.
function makeStoppedOptionAlgebraV1(q) {
  const caps=Object.freeze({affine:32,quadratic:16,clock_multiplications:96,
    weighted_atoms:128,branch_gates:24,policy_maps:4,root_vertices:4,
    posterior_ratios:8,checks:64,designated_rejections:2,finite_api:5});
  const work=Object.fromEntries(Object.keys(caps).map(k=>[k,0]));
  const {zero:Z,one:O,add,sub,mul,div,cmp,Q}=q;
  function tick(k,n=1) {
    if(!Object.hasOwn(caps,k)||!Number.isSafeInteger(n)||n<0||n>caps[k]-work[k])
      q.fail("stopped_work_"+k);
    work[k]+=n;
  }
  function discount(t) {
    q.integer(t,0,8,"fixed_clock_duration"); let d=1n;
    for(let i=0;i<t;i++){tick("clock_multiplications");d=q.I("*",d,2n);}
    return Q(1n,d);
  }
  // Exact solution for F=log(2)*(equilibrium-Y); log is not evaluated here.
  function affine(y,t,equilibrium) {
    tick("affine");const d=discount(t);
    return add(equilibrium,mul(d,sub(y,equilibrium)));
  }
  // Exact solution on a segment remaining in [0,2] for F=clip(Y)^2/2.
  function quadratic(y,h) {
    tick("quadratic");
    if(cmp(y,Z)<0||cmp(y,Q(2n))>0||cmp(h,Z)<0||cmp(h,O)>0)
      q.fail("quadratic_input_domain");
    const denominator=sub(O,div(mul(h,y),Q(2n)));
    if(cmp(denominator,Z)<=0)q.fail("quadratic_denominator");
    const value=div(y,denominator);
    if(cmp(value,Q(2n))>0)q.fail("quadratic_flow_leaves_clip_domain");
    return value;
  }
  function expectation(ps,ys) {
    q.array(ps,1,4);q.array(ys,ps.length,ps.length);
    let mass=Z,value=Z;
    for(let i=0;i<ps.length;i++){
      tick("weighted_atoms");
      if(cmp(ps[i],Z)<=0)q.fail("positive_physical_probability");
      mass=add(mass,ps[i]);value=add(value,mul(ps[i],ys[i]));
    }
    if(cmp(mass,O)!==0)q.fail("physical_probability_sum");
    return value;
  }
  function branch(t,spent,duration,cost,deadline,budget) {
    tick("branch_gates");
    if([t,spent,duration,cost,deadline,budget].some(v=>cmp(v,Z)<0))
      q.fail("negative_clock_or_cost");
    const end=add(t,duration),total=add(spent,cost);
    return {end,total,feasible:cmp(end,deadline)<=0&&cmp(total,budget)<=0};
  }
  function minimum(xs) {
    q.array(xs,1,4);let out=xs[0];
    for(let i=1;i<xs.length;i++)if(cmp(xs[i],out)<0)out=xs[i];
    return out;
  }
  function maximum(xs) {
    q.array(xs,1,4);let out=xs[0];
    for(let i=1;i<xs.length;i++)if(cmp(xs[i],out)>0)out=xs[i];
    return out;
  }
  return Object.freeze({caps,work,tick,discount,affine,quadratic,expectation,
    branch,minimum,maximum});
}
