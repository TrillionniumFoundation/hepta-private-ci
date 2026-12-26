"use strict";
// One fixed execution only. Expected values below were derived by hand; this source is not an actual receipt.
function checkFixedCriticActorV1(makeArithmetic,makeControl,makeBounds,makeFit,runFixed) {
  const records=[];let result=null,phase="run_once";
  function check(name,actual,expected) {
    if(records.length>=98)throw Object.assign(new Error("assertion_cap"),{code:"assertion_cap"});
    const passed=JSON.stringify(actual)===JSON.stringify(expected);
    records.push({name,actual,expected,passed});
    if(!passed)throw Object.assign(new Error("fixed_oracle_"+name),{code:"fixed_oracle_"+name});
  }
  try {
    result=runFixed(makeArithmetic,makeControl,makeBounds,makeFit);phase="fixed_oracles";
    check("complete",result.status,"complete");
    check("model_identity",result.model_identity_equal,true);
    check("epoch",result.model.epoch,"synthetic-critic-actor-epoch-1");
    check("state_order",result.model.nodes.map(x=>x.id),["L","R","root"]);
    check("incumbent_policy",result.incumbent.policy,[0,0,0]);
    check("incumbent_values",result.incumbent.values,["1/2","3/4","1/4"]);
    check("incumbent_resources",result.incumbent.root_resources,["1","-1/2","1/4","0"]);
    check("committed_actor",result.committed_actor,[1,1,1]);
    check("one_critic_update",result.fit.updates,1);
    check("weights_before",result.fit.weights_before,["0","0","1/4"]);
    check("fixed_targets",result.fit.targets,["1/2","3/4","1/4"]);
    check("gradient",result.fit.gradient,["-1/2","-3/4","0"]);
    check("weights_after",result.fit.weights_after,["1/2","3/4","1/4"]);
    check("fixed_rate",result.fit.rate,"1");
    check("loss_before",result.fit.loss_before,"13/32");
    check("loss_after",result.fit.loss_after,"0");
    check("targets_stopped",result.fit.target_gradient_stopped,true);
    check("loss_definition",result.fit.loss,"one_half_sum_squared_fixed_target_errors");
    const expected=[
      {name:"no_update",policy:[1,1,0],accepted:false,rejection:"no_strict_gain",
        alpha:["0","0","0"],rho:["1/2","3/4","0"],rhoStar:["3/4","1","0"],error:["1/2","3/4","0"],
        lower:"0",gain:"0",values:["3/4","1","1/4"],resources:["1","-1/2","1/4","0"],
        path:0,feasible:true,local:["1/4","1/4","0"]},
      {name:"trained_greedy",policy:[1,1,1],accepted:true,rejection:null,
        alpha:["0","0","0"],rho:["0","0","0"],rhoStar:["1/4","1/4","27/64"],error:["0","0","0"],
        lower:"27/64",gain:"45/64",values:["3/4","1","61/64"],resources:["1","-7/8","1/8","2"],
        path:2,feasible:true,local:["1/4","1/4","27/64"]},
      {name:"bad_resource",policy:[2,1,1],accepted:false,rejection:"conditional_resource_violation",
        alpha:[null,"0","0"],rho:["0","0","0"],rhoStar:["1/4","1/4","27/64"],error:["0","0","0"],
        lower:"27/64",gain:"13/16",values:["1","1","17/16"],resources:["1","-1","7/16","2"],
        path:2,feasible:false,local:["1/2","1/4","27/64"]},
      {name:"wrong_actor",policy:[1,1,0],accepted:false,rejection:"argmax_gap",
        alpha:["0","0","27/64"],rho:["0","0","0"],rhoStar:["1/4","1/4","27/64"],error:["0","0","0"],
        lower:"0",gain:"0",values:["3/4","1","1/4"],resources:["1","-1/2","1/4","0"],
        path:0,feasible:true,local:["1/4","1/4","0"]}];
    for(let i=0;i<4;i++) {
      const a=result.attempts[i],e=expected[i],p=e.name+"_";
      check(p+"name",a.name,e.name);
      check(p+"policy",a.selected,e.policy);
      check(p+"accepted",a.accepted,e.accepted);
      check(p+"rejection",a.rejection,e.rejection);
      check(p+"alpha",a.alpha,e.alpha);
      check(p+"incumbent_residual",a.residual_incumbent,e.rho);
      check(p+"optimal_menu_residual",a.residual_optimal_menu,e.rhoStar);
      check(p+"incumbent_error",a.incumbent_error,e.error);
      check(p+"gain_lower",a.gain_lower,e.lower);
      check(p+"actual_gain",a.actual_gain,e.gain);
      check(p+"truth_values",a.truth.values,e.values);
      check(p+"truth_resources",a.truth.root_resources,e.resources);
      check(p+"path_cost",a.truth.root_maximum_path_cost,e.path);
      check(p+"resource_gate",a.resource_certified,e.feasible);
      check(p+"complete_menu_sizes",a.menus.map(x=>x.length),[3,3,2]);
      check(p+"local_lower",a.local.map(x=>x.advantage_lower),e.local);
    }
    const w=result.work.outer,calls=result.step_calls;
    check("outer_work",w,{step_calls:50,resource_rows:47,resource_atoms:53,path_checks:53,
      policy_truth_passes:5,menu_passes:4,actor_state_choices:12,critic_td_targets:3,
      critic_updates:1,actor_commits:1,attempts:4,identity_checks:52});
    check("finite_semantic_work",["actions","atoms","neural_units","states","q32_products","policies"]
      .map(k=>result.work.steps[k]),[50,56,12,0,0,0]);
    check("call_count",calls.length,50);
    check("all_finite_steps_complete",calls.every(c=>c.response.status==="complete"),true);
    check("full_menu_calls",calls.filter(c=>c.tag.endsWith("_menu")).length,32);
    check("target_calls",calls.filter(c=>c.tag==="fixed_td_target").length,3);
    check("truth_calls",calls.filter(c=>c.tag==="initial_incumbent"||c.tag.endsWith("_truth")).length,15);
    check("selected_conditional_resources",result.attempts.map(a=>a.selected.map((k,i)=>
      a.menus[i][k].resource.certificate.conditional_feasible)),
      [[true,true,true],[true,true,true],[false,true,true],[true,true,true]]);
    const rootMenu=calls[result.attempts[1].menus[2][1].call].response.result;
    check("root_derivative_bounds",{lower:rootMenu.bracket_lower,upper:rootMenu.bracket_upper,L:rootMenu.lipschitz},
      {lower:["3/4","5/4"],upper:["7/8","11/8"],L:"9/8"});
    check("root_critic_backup",{value:rootMenu.value,z:rootMenu.z},{value:"43/64",z:"1/8"});
    const rootTruth=calls[result.attempts[1].truth.states[2].call].response.result;
    check("root_truth_backup",{value:rootTruth.value,z:rootTruth.z},{value:"61/64",z:"1/8"});
    check("bad_L_in_every_menu",result.attempts.every(a=>a.menus[0][2].id==="L_pixel_bad"&&
      !a.menus[0][2].resource.certificate.conditional_feasible),true);
    check("bad_R_in_every_menu",result.attempts.every(a=>a.menus[1][2].id==="R_pixel_bad"&&
      !a.menus[1][2].resource.certificate.conditional_feasible),true);
    check("all_child_and_reduction_caps",calls.every(c=>Object.keys(c.response.caps).every(k=>
      c.response.work[k]<=c.response.caps[k]))&&Object.keys(result.caps.reductions).every(k=>
      result.work.reductions[k]<=result.caps.reductions[k]),true);
    check("no_generator_or_external_numeric_work",[result.generator_parameter_updates,result.neural_model_evaluations,
      result.reverse_ad_calls,result.new_exp,result.new_log],[0,0,0,0,0]);
    check("sequential_complete_records",calls.every((c,i)=>c.number===i&&c.request.operation==="step"),true);
    if(records.length!==98)throw Object.assign(new Error("fixed_assertion_count"),{code:"fixed_assertion_count"});
    return {schema:"hepta.fixed-critic-actor.checks.v1",status:"complete",assertions:records.length,
      attempts:4,accepted_actor_updates:1,expected_certificate_rejections:3,records,result};
  } catch(e) {
    return {schema:"hepta.fixed-critic-actor.checks.v1",status:"rejected",phase,
      first_error:typeof e.code==="string"?e.code:"unexpected_exception",
      exception_name:typeof e.name==="string"?e.name:"unknown",
      assertions_completed:records.length,records,result};
  }
}
