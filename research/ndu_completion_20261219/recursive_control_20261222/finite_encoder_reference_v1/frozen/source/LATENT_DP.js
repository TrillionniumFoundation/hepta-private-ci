"use strict";
return function makeLatentDp(Q,W,M) {
  const plans=new Map(), evaluations=new Map();
  function planKey(kind,s,cfg) {
    // The nominal policy deliberately forgets public x. It is not a posterior.
    return M.profile(cfg)+"|"+kind+"|"+(kind==="nominal"?s.slice(1).join(","):M.key(s));
  }
  function plan(kind,s,cfg) {
    if(!["true","nominal","latency","approx"].includes(kind)) Q.fail("PlanningKind",{kind});
    if(kind==="approx" && (cfg.scene!=="normal" || cfg.N!==3))
      Q.fail("ApproximateProfile",{cfg});
    M.valid(s,cfg); const key=planKey(kind,s,cfg);
    if(plans.has(key)) return plans.get(key);
    W.bump("latent_states"); W.context({phase:"latent_plan",kind,cfg,s});
    const actions=[{a:-1,value:M.stop(s,kind)}]; let best=actions[0];
    for(const a of M.legal(s,cfg).slice(1)) {
      let mean=Q.zero;
      for(const row of M.kernel(s,a,kind,cfg))
        mean=Q.add(mean,Q.mul(row.p,plan(kind,row.child,cfg).value));
      const value=Q.flow(M.exponent(cfg,a,kind),mean), candidate={a,value};
      actions.push(candidate); if(Q.cmp(value,best.value)>0) best=candidate;
    }
    const result=Object.freeze({a:best.a,value:best.value,actions:Object.freeze(actions)});
    plans.set(key,result); return result;
  }
  function choose(policy,s,cfg) {
    if(policy==="fixed") { const menu=M.legal(s,cfg); return menu.length>1?menu[1]:-1; }
    return plan(policy==="optimal"?"true":policy,s,cfg).a;
  }
  function evaluate(policy,s,cfg) {
    const key=M.profile(cfg)+"|"+policy+"|"+M.key(s);
    if(evaluations.has(key)) return evaluations.get(key);
    W.bump("evaluated_latent_states"); W.context({phase:"latent_policy",policy,cfg,s});
    const a=choose(policy,s,cfg);
    if(!M.legal(s,cfg).includes(a)) Q.fail("LatentIllegalPolicy",{policy,s,cfg,a});
    let value;
    if(a===-1) value=M.stop(s,"true");
    else {
      let mean=Q.zero;
      for(const row of M.kernel(s,a,"true",cfg))
        mean=Q.add(mean,Q.mul(row.p,evaluate(policy,row.child,cfg)));
      value=Q.flow(M.exponent(cfg,a,"true"),mean);
    }
    evaluations.set(key,value); return value;
  }
  return Object.freeze({plan,choose,evaluate,planKey,
    planEntries:()=>Array.from(plans.entries()),
    evaluationCount:()=>evaluations.size});
};
