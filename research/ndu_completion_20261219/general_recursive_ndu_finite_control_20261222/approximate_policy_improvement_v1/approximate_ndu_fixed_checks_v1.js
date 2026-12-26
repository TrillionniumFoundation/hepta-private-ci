"use strict";
// Four new rational fixtures. No old qualification, solve, model, host or file IO.
function runApproxNduFixedChecksV1(makeArithmetic, makeFinite, makeBounds) {
  const stepCaps={integer_ops:40000,gcd_steps:20000,rational_ops:5000,comparisons:5000,input_rationals:64,
    states:0,actions:1,atoms:2,neural_units:0,q32_products:0,policies:0};
  const reductionCaps={integer_ops:100000,gcd_steps:100000,rational_ops:10000,comparisons:10000,input_rationals:1024,
    states:0,actions:0,atoms:0,neural_units:0,q32_products:0,policies:0};
  const calls=[],checks=[],cases=[],stepWork=Object.fromEntries(Object.keys(stepCaps).map(k=>[k,0]));
  stepWork.max_integer_bits=0;
  let q=null, activeCase=null, activeOperation=null, firstError=null;
  function stop(code) { const e=new Error(code);e.code=code;throw e; }
  function check(id,actual,expected) {
    if(checks.length>=128)stop("fixture_assertion_cap");
    const r={id,actual,expected,passed:actual===expected};checks.push(r);
    if(!r.passed)stop("oracle_"+id);
  }
  try {
    q=makeArithmetic(reductionCaps);
    const b=makeBounds(q),engine=makeFinite(makeArithmetic);
    const R=q.read,T=q.text,Z=q.zero,O=q.one,add=q.add,sub=q.sub,mul=q.mul,div=q.div,cmp=q.cmp;
    function eq(id,actual,expected) { check(id,cmp(R(actual),R(expected))===0,true); }
    function max(a,c) { return cmp(a,c)>=0?a:c; }
    function atom(p,y,cost=0,m="0",gamma="0") {
      return {p,m,r:"0",beta:"0",gamma,relu:[],cost_units:cost,y};
    }
    function step(id,atoms,noise=0,floor="0",kind="emit",budget=0) {
      if(calls.length>=14)stop("fixture_step_cap");
      const request={operation:"step",payload:{bounds:["0","1"],budget_units:budget,
        action:{id:"fixture_action",kind,h:"1",noise_dimension:noise,variance_floor:floor,
          require_full_span:noise===1,atoms}}};
      const rec={id,request,response:null};calls.push(rec);activeOperation=id;
      const out=engine.execute(request,stepCaps);rec.response=out;
      if(out.work!==null&&out.work!==undefined){
        for(const k of Object.keys(stepCaps)){
          if(!Number.isSafeInteger(out.work[k])||out.work[k]<0||out.work[k]>stepCaps[k])stop("invalid_child_work");
          stepWork[k]+=out.work[k];
        }
        stepWork.max_integer_bits=Math.max(stepWork.max_integer_bits,out.work.max_integer_bits);
      }
      check(id+"_complete",out.status,"complete");activeOperation=null;return out.result;
    }
    function fixture(name,run) {
      activeCase=name;const record={name,status:"started",result:null};cases.push(record);
      record.result=run();record.status="complete";activeCase=null;
    }
    function operatorWithoutValues(request) {
      const a=request.payload.action;
      return {bounds:request.payload.bounds,budget_units:request.payload.budget_units,
        action:{...a,atoms:a.atoms.map(({y,...rest})=>rest)}};
    }
    fixture("F1_certified_policy_improvement",()=>{
      const lp=step("F1_L_old",[atom("1","1/4")]),rp=step("F1_R_old",[atom("1","1/2")]);
      const ls=step("F1_L_new",[atom("1","3/4")]),rs=step("F1_R_new",[atom("1","1")]);
      const old=step("F1_root_old",[atom("1/2",lp.value),atom("1/2",rp.value)],0,"0","refine");
      const newer=step("F1_root_new",[atom("1/2",ls.value),atom("1/2",rs.value)],0,"0","refine");
      const critic=step("F1_root_critic",[atom("1/2","1/3"),atom("1/2","5/12")],0,"0","refine");
      eq("F1_L_old",lp.value,"1/4");eq("F1_R_old",rp.value,"1/2");
      eq("F1_L_new",ls.value,"3/4");eq("F1_R_new",rs.value,"1");
      eq("F1_old",old.value,"3/8");eq("F1_new",newer.value,"7/8");eq("F1_critic",critic.value,"3/8");
      const eL=b.policyError({residual:T(q.abs(sub(R("1/3"),R(lp.value)))),defect:"0",lipschitz:"1",child_error:"0"});
      const eR=b.policyError({residual:T(q.abs(sub(R("5/12"),R(rp.value)))),defect:"0",lipschitz:"1",child_error:"0"});
      const eRoot=b.policyError({residual:T(q.abs(sub(R("3/8"),R(critic.value)))),defect:"0",lipschitz:"1",
        child_error:T(max(R(eL.error),R(eR.error)))});
      eq("F1_error_L",eL.error,"1/12");eq("F1_error_R",eR.error,"1/12");eq("F1_error_root",eRoot.error,"1/12");
      const left=b.incumbentRow({estimate:ls.value,critic:"1/3",defect:"0",lipschitz:"1",
        child_error:"0",self_error:eL.error,child_loss:"0"});
      const right=b.incumbentRow({estimate:rs.value,critic:"5/12",defect:"0",lipschitz:"1",
        child_error:"0",self_error:eR.error,child_loss:"0"});
      const root=b.incumbentRow({estimate:critic.value,critic:"3/8",defect:"0",lipschitz:"1",
        child_error:eRoot.error,self_error:eRoot.error,child_loss:"0"});
      eq("F1_left_margin",left.advantage_lower,"1/3");eq("F1_right_margin",right.advantage_lower,"1/2");
      eq("F1_general_root_margin",root.advantage_lower,"-1/6");
      check("F1_root_operator_identity",JSON.stringify(operatorWithoutValues(calls[4].request))===
        JSON.stringify(operatorWithoutValues(calls[5].request)),true);
      const rootIdentity="0";eq("F1_identity_advantage",rootIdentity,"0");
      const weighted=T(mul(R("1/2"),add(R(left.advantage_lower),R(right.advantage_lower))));
      eq("F1_linear_root_gain_lower",weighted,"5/12");eq("F1_true_gain",T(sub(R(newer.value),R(old.value))),"1/2");
      const decision=b.compareRoots({candidate:newer.value,candidate_error:"0",incumbent:"3/8",
        incumbent_error:eRoot.error,threshold:"0"});
      eq("F1_independent_root_interval",decision.gain_lower,"5/12");
      check("F1_strict_root_certificate",decision.strict_gain_if_both_policies_certified,true);
      return {old:old.value,new:newer.value,errors:{eL,eR,eRoot},left,right,conservative_root:root,
        root_operator_identity_advantage:rootIdentity,linear_root_gain_lower:weighted,decision,
        physical_cost_profile:"all stages zero; the nonzero resource counterexample is F3"};
    });
    fixture("F2_noise_model_is_part_of_backup",()=>{
      const a=step("F2_true",[atom("1/2","0",0,"-1","1/4"),atom("1/2","1",0,"1","1/4")],1,"1");
      const h=step("F2_surrogate",[atom("1/2","0",0,"-1/2","1/4"),atom("1/2","1",0,"1/2","1/4")],1,"1/4");
      eq("F2_true_value",a.value,"5/8");eq("F2_surrogate_value",h.value,"3/4");
      eq("F2_covariance",a.covariance,"1");eq("F2_surrogate_covariance",h.covariance,"1/4");
      eq("F2_z",a.z,"1/2");eq("F2_surrogate_z",h.z,"1");
      check("F2_true_comparison",JSON.stringify(a.bracket_lower),JSON.stringify(["3/4","5/4"]));
      check("F2_surrogate_comparison",JSON.stringify(h.bracket_lower),JSON.stringify(["1/2","3/2"]));
      eq("F2_true_L",a.lipschitz,"1");eq("F2_surrogate_L",h.lipschitz,"1");
      check("F2_full_span",JSON.stringify([a.residual,a.euler_residual,h.residual,h.euler_residual]),
        JSON.stringify([["0","0"],["0","0"],["0","0"],["0","0"]]));
      const coarse=b.noiseRegressionBound({kappa:"1",covariance_error:"3/4",rhs_error:"1/4",
        noise_bound:"1",continuation_bound:"1"});
      eq("F2_inverse_bound",coarse.z_error,"4");
      const difference=T(mul(R("1/4"),sub(div(O,mul(R("2"),R("1/2"))),div(O,mul(R("2"),O)))));
      eq("F2_whole_box_coefficient",difference,"1/8");
      const sharp=b.backupDefect({tv:"0",span:"2",step:"1",driver_error:"0",driver_z_lipschitz:"1/4",z_error:"1/2"});
      eq("F2_sharp_defect",sharp.backup_error,"1/8");
      eq("F2_actual_defect",T(q.abs(sub(R(a.value),R(h.value)))),"1/8");
      return {probability_coefficient_tv:"0",noise_atom_sup_difference:"1/2",true_value:a.value,
        surrogate_value:h.value,coarse,sharp,whole_box_difference_coefficient:difference,
        interpretation:"The joint law changed: equal observable probability coefficients are not equal designated-noise atoms."};
    });
    fixture("F3_zero_utility_error_does_not_certify_budget",()=>{
      const safe=step("F3_safe",[atom("1","0")],0,"0","emit",1);
      const model=step("F3_model_cost",[atom("1/2","1",0),atom("1/2","1",1)],0,"0","emit",1);
      const truth=step("F3_true_cost",[atom("49/100","1",0),atom("51/100","1",1)],0,"0","emit",1);
      eq("F3_safe_value",safe.value,"0");eq("F3_model_value",model.value,"1");eq("F3_true_value",truth.value,"1");
      eq("F3_model_cost",model.physical_expected_cost,"1/2");eq("F3_true_cost",truth.physical_expected_cost,"51/100");
      const delta=T(div(add(q.abs(sub(R("49/100"),R("1/2"))),q.abs(sub(R("51/100"),R("1/2")))),R("2")));
      eq("F3_tv",delta,"1/100");
      const low=b.resourceRow({estimated:[model.physical_expected_cost],upper_defect:[delta],budget:["1/2"]});
      const higher=b.resourceRow({estimated:[model.physical_expected_cost],upper_defect:[delta],budget:["51/100"]});
      eq("F3_low_margin",low.margin[0],"-1/100");check("F3_low_rejected",low.conditional_feasible,false);
      eq("F3_higher_margin",higher.margin[0],"0");check("F3_higher_accepted",higher.conditional_feasible,true);
      const exactUtility=b.optimalityRow({rho:"0",alpha:"0",selected:1,actions:[
        {defect:"0",lipschitz:"1",opt_child_error:"0",actor_child_error:"0"},
        {defect:"0",lipschitz:"1",opt_child_error:"0",actor_child_error:"0"}]});
      eq("F3_utility_only_gap",exactUtility.conditional_gap_bound,"0");
      return {fixed_terminal_utilities:[["0"],["1","1"]],utility_only:exactUtility,
        budget_at_original_threshold:low,budget_at_distinct_higher_threshold:higher,
        original_certified_menu:["safe"],support_complete:true,maximum_branch_cost:"1",path_budget:"1",
        interpretation:"The zero utility bound concerns these fixed terminal vectors; its risky action is outside the original feasible menu."};
    });
    fixture("F4_argmax_gap_is_necessary_and_tight",()=>{
      const bad=step("F4_selected",[atom("1","0")]),best=step("F4_best",[atom("1","1/4")]);
      const critic=R(best.value),rho=T(q.abs(sub(critic,max(R(bad.value),R(best.value)))));
      const alpha=T(sub(max(R(bad.value),R(best.value)),R(bad.value)));
      eq("F4_residual",rho,"0");eq("F4_measured_argmax_gap",alpha,"1/4");
      const certificate=b.optimalityRow({rho,alpha,selected:0,actions:[
        {defect:"0",lipschitz:"1",opt_child_error:"0",actor_child_error:"0"},
        {defect:"0",lipschitz:"1",opt_child_error:"0",actor_child_error:"0"}]});
      eq("F4_optimal_error",certificate.optimal_error,"0");eq("F4_actor_error",certificate.actor_error,"1/4");
      eq("F4_root_gap_bound",certificate.conditional_gap_bound,"1/4");
      eq("F4_true_root_gap",T(sub(R(best.value),R(bad.value))),"1/4");
      check("F4_claim_alpha_zero_rejected",cmp(R(alpha),Z)<=0,false);
      return {critic:T(critic),rho,alpha,selected:bad.value,optimum:best.value,certificate};
    });
    check("total_step_calls",calls.length,14);check("total_cases",cases.length,4);
    check("total_actions",stepWork.actions,14);check("total_atoms",stepWork.atoms,21);
    check("no_solve_states",stepWork.states,0);check("no_enumerated_policy_maps",stepWork.policies,0);
    check("no_ReLU_units",stepWork.neural_units,0);check("no_Q32_calls",stepWork.q32_products,0);
  } catch(e) {
    firstError={code:typeof e.code==="string"?e.code:"unexpected_exception",
      name:typeof e.name==="string"?e.name:"unknown",message:String(e.message||e),active_case:activeCase,active_operation:activeOperation};
  }
  return {schema:"hepta.approximate-ndu.fixed-checks.result.v1",status:firstError===null?"complete":"failed",
    first_error:firstError,cases,checks,api_records:calls,
    work:{step:stepWork,reduction:q?{...q.work}:null,api_calls_started:calls.length,
      api_calls_returned:calls.filter(x=>x.response!==null).length,assertions:checks.length},
    caps:{step_per_call:stepCaps,reduction:reductionCaps,step_calls:14,cases:4,assertions:128},
    scope:{new_fixed_rational_fixtures_only:true,model_evaluations:0,training_steps:0,
      original20_replayed:false,original42_replayed:false,host_io:0,H_calls:0,
      missing_production_model_resource_machine_bounds_remain_unknown:true}};
}
