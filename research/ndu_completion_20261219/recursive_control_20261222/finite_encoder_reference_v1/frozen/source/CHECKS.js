"use strict";
return function runChecks(Q,W,M,H,D,truth,progress) {
  function check(ok,label,detail={}) {
    W.bump("checks"); if(!ok) Q.fail("AssertionFailure",{label,...detail});
  }
  function equal(a,b,label) {
    W.bump("checks");
    if(Q.cmp(a,b)!==0) Q.fail("RationalMismatch",{label,actual:Q.show(a),expected:Q.show(b)});
  }
  function below(a,b,label) {
    W.bump("checks");
    if(Q.cmp(a,b)>0) Q.fail("BoundFailure",{label,actual:Q.show(a),upper:Q.show(b)});
  }
  const same=(a,b,label)=>check(JSON.stringify(a)===JSON.stringify(b),label,{a,b});
  function mapsEqual(a,b,label) {
    same(Array.from(a.keys()).sort(),Array.from(b.keys()).sort(),label+":support");
    for(const [k,p] of a) equal(p,b.get(k),label+":"+k);
    let x=Q.zero,y=Q.zero;
    for(const p of a.values()) x=Q.add(x,p);
    for(const p of b.values()) y=Q.add(y,p);
    equal(x,Q.one,label+":massA"); equal(y,Q.one,label+":massB");
  }
  function tv(a,b) {
    let total=Q.zero;
    for(const k of new Set([...a.keys(),...b.keys()])) {
      Q.work(); total=Q.add(total,Q.abs(Q.sub(a.get(k)||Q.zero,b.get(k)||Q.zero)));
    }
    return Q.div(total,Q.q(2));
  }
  const epsilon=["21/64","5/64","1/64","0"].map(Q.read);
  const delta=Q.read("1/1024"), rootResults=new Map(), encoded=new Set();
  const choose=policy=>(h,cfg)=>D.choose(policy,M.encode(h,cfg),cfg);
  const fixedHistory=(h,cfg,menu)=>menu.length>1?menu[1]:-1;
  let repeatedSuccessActions=0, bonusActions=0, maximumApproxError=Q.zero;
  let maximumApproxRegret=Q.zero, maximumTv=Q.zero;
  function inspectNode(node) {
    const {h,cfg}=node, s=M.encode(h,cfg), planned=D.plan("true",s,cfg);
    W.context({phase:"pointwise_check",cfg,h,s}); W.bump("pointwise_histories");
    encoded.add(M.profile(cfg)+"|"+M.key(s));
    same(H.legal(h,cfg),M.legal(s,cfg),"complete menu");
    equal(H.stop(h,cfg),M.stop(s,"true"),"stop utility");
    same(node.actions.map(r=>r.a),planned.actions.map(r=>r.a),"all action order");
    for(let i=0;i<node.actions.length;i++) equal(node.actions[i].value,planned.actions[i].value,"all action values");
    equal(node.value,planned.value,"history/latent value"); check(node.a===planned.a,"same deterministic tie");
    for(const a of H.legal(h,cfg).slice(1)) {
      W.bump("kernel_checks");
      check(2**H.duration(cfg,a)===M.exponent(cfg,a,"true"),"same exponent");
      const raw=H.kernel(h,a,cfg), latent=M.kernel(s,a,"true",cfg);
      check(raw.length===4 && latent.length===4,"complete four branches");
      const pushed=[];
      for(let j=0;j<4;j++) {
        const r=raw[j], l=latent[j];
        same([r.success,r.nuisance],[l.success,l.nuisance],"event identity");
        equal(r.p,l.p,"event probability");
        const child=M.encode(r.child,cfg);
        same(child,M.next(s,a,r.success,r.nuisance,cfg),"online update");
        same(child,l.child,"latent branch");
        pushed.push({p:r.p,child}); W.bump("online_updates");
      }
      mapsEqual(M.aggregate(pushed),M.aggregate(latent),"full pushed kernel");
      same(latent[0].child,latent[1].child,"failure nuisance erased");
      same(latent[2].child,latent[3].child,"success nuisance erased");
      if(s[4]&(1<<a)) {
        repeatedSuccessActions++; check(M.aggregate(latent).size===1,"already successful still legal and merged");
      }
      const priority=s[0]===0?0:3;
      if((s[4]&(1<<priority)) && a!==priority) bonusActions++;
      if(cfg.scene==="normal" && cfg.N===3) {
        const approximate=M.kernel(s,a,"approx",cfg);
        let eventDistance=Q.zero;
        for(let j=0;j<4;j++)
          eventDistance=Q.add(eventDistance,Q.abs(Q.sub(latent[j].p,approximate[j].p)));
        equal(Q.div(eventDistance,Q.q(2)),delta,"full four-event TV");
        const distance=tv(M.aggregate(latent),M.aggregate(approximate));
        below(distance,delta,"complete latent TV");
        equal(distance,(s[4]&(1<<a))?Q.zero:delta,"merged TV exact");
        if(Q.cmp(distance,maximumTv)>0) maximumTv=distance;
      }
    }
    const fixedRaw=H.evaluate(h,cfg,"fixed_history",fixedHistory);
    const fixedLift=H.evaluate(h,cfg,"fixed_lift",choose("fixed"));
    equal(fixedRaw,fixedLift,"fixed policy history/lift");
    equal(fixedRaw,D.evaluate("fixed",s,cfg),"fixed policy latent evaluation");
    const optimumLift=H.evaluate(h,cfg,"optimal_lift",choose("optimal"));
    equal(optimumLift,node.value,"optimal lift true evaluation");
    equal(optimumLift,D.evaluate("optimal",s,cfg),"optimal lifted recurrence");
    below(fixedRaw,node.value,"fixed policy below oracle");
    for(const policy of ["nominal","latency"]) {
      const actual=H.evaluate(h,cfg,policy,choose(policy));
      equal(actual,D.evaluate(policy,s,cfg),policy+" true lift");
      below(actual,node.value,policy+" cannot exceed oracle");
    }
    if(s[1]===cfg.N) same(M.legal(s,cfg),[-1],"terminal stage only stop");
    if(cfg.scene==="normal" && cfg.N===3) {
      const approximation=D.plan("approx",s,cfg);
      const error=Q.abs(Q.sub(approximation.value,node.value));
      below(error,epsilon[s[1]],"uniform optimal-value error");
      const actual=H.evaluate(h,cfg,"approx",choose("approx"));
      equal(actual,D.evaluate("approx",s,cfg),"approx policy true lift");
      const regret=Q.sub(node.value,actual);
      below(Q.zero,regret,"approx regret nonnegative");
      below(regret,Q.mul(Q.q(2),epsilon[s[1]]),"approx true policy regret");
      if(Q.cmp(error,maximumApproxError)>0) maximumApproxError=error;
      if(Q.cmp(regret,maximumApproxRegret)>0) maximumApproxRegret=regret;
    }
  }
  for(const N of [0,1,2,3]) for(const scene of ["normal","slow"]) for(const x of [0,1]) {
    const cfg=Object.freeze({N,scene});
    const h=Object.freeze({x,events:Object.freeze([])}), s=M.encode(h,cfg);
    const before=H.nodes.size, beforePlans=D.planEntries().length;
    const oracle=H.oracle(h,cfg);
    const histories=Array.from(H.nodes.values()).slice(before);
    Q.work(histories.length);
    check(histories.length===truth.history_nodes_per_root[scene][N],"independent complete history count",{N,scene,x,actual:histories.length});
    progress.current={cfg,x,oracle_action:M.label(oracle.a),oracle_value:Q.show(oracle.value),
      history_nodes:histories.length};
    const localStates=new Set();
    for(const node of histories) {
      inspectNode(node); localStates.add(M.key(M.encode(node.h,cfg)));
    }
    if(N>0) check(histories.length>localStates.size,"actual nuisance history reduction");
    const actual={}; const policies={};
    for(const policy of ["fixed","nominal","latency"]) {
      actual[policy]=H.evaluate(h,cfg,policy==="fixed"?"fixed_lift":policy,choose(policy));
      const planned=policy==="fixed"?null:D.plan(policy,s,cfg);
      policies[policy]={action:M.label(D.choose(policy,s,cfg)),
        planning_value:planned?Q.show(planned.value):null,
        true_value:Q.show(actual[policy]),regret:Q.show(Q.sub(oracle.value,actual[policy]))};
    }
    if(scene==="normal" && N===3) {
      actual.approx=H.evaluate(h,cfg,"approx",choose("approx"));
      const plan=D.plan("approx",s,cfg);
      policies.approx={action:M.label(plan.a),planning_value:Q.show(plan.value),
        true_value:Q.show(actual.approx),absolute_value_error:Q.show(Q.abs(Q.sub(plan.value,oracle.value))),
        regret:Q.show(Q.sub(oracle.value,actual.approx)),value_error_bound:"21/64",regret_bound:"21/32"};
    }
    if(N===1) {
      const expected=truth.true_N1[scene][x];
      for(const row of oracle.actions) equal(row.value,Q.read(expected.values[M.label(row.a)]),"independent N1 action truth");
      check(M.label(oracle.a)===expected.action,"independent N1 optimum");
      const nominal=D.plan("nominal",s,cfg);
      for(const row of nominal.actions)
        equal(row.value,Q.read(truth.nominal_N1[scene].values[M.label(row.a)]),"independent nominal action truth");
      check(M.label(nominal.a)==="text","nominal N1 chooses text");
      const latency=D.plan("latency",s,cfg), expectedLatency=truth.latency_N1[x];
      for(const row of latency.actions)
        equal(row.value,Q.read(expectedLatency.values[M.label(row.a)]),"independent E1 action truth");
      check(M.label(latency.a)===expectedLatency.action,"independent E1 optimum");
    }
    const row={N,scene,x,history_nodes:histories.length,encoded_states:localStates.size,
      new_planning_states:D.planEntries().length-beforePlans,oracle:{action:M.label(oracle.a),
        value:Q.show(oracle.value)},policies};
    rootResults.set(scene+"/"+N+"/"+x,{oracle:oracle.value,actual});
    W.retain(row); progress.current=null;
  }
  const normal0=rootResults.get("normal/1/0"), normal1=rootResults.get("normal/1/1");
  const population=Q.div(Q.add(Q.sub(normal0.oracle,normal0.actual.nominal),
    Q.sub(normal1.oracle,normal1.actual.nominal)),Q.q(2));
  equal(population,Q.read(truth.population_nominal_regret),"independent population regret");
  const slow=rootResults.get("slow/1/1");
  const slowRegret=Q.sub(slow.oracle,slow.actual.latency);
  equal(slowRegret,Q.read(truth.slow_latency_regret),"independent slow-clock regret");
  check(repeatedSuccessActions>0,"already-successful action coverage");
  check(bonusActions>0,"priority-success probability-bonus coverage");
  check(progress.rows.length===16,"all frozen roots complete");
  check(W.counts.history_nodes===H.nodes.size,"complete oracle state count");
  check(H.nodes.size===truth.history_nodes_per_root.total_all_sixteen_roots,"independent total history count");
  check(W.counts.pointwise_histories===H.nodes.size,"every full history checked");
  check(W.counts.latent_states===D.planEntries().length,"complete planning state count");
  check(W.counts.evaluated_histories===H.evaluations.size,"complete history evaluation count");
  check(W.counts.evaluated_latent_states===D.evaluationCount(),"complete latent evaluation count");
  check(Q.counts.rational===Q.counts.returns,"all admitted rational operations returned");
  const byKind={};
  for(const [key] of D.planEntries()) { const kind=key.split("|")[1]; byKind[kind]=(byKind[kind]||0)+1; }
  return {population_nominal_regret:Q.show(population),slow_latency_regret:Q.show(slowRegret),
    approximate_normal_N3:{delta:"1/1024",epsilon:["21/64","5/64","1/64","0"],
      maximum_pushed_TV:Q.show(maximumTv),maximum_reached_value_error:Q.show(maximumApproxError),
      maximum_reached_policy_regret:Q.show(maximumApproxRegret),root_regret_upper:"21/32"},
    coverage:{root_profiles:16,history_nodes:H.nodes.size,encoded_states:encoded.size,
      planning_states_by_kind:byKind,latent_evaluation_states:D.evaluationCount(),
      history_evaluation_states:H.evaluations.size,repeated_success_legal_actions:repeatedSuccessActions,
      priority_bonus_legal_actions:bonusActions}};
};
