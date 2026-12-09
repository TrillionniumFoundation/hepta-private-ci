"use strict";
// Exact finite comparison. No RNG, NN, optimizer, training data or provider.
function runStateCostCheck() {
  const gcd=(x,y)=>y?gcd(y,x%y):x<0n?-x:x;
  class Q{
    constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);this.n=n/g;this.d=d/g;}
    a(y){return new Q(this.n*y.d+y.n*this.d,this.d*y.d)}
    s(y){return new Q(this.n*y.d-y.n*this.d,this.d*y.d)}
    m(y){return new Q(this.n*y.n,this.d*y.d)}
    dby(y){return new Q(this.n*y.d,this.d*y.n)}
    cmp(y){return this.n*y.d>y.n*this.d?1:this.n*y.d<y.n*this.d?-1:0}
    str(){return this.n+"/"+this.d}
  }
  const q=(n,d=1)=>new Q(n,d),z=q(0),o=q(1),half=q(1,2),fourth=q(1,4);
  const eq=(x,y)=>x.cmp(y)===0,assert=(b,r)=>{if(!b)throw Error(r)};
  const add=xs=>xs.reduce((u,x)=>u.a(x),z),dot=(p,v)=>add(p.map((x,j)=>x.m(v[j])));
  const acts=["text","image","stop"],realcost=[q(2),q(1),z],budget=2,J=2;
  const states=[0,1,2,3].map(j=>({x:j>>1,w:j%2,weight:(j>>1)===(j%2)?q(3,8):q(1,8)}));
  const lift=(s,a)=>{
    // i0=1/4, L=m_next/2=1/2, G in {1,2}; STOP conditional value is known.
    const F=s.x===s.w?q(9,10):q(23,20);
    if(a===2){const u=half.dby(F.s(fourth));return {Q:F,u,keep:o.s(u),redraw:u,cap:z,m:z,trials:z,failStopCoins:z,t:z}}
    const p=a===s.w?q(5,8):q(7,8),i=[fourth,half][a],beta=[half,q(1,3)][a];
    const d=i.s(fourth).a(beta),gamma=beta.dby(d),alpha=half.dby(d);
    const t=o.s(p).m(o.s(gamma)),u=alpha.m(p).dby(o.s(t)),Qv=i.a(beta.dby(p));
    assert(eq(u,half.dby(Qv.s(fourth))),"shifted reciprocal factory");
    // Exhaustive J raw-attempt mass recursion, thinning before the first attempt.
    let keep=o.s(alpha),completeTrue=z,live=alpha,trials=z;
    for(let j=0;j<J;j++){trials=trials.a(live);completeTrue=completeTrue.a(live.m(p));
      keep=keep.a(live.m(o.s(p)).m(gamma));live=live.m(t)}
    const cap=live,redraw=completeTrue.a(cap),m=cap.m(o.s(p)).m(gamma).dby(o.s(t));
    assert(eq(keep.a(redraw),o)&&eq(redraw,u.a(m)),"censored joint law, not cap treated as failed");
    assert(trials.cmp(q(J))<=0,"exceeded per-decision simulation budget");
    return {Q:Qv,u,keep,redraw,cap,m,trials,failStopCoins:trials.m(o.s(p)),t};
  };
  const kernels=states.map(s=>acts.map((_,a)=>lift(s,a))),onehot=a=>acts.map((_,j)=>q(j===a?1:0));
  // Prespecified soft feedback actor; it is not a fitted neural checkpoint.
  const prior=states.map(s=>{const a=s.x===s.w?s.w:2;return acts.map((_,j)=>j===a?q(2,3):q(1,6))});
  const expected=xs=>dot(states.map(s=>s.weight),xs);
  const evalPolicy=pi=>{
    const us=pi.map((p,j)=>fourth.a(half.dby(dot(p,kernels[j].map(r=>r.u)))));
    return {U:o.dby(expected(us.map(u=>o.dby(u)))),real:expected(pi.map(p=>dot(p,realcost)))};
  };
  const mapToPi=(idx,variable)=>states.map(s=>onehot(idx[variable==="all"?2*s.x+s.w:variable==="x"?s.x:0]));
  const best=(n,key)=>{
    let best=null;for(let v=0;v<3**n;v++){let code=v,indices=[];for(let k=0;k<n;k++){indices.push(code%3);code=Math.floor(code/3)}
      const score=evalPolicy(mapToPi(indices,key));if(!best||score.U.cmp(best.U)>0)best={...score,rule:indices.map(a=>acts[a])}}
    return best;
  };
  const improved=(capped)=>prior.map((p,j)=>{
    const rows=kernels[j],redraw=rows.map(r=>capped?r.redraw:r.u),bar=dot(p,redraw);
    const result=p.map((v,a)=>v.m(o.a(bar).s(redraw[a]))),u=rows.map(r=>r.u),qbar=dot(p,u);
    let enumerated=acts.map(()=>z);
    for(let a=0;a<acts.length;a++)for(let b=0;b<acts.length;b++){
      const m=p[a].m(p[b]),stay=m.m(o.s(redraw[a]));enumerated[a]=enumerated[a].a(stay);
      enumerated[b]=enumerated[b].a(m.m(redraw[a]));}
    assert(result.every((v,k)=>eq(v,enumerated[k]))&&eq(add(result),o),"complete choice enumeration");
    const varq=dot(p,u.map(v=>v.s(qbar).m(v.s(qbar))));const m=rows.map(r=>r.m),mbar=dot(p,m);
    const cov=dot(p,u.map((v,k)=>v.s(qbar).m(m[k].s(mbar))));
    assert(eq(dot(result,u),qbar.s(varq).s(capped?cov:z)),"lifted local advantage");return result;
  });
  const fixed=best(1,"none"),input=best(2,"x"),ceiling=best(4,"all"),soft=evalPolicy(prior);
  const adaptive=evalPolicy(improved(false)),capped=evalPolicy(improved(true));
  const desc=t=>({global_U:t.U.str(),expected_real_delivery_cost:t.real.str(),...t.rule&&{rule:t.rule}});
  // Deterministic maximizers suffice within each observation class: p/(i0*p+L) is concave.
  assert(fixed.U.cmp(input.U)<0&&input.U.cmp(soft.U)<0&&soft.U.cmp(capped.U)<0&&soft.U.cmp(adaptive.U)<0
        &&capped.U.cmp(ceiling.U)<0&&adaptive.U.cmp(ceiling.U)<0,"nondegenerate comparisons");
  assert(kernels.some(row=>row.some(r=>r.cap.cmp(z)>0))&&ceiling.rule.includes("stop"),"STOP and censoring exercised");
  return {status:"passed",finite_model:"four observed states; one compulsory common prefix then one decision; conditioned data-free probability law",
    immediate_reference:"i0=1/4, common reciprocal scale L=1/2; outer global harmonic over x,z",
    counts:{fixed:3,input_conditional:9,closed_loop_ceiling:81,local_uncapped_or_censored_rows:8},
    strong_fixed:desc(fixed),strong_input:desc(input),soft_feedback_actor_prespecified_not_trained:desc(soft),
    one_probe_unbounded_auxiliary_reference:desc(adaptive),one_probe_J2_simulation_attempt_cap:desc(capped),
    full_feedback_Bellman_ceiling:desc(ceiling),
    matched_J2_shadow_planning:{mean_candidate_simulated_transitions:expected(prior.map((p,j)=>dot(p,kernels[j].map(r=>r.trials)))).str(),
      mean_conditional_terminal_G_and_reciprocal_coin_calls:expected(prior.map((p,j)=>dot(p,kernels[j].map(r=>r.trials)))).str(),
      mean_factory_failure_stop_coin_calls:expected(prior.map((p,j)=>dot(p,kernels[j].map(r=>r.failStopCoins)))).str(),
      mean_independent_fallback_actor_draws:expected(prior.map((p,j)=>dot(p,kernels[j].map(r=>r.redraw)))).str(),
      first_actor_draws:1,first_thinning_coin_or_conditional_STOP_value_coin:1,
      max_modeled_calls_counting_all_six_roles:2+3*J+1,
      separate_roles:["candidate actor draw","thinning or known STOP coin","raw simulated transition","terminal G and physical Bern(1/G)","failed-trial termination coin","fallback actor draw"],
      mean_cap_probability:expected(prior.map((p,j)=>dot(p,kernels[j].map(r=>r.cap)))).str(),
      max_candidate_transition_attempts:J,all_finite_comparators_same_shadow_information_and_work_if_desired:true,
      auxiliary_coins_and_terminal_emission_work_not_converted_to_wall_time:true},
    state_order:states.map(s=>[s.x,s.w]),delivery_budget_each:budget,real_delivery_cost_by_action:realcost.map(x=>x.str()),
    remaining_delivery_tokens_have_no_terminal_utility_in_this_example:true,
    hidden_target_access:false,ordered_neural_runs:0,random_draws:0,provider_calls:0,optimizer_updates:0};
}
if(typeof module!=="undefined"){module.exports={runStateCostCheck};if(require.main===module)process.stdout.write(JSON.stringify(runStateCostCheck(),null,2)+"\n");}
