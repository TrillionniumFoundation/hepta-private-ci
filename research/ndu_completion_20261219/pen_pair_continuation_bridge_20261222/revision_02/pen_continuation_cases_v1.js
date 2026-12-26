"use strict";
// Fixed source-only diagnostics. Loading defines functions; the sole entry is explicit.
// No PEN execution, labels, actual teacher artifacts, timers, exp or log calls.
function runPenContinuationFixturesV1() {
  const algebra=makeNduRationalV1({integer_ops:25000,gcd_steps:15000,rational_ops:5000,
    comparisons:1000,input_rationals:256,states:0,actions:0,atoms:64,
    neural_units:0,q32_products:0,policies:0});
  const result={schema:"hepta.pen-continuation.fixed-diagnostics.v1",passed:false,
    first_error:null,fixtures:[],checks:[],calls:[],algebra_work:algebra.work,
    actual_pen:null,actual_model:null,physical_price:null,scientific_result:null};
  function check(name,okay,detail) {
    result.checks.push({name,passed:okay,detail});
    if(!okay){const e=new Error(name);e.code="fixed_assertion_failed";throw e;}
  }
  function call(name,input) {
    const got=penContinuationReferenceV1(input);
    result.calls.push({name,input,result:got});
    return got;
  }
  function at(out,name){return out.records.find(x=>x.state===name);}
  function action(name,child) {
    return {name,offset:"0",approx_offset:"0",
      atoms:[{child,p:"1",weight:"1",approx_weight:"1",duration:"1",cost:["2","2"]}]};
  }
  function terminal(id,value) {
    return {id,rank:0,time:"2",budget:["0","0"],box:["-1","0"],terminal:value,
      critic:value,incumbent:null,candidate:null,actions:[]};
  }
  function base() {
    const left=action("left","L"),right=action("right","R");
    left.atoms[0].cost=["2","0"];right.atoms[0].cost=["2","0"];
    return {schema:"hepta.pen-continuation.joint-affine.v1",epoch:"CONTINUATION_FIXED_V1",
      clock_unit:"fixture_tick",deadline:"2",resource_names:["continuation_units","paid_heads"],
      root:"Root",states:[
        terminal("A","-3/4"),terminal("B","-1/4"),terminal("C","-1/2"),
        {id:"L",rank:1,time:"1",budget:["2","2"],box:["-1","0"],terminal:null,
          critic:"-3/4",incumbent:"A",candidate:"B",actions:[action("A","A"),action("B","B")]},
        {id:"R",rank:1,time:"1",budget:["2","2"],box:["-1","0"],terminal:null,
          critic:"-1/2",incumbent:"C",candidate:"B",actions:[action("B","B"),action("C","C")]},
        {id:"Root",rank:2,time:"0",budget:["4","2"],box:["-1","0"],terminal:null,
          critic:"-3/4",incumbent:"left",candidate:"left",actions:[left,right]}
      ]};
  }
  const text=algebra.text,read=algebra.read;
  const same=(a,b)=>algebra.cmp(a,b)===0;
  function weighted(probability,value) {
    let sum=algebra.zero;
    for(let i=0;i<probability.length;i++) {
      algebra.tick("atoms");
      sum=algebra.add(sum,algebra.mul(probability[i],value[i]));
    }
    return sum;
  }
  try {
    const f1=call("F1_bootstrap_with_nonzero_actor_gap",base());
    check("F1_01_complete",f1.complete&&f1.first_error===null,{first_error:f1.first_error});
    const root1=at(f1,"Root"),left1=at(f1,"L"),right1=at(f1,"R");
    check("F1_02_root_true_gain",f1.summary.old==="-3/4"&&f1.summary.candidate==="-1/4"
      &&f1.summary.gain==="1/2"&&f1.summary.improvement_lower==="1/2"
      &&f1.summary.accept_in_explicit_finite_model===true,f1.summary);
    check("F1_03_actor_gap_and_local_gain",root1.alpha==="1/4"&&root1.rho==="0"
      &&root1.E==="0"&&root1.A==="0",{alpha:root1.alpha,rho:root1.rho,E:root1.E,A:root1.A});
    check("F1_04_left_continuation",left1.old==="-3/4"&&left1.candidate==="-1/4"
      &&left1.A==="1/2"&&left1.L==="1/2",left1);
    check("F1_05_right_continuation",right1.old==="-1/2"&&right1.candidate==="-1/4"
      &&right1.A==="1/4"&&right1.L==="1/4",right1);
    check("F1_06_critic_max_is_not_true_DP_max",root1.approximate_argmax==="right"
      &&root1.true_argmax==="left"&&root1.optimum==="-1/4",
      {critic:root1.approximate_argmax,true_DP:root1.true_argmax,optimum:root1.optimum});
    const firstActions=f1.records.flatMap(x=>x.actions||[]);
    check("F1_07_full_box_exact_model",firstActions.length===6
      &&firstActions.every(x=>x.eta==="0"&&x.defect_interval[0]==="0"
        &&x.defect_interval[1]==="0"),firstActions.map(x=>({name:x.name,eta:x.eta})));
    check("F1_08_structural_work",f1.work.states===6&&f1.work.actions===6&&f1.work.atoms===6
      &&f1.resource_component_checks===12,
      {states:f1.work.states,actions:f1.work.actions,atoms:f1.work.atoms,resources:f1.resource_component_checks});
    result.fixtures.push({name:"F1_bootstrap_with_nonzero_actor_gap",passed:true});

    const input2=base(),r2=input2.states.find(x=>x.id==="R"),q2=input2.states.find(x=>x.id==="Root");
    r2.critic="-1/4";r2.incumbent="B";r2.candidate="C";r2.box=["-1","1"];
    r2.actions.find(x=>x.name==="C").approx_offset="1/2";
    q2.critic="-1/4";q2.incumbent="right";q2.candidate="right";q2.box=["-1","1"];
    const f2=call("F2_greedy_surrogate_drift_rejected",input2);
    check("F2_01_complete",f2.complete&&f2.first_error===null,{first_error:f2.first_error});
    const child2=at(f2,"R"),root2=at(f2,"Root"),wrong=child2.actions.find(x=>x.name==="C");
    check("F2_02_misleading_surrogate",wrong.critic_backup==="0"
      &&child2.actions.find(x=>x.name==="B").critic_backup==="-1/4"
      &&child2.candidate==="-1/2",{actions:child2.actions,candidate:child2.candidate});
    check("F2_03_uniform_defect",wrong.eta==="1/2"
      &&wrong.defect_interval[0]==="-1/2"&&wrong.defect_interval[1]==="-1/2",wrong);
    check("F2_04_true_harm_rejected",f2.summary.gain==="-1/4"
      &&f2.summary.improvement_lower==="-1/4"&&!f2.summary.accept_in_explicit_finite_model,f2.summary);
    check("F2_05_model_error_not_TD_or_argmax_error",child2.alpha==="0"&&child2.rho==="0"
      &&child2.E==="0"&&child2.A==="-1/4",
      {alpha:child2.alpha,rho:child2.rho,E:child2.E,A:child2.A});
    check("F2_06_true_and_surrogate_order",child2.approximate_argmax==="C"
      &&child2.true_argmax==="B"&&root2.optimum==="-1/4",
      {surrogate:child2.approximate_argmax,true_DP:child2.true_argmax,root_optimum:root2.optimum});
    check("F2_07_no_hidden_work",f2.work.states===6&&f2.work.actions===6&&f2.work.atoms===6
      &&f2.resource_component_checks===12&&f2.true_pen_execution===false,
      {states:f2.work.states,actions:f2.work.actions,atoms:f2.work.atoms,resources:f2.resource_component_checks});
    result.fixtures.push({name:"F2_greedy_surrogate_drift_rejected",passed:true});

    const half=read("1/2"),quarter=read("1/4"),one=read("1"),zero=read("0"),two=read("2");
    const momentA=half,momentB=weighted([read("1/3"),read("2/3")],[one,quarter]);
    const rewardA=one,rewardB=weighted([read("1/3"),read("2/3")],[zero,two]);
    check("F3_01_equal_eta5_moments",same(momentA,momentB)&&text(momentB)==="1/2",
      {constant:text(momentA),lottery:text(momentB),reward_unit:"a=ln(2)/5; no log/exp evaluated"});
    check("F3_02_different_affine_utility",text(rewardA)==="1"&&text(rewardB)==="4/3",
      {constant_units:text(rewardA),lottery_units:text(rewardB)});
    const short=read("1/2"),long=read("3/2"),durationMean=weighted([half,half],[short,long]);
    const original1=weighted([half,half],[quarter,one]),original2=weighted([half,half],[one,quarter]);
    check("F3_03_equal_marginals",text(durationMean)==="1"&&text(original1)==="5/8"
      &&same(original1,original2),
      {duration_mean:text(durationMean),predeadline_moments:[text(original1),text(original2)]});
    function completedLaw(rows) {
      let moment=algebra.zero,failure=algebra.zero;
      const saved=[];
      for(const row of rows) {
        algebra.tick("atoms");
        const timedOut=algebra.cmp(row.duration,one)>0;
        const terminalMoment=timedOut?one:row.moment;
        moment=algebra.add(moment,algebra.mul(row.p,terminalMoment));
        if(timedOut) failure=algebra.add(failure,row.p);
        saved.push({p:text(row.p),duration:text(row.duration),original_moment:text(row.moment),
          terminal_moment:text(terminalMoment),deadline_failure:timedOut});
      }
      return {moment,failure,saved};
    }
    const k1=completedLaw([{p:half,duration:short,moment:quarter},{p:half,duration:long,moment:one}]);
    const k2=completedLaw([{p:half,duration:short,moment:one},{p:half,duration:long,moment:quarter}]);
    check("F3_04_joint_deadline_changes_value",text(k1.moment)==="5/8"&&text(k2.moment)==="1",
      {K1:k1.saved,K2:k2.saved,values:[text(k1.moment),text(k2.moment)]});
    check("F3_05_failure_mass_not_conditioned_away",text(k1.failure)==="1/2"
      &&text(k2.failure)==="1/2",{K1:text(k1.failure),K2:text(k2.failure)});
    result.fixtures.push({name:"F3_terminal_moment_and_marginals_do_not_identify_continuation",passed:true});

    const costRisk=weighted([quarter,read("3/4")],[two,zero]);
    const costPhysical=weighted([half,half],[two,zero]);
    check("F4_01_physical_and_risk_weights",text(costRisk)==="1/2"&&text(costPhysical)==="1",
      {wrong_risk_cost:text(costRisk),physical_cost:text(costPhysical)});
    check("F4_02_two_distinct_resource_violations",algebra.cmp(costPhysical,read("3/4"))>0
      &&algebra.cmp(two,read("3/2"))>0,
      {expected_budget:"3/4",path_budget:"3/2",costs:["2","0"]});
    const badResource=base(),br=badResource.states.find(x=>x.id==="Root");
    br.candidate="right";
    br.actions[1].atoms=[
      {child:"R",p:"1/2",weight:"1/4",approx_weight:"1/4",duration:"1",cost:["3","0"]},
      {child:"R",p:"1/2",weight:"3/4",approx_weight:"3/4",duration:"1",cost:["0","0"]}
    ];
    const f4a=call("F4_positive_branch_resource_rejection",badResource);
    check("F4_03_positive_branch_gate",!f4a.complete
      &&f4a.first_error.code==="candidate_resource_or_name"
      &&f4a.menu_admissions[f4a.menu_admissions.length-1].rejected_resources.join(",")==="right",
      {error:f4a.first_error,menus:f4a.menu_admissions});
    check("F4_04_failure_prefix_preserved",f4a.records.length===5
      &&f4a.resource_component_checks===14&&!Object.hasOwn(f4a,"summary"),
      {records:f4a.records.map(x=>x.state),resources:f4a.resource_component_checks});
    const badClock=base();
    badClock.states.find(x=>x.id==="Root").actions[1].atoms[0].duration="1/2";
    const f4b=call("F4_joint_clock_rejection",badClock);
    check("F4_05_joint_clock_gate",!f4b.complete
      &&f4b.first_error.code==="same_joint_duration_and_child_clock"
      &&f4b.records.length===0&&f4b.resource_component_checks===0,
      {error:f4b.first_error,records:f4b.records.length,resources:f4b.resource_component_checks});
    const badSupport=base();
    badSupport.states.find(x=>x.id==="Root").actions[1].atoms=[
      {child:"R",p:"0",weight:"1/4",approx_weight:"1/4",duration:"1",cost:["0","0"]},
      {child:"R",p:"1",weight:"3/4",approx_weight:"3/4",duration:"1",cost:["0","0"]}
    ];
    const f4c=call("F4_zero_mass_nonzero_transport_rejection",badSupport);
    check("F4_06_support_binding",!f4c.complete
      &&f4c.first_error.code==="zero_physical_mass_has_zero_transport"
      &&f4c.records.length===0,{error:f4c.first_error,records:f4c.records.length});
    result.fixtures.push({name:"F4_same_joint_support_clock_and_resources",passed:true});
    result.passed=true;
  } catch(error) {
    result.first_error={code:typeof error.code==="string"?error.code:"unexpected_fixture_error",
      message:String(error.message||error)};
  }
  result.summary={fixture_count:result.fixtures.length,check_count:result.checks.length,
    checks_passed:result.checks.filter(x=>x.passed).length,api_calls:result.calls.length,
    api_completed:result.calls.filter(x=>x.result.complete).length,
    api_rejected:result.calls.filter(x=>!x.result.complete).length,
    algebra_atoms:algebra.work.atoms};
  return result;
}
