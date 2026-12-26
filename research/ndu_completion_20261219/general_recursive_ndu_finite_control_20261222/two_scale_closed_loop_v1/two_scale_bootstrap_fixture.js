"use strict";
// One fixed source-only finite experiment: nontrivial bootstrap, signed generator drift, and two resource failures.
function runTwoScaleBootstrapFixtureV1(makeArithmetic,makeControl,makeFit,makeBounds) {
  const STEP={integer_ops:40000,gcd_steps:20000,rational_ops:5000,comparisons:5000,
    input_rationals:64,states:0,actions:1,atoms:2,neural_units:0,q32_products:0,policies:0};
  const REDUCE={integer_ops:1000000,gcd_steps:500000,rational_ops:100000,comparisons:50000,
    input_rationals:4096,states:0,actions:0,atoms:0,neural_units:0,q32_products:0,policies:0};
  const CAPS={step_calls:24,critic_updates:4,target_passes:4,full_menus:3,
    resource_audits:5,resource_rows:25,positive_paths:15,identity_checks:26,generator_commits:1,assertions:64};
  const work=Object.fromEntries(Object.keys(CAPS).map(k=>[k,0])),calls=[],audits=[],trials=[],checks=[],stepWork={};
  let q=null,phase="initialization",models=null,before=null,after=null,baseline=null,committed="old";
  function tick(k,n=1) {
    if(!Object.hasOwn(CAPS,k)||n>CAPS[k]-work[k])throw Object.assign(new Error("outer_cap_"+k),{code:"outer_cap_"+k});
    work[k]+=n;
  }
  function freeze(x) {if(x&&typeof x==="object"){for(const v of Object.values(x))freeze(v);Object.freeze(x);}return x;}
  function check(name,actual,expected) {
    tick("assertions");const passed=JSON.stringify(actual)===JSON.stringify(expected);
    checks.push({name,actual,expected,passed});if(!passed)q.fail("oracle_"+name);
  }
  try {
    q=makeArithmetic(REDUCE);const engine=makeControl(makeArithmetic),fit=makeFit(q),bounds=makeBounds(q);
    const R=q.read,T=q.text,Z=q.zero,O=q.one,add=q.add,sub=q.sub,mul=q.mul,div=q.div,cmp=q.cmp;
    const rootBudget=["1","0","1/4","2"],half=R("1/2");
    const profile=(id,theta,leafCosts,leafPixels,promises)=>({id,theta,leafCosts,leafPixels,promises,
      root_mu:["1"],state_order:["L","R","root"],ranks:[0,0,1],path_budgets:[1,1,2],
      objective:"fixed_root_driver_r_half_beta_half_gamma_eighth_clip_0_2",
      root_budget:rootBudget,root_emit_terminal:"31/32"});
    models=freeze([
      profile("old","0",[1,1],["1/4","1/4"],["1/4","1/4"]),
      profile("drift_bad","1/8",[1,1],["1/4","1/4"],["1/4","1/4"]),
      profile("generator_good","-1/8",[1,1],["1/4","1/4"],["1/4","1/4"]),
      profile("lift_bad","0",[2,1],["1/4","1/4"],["1/4","1/4"]),
      profile("allocation_bad","0",[1,1],["3/8","3/8"],["3/8","1/8"])]);
    before=JSON.stringify(models);
    const identity=()=>{tick("identity_checks");if(JSON.stringify(models)!==before)q.fail("epoch_changed");};
    identity();
    function row(actual,budget) {
      tick("resource_rows");
      const margins=actual.map((v,j)=>T(sub(R(budget[j]),R(v))));
      return {actual:[...actual],budget:[...budget],margins,feasible:margins.every(x=>cmp(R(x),Z)>=0)};
    }
    function resourceAudit(m) {
      tick("resource_audits");
      const child=m.leafPixels.map((x,i)=>row(["1","0",x,String(m.leafCosts[i])],["1","0",m.promises[i],"1"]));
      const allocatedPixel=T(mul(half,add(R(m.promises[0]),R(m.promises[1]))));
      const actualPixel=T(mul(half,add(R(m.leafPixels[0]),R(m.leafPixels[1]))));
      const actualCost=T(add(O,mul(half,add(q.Q(BigInt(m.leafCosts[0])),q.Q(BigInt(m.leafCosts[1]))))));
      const parent=row(["1","0",allocatedPixel,"2"],rootBudget);
      const actual=row(["1","0",actualPixel,actualCost],rootBudget);
      const alternate=row(["1","0","1/4","2"],rootBudget);
      const paths=[1+m.leafCosts[0],1+m.leafCosts[1],2];
      for(const unused of paths){void unused;tick("positive_paths");}
      const pathPass=paths.every(x=>x<=2)&&m.leafCosts.every(x=>x<=1);
      const a={model:m.id,child,parent_allocation:parent,root_actual:actual,alternate_emit:alternate,
        path_costs:paths,path_pass:pathPass,incumbent_lift:pathPass&&child.every(x=>x.feasible)&&parent.feasible&&actual.feasible};
      audits.push(a);return a;
    }
    function leafAction(m,i) {
      return {id:i===0?"L_emit":"R_emit",kind:"emit",h:"1",noise_dimension:0,
        variance_floor:"0",require_full_span:false,atoms:[{p:"1",m:"0",r:"0",beta:"0",gamma:"0",
          relu:[],cost_units:m.leafCosts[i],y:T(sub(O,R(m.theta)))}]};
    }
    function action(m,i,k,w) {
      if(i<2)return leafAction(m,i);
      if(k===1)return {id:"root_alternate_emit",kind:"emit",h:"1",noise_dimension:0,
        variance_floor:"0",require_full_span:false,atoms:[{p:"1",m:"0",r:"0",beta:"0",gamma:"0",
          relu:[],cost_units:2,y:m.root_emit_terminal}]};
      return {id:"root_refine",kind:"refine",h:"1",noise_dimension:1,variance_floor:"1",require_full_span:true,
        atoms:[-1,1].map((v,j)=>({p:"1/2",m:String(v),r:"1/2",beta:"1/2",gamma:"1/8",
          relu:[],cost_units:1,y:w[j]}))};
    }
    function step(m,i,k,w,tag) {
      identity();tick("step_calls");
      const request={operation:"step",payload:{bounds:["0","2"],budget_units:m.path_budgets[i],action:action(m,i,k,w)}};
      const record={number:calls.length,epoch:m.id,state:m.state_order[i],action:k,tag,request,response:null};
      calls.push(record);const out=engine.execute(request,STEP);record.response=out;
      if(out.work)for(const [key,value]of Object.entries(out.work)) {
        if(!Number.isSafeInteger(value)||value<0)q.fail("child_work");
        stepWork[key]=key==="max_integer_bits"?Math.max(stepWork[key]||0,value):(stepWork[key]||0)+value;
      }
      if(out.status!=="complete")q.fail("step_rejected_"+out.first_error);
      return {call:record.number,row:out.result};
    }
    function menu(m,w,tag) {
      tick("full_menus");const rows=[];
      for(let i=0;i<3;i++)rows.push(Array.from({length:i===2?2:1},(_,k)=>step(m,i,k,w,tag)));
      return rows;
    }
    function targets(m,w,tag) {
      tick("target_passes");const rows=[];
      for(let i=0;i<3;i++)rows.push(step(m,i,0,w,tag));
      return {rows,values:rows.map(x=>x.row.value)};
    }
    function normError(w,trueValues) {
      let value=Z;
      for(let i=0;i<3;i++) {const d=div(q.abs(sub(R(w[i]),R(trueValues[i]))),R(i===2?"2":"1"));
        if(cmp(d,value)>0)value=d;}
      return T(value);
    }
    phase="baseline_full_menu";
    const start=["1","1","1"],baseAudit=resourceAudit(models[0]),baseMenu=menu(models[0],start,"baseline_menu");
    baseline={epoch:"old",policy:[0,0,0],values:baseMenu.map(x=>x[0].row.value),menu:baseMenu,resources:baseAudit};
    if(!baseAudit.incumbent_lift||baseline.values.some((v,i)=>cmp(R(v),R(start[i]))!==0))q.fail("baseline_not_certified");
    function proposal(m) {
      phase=m.id+"_resource_admission";
      const audit=resourceAudit(m);
      const trial={epoch:m.id,theta:m.theta,reference_epoch:"old",resources:audit,
        fits:[],menu:null,critic_values:null,selected:null,alpha:null,
        tracking:null,weighted_error_history:null,residual_after_first_root:null,within_gain:null,model_gain:null,
        direct_gain:null,drift_bound:null,paired_gate:null,absolute_gate:null,
        accepted:false,rejection:null};
      trials.push(trial);
      if(!audit.path_pass){trial.rejection="path_budget_no_legal_lift";return trial;}
      if(!audit.incumbent_lift){trial.rejection="conditional_allocation_no_child_witness";return trial;}
      let weights=[...start];const history=[[...weights]];
      for(let k=0;k<2;k++) {
        phase=m.id+"_bootstrap_"+k;
        const target=targets(m,weights,m.id+"_targets_"+k),record={round:k,targets:target,fit:null};
        trial.fits.push(record);tick("critic_updates");
        record.fit=fit.fit({weights,targets:target.values,rate:"1",bounds:["0","2"]});
        weights=record.fit.weights_after;history.push([...weights]);
      }
      trial.residual_after_first_root=T(q.abs(sub(R(trial.fits[0].fit.weights_after[2]),R(trial.fits[1].targets.values[2]))));
      phase=m.id+"_complete_menu";
      const rows=menu(m,weights,m.id+"_final_menu");trial.menu=rows;
      const truePi=rows.map(x=>x[0].row.value);trial.critic_values=[...weights];
      if(truePi.some((v,i)=>cmp(R(v),R(weights[i]))!==0))q.fail("critic_not_resolved_after_fixed_two");
      let chosen=0;
      if(cmp(R(rows[2][1].row.value),R(rows[2][0].row.value))>0)chosen=1;
      const maximum=rows[2][chosen].row.value,candidate=maximum,newPi=truePi[2],oldPi=baseline.values[2];
      trial.selected=[0,0,chosen];trial.alpha=T(sub(R(maximum),R(candidate)));
      trial.within_gain=T(sub(R(candidate),R(newPi)));
      trial.model_gain=T(sub(R(newPi),R(oldPi)));
      trial.direct_gain=T(sub(R(candidate),R(oldPi)));
      trial.drift_bound=T(mul(half,q.abs(R(m.theta))));
      trial.weighted_error_history=history.map(w=>normError(w,truePi));
      trial.tracking=bounds.tracking({initial:trial.weighted_error_history[0],alpha:"1",kappa:"1/2",
        backup_error:"0",fit_error:"0",target_drift:"0",steps:2});
      const flags={same_objective:m.objective===models[0].objective,
        same_root_mu:JSON.stringify(m.root_mu)===JSON.stringify(models[0].root_mu),
        common_information:JSON.stringify([m.state_order,m.ranks])===JSON.stringify([models[0].state_order,models[0].ranks]),
        lifted_incumbent:audit.incumbent_lift,new_resources:audit.incumbent_lift,
        new_comparison:rows.flat().every(z=>z.row.bracket_lower.every(x=>cmp(R(x),Z)>=0)),
        actor_gap_certified:trial.alpha==="0"};
      trial.paired_gate=bounds.joint({within_gain_lower:trial.within_gain,model_gain_lower:trial.model_gain,
        threshold:"0",...flags});
      trial.absolute_gate=bounds.joint({within_gain_lower:trial.within_gain,model_gain_lower:T(q.neg(R(trial.drift_bound))),
        threshold:"0",...flags});
      trial.accepted=trial.paired_gate.accepted;trial.rejection=trial.paired_gate.reason;
      trial.candidate_value=candidate;
      trial.candidate_evaluation_reuse="Only root action can change; both child policies remain the unique Emit verified in this full menu.";
      trial.critic_target={epoch:m.id,policy:[0,0,0],stale_for_candidate:chosen!==0};
      if(trial.accepted){tick("generator_commits");committed=m.id;}
      return trial;
    }
    proposal(models[1]);proposal(models[2]);proposal(models[3]);proposal(models[4]);
    identity();after=JSON.stringify(models);phase="fixed_oracles";
    check("epoch_identity",before===after,true);
    check("epoch_names",models.map(x=>x.id),["old","drift_bad","generator_good","lift_bad","allocation_bad"]);
    check("state_order",models.every(x=>JSON.stringify(x.state_order)==='["L","R","root"]'),true);
    check("baseline_policy",baseline.policy,[0,0,0]);
    check("baseline_values",baseline.values,["1","1","1"]);
    check("baseline_resources",baseline.resources.root_actual.actual,["1","0","1/4","2"]);
    check("baseline_lift",baseline.resources.incumbent_lift,true);
    check("baseline_menu",baseline.menu.map(x=>x.length),[1,1,2]);
    check("root_L",baseline.menu[2][0].row.lipschitz,"1/2");
    check("root_brackets",[baseline.menu[2][0].row.bracket_lower,baseline.menu[2][0].row.bracket_upper],
      [["3/8","5/8"],["3/8","5/8"]]);
    const expected=[
      {name:"drift_bad",selected:[0,0,1],targets:[["7/8","7/8","1"],["7/8","7/8","15/16"]],
        gradients:[["1/8","1/8","0"],["0","0","1/16"]],values:["7/8","7/8","15/16"],
        G:"1/32",S:"-1/16",direct:"-1/32",accepted:false,absolute:"-1/32",stale:true},
      {name:"generator_good",selected:[0,0,0],targets:[["9/8","9/8","1"],["9/8","9/8","17/16"]],
        gradients:[["-1/8","-1/8","0"],["0","0","-1/16"]],values:["9/8","9/8","17/16"],
        G:"0",S:"1/16",direct:"1/16",accepted:true,absolute:"-1/16",stale:false}];
    for(let i=0;i<2;i++) {
      const t=trials[i],e=expected[i],p=e.name+"_";
      check(p+"epoch",t.epoch,e.name);
      check(p+"selected",t.selected,e.selected);
      check(p+"targets",t.fits.map(x=>x.targets.values),e.targets);
      check(p+"gradients",t.fits.map(x=>x.fit.gradient),e.gradients);
      check(p+"losses_and_remaining_residual",{losses:t.fits.map(x=>x.fit.loss_before),root_residual:t.residual_after_first_root},
        {losses:["1/64","1/512"],root_residual:"1/16"});
      check(p+"losses_after",t.fits.map(x=>x.fit.loss_after),["0","0"]);
      check(p+"critic",t.critic_values,e.values);
      check(p+"tracking",t.tracking.bounds,["1/8","1/16","1/32"]);
      check(p+"true_weighted_errors",t.weighted_error_history,["1/8","1/32","0"]);
      check(p+"within_gain",t.within_gain,e.G);
      check(p+"model_gain",t.model_gain,e.S);
      check(p+"direct_gain",t.direct_gain,e.direct);
      check(p+"drift_bound",t.drift_bound,"1/16");
      check(p+"alpha",t.alpha,"0");
      check(p+"paired",[t.paired_gate.accepted,t.paired_gate.reason,t.paired_gate.joint_gain_lower],
        [e.accepted,e.accepted?null:"no_certified_joint_gain",e.direct]);
      check(p+"absolute",[t.absolute_gate.accepted,t.absolute_gate.reason,t.absolute_gate.joint_gain_lower],
        [false,"no_certified_joint_gain",e.absolute]);
      check(p+"critic_target",t.critic_target,{epoch:e.name,policy:[0,0,0],stale_for_candidate:e.stale});
      check(p+"resources",[t.resources.incumbent_lift,t.resources.path_pass],[true,true]);
    }
    const lift=trials[2],allocation=trials[3];
    const unevaluated=t=>[t.critic_values,t.selected,t.alpha,t.within_gain,t.model_gain,t.direct_gain,t.paired_gate];
    check("lift_rejection",lift.rejection,"path_budget_no_legal_lift");
    check("lift_no_fit",lift.fits.length,0);
    check("lift_utility_not_evaluated",unevaluated(lift),[null,null,null,null,null,null,null]);
    check("lift_positive_paths",lift.resources.path_costs,[3,2,2]);
    check("lift_child_budget",[lift.resources.child[0].margins[3],lift.resources.path_pass,lift.resources.incumbent_lift],
      ["-1",false,false]);
    check("lift_alternate_remains_feasible",lift.resources.alternate_emit.feasible,true);
    check("allocation_rejection",allocation.rejection,"conditional_allocation_no_child_witness");
    check("allocation_no_fit",allocation.fits.length,0);
    check("allocation_utility_not_evaluated",unevaluated(allocation),[null,null,null,null,null,null,null]);
    check("allocation_parent_pass",[allocation.resources.parent_allocation.actual[2],
      allocation.resources.parent_allocation.feasible],["1/4",true]);
    const child=allocation.resources.child[1];
    check("allocation_child_fails",[child.actual[2],child.budget[2],child.margins[2],child.feasible],
      ["3/8","1/8","-1/4",false]);
    check("allocation_true_root",[allocation.resources.root_actual.actual[2],allocation.resources.root_actual.margins[2],
      allocation.resources.root_actual.feasible,allocation.resources.alternate_emit.feasible],["3/8","-1/8",false,true]);
    check("outer_work",Object.fromEntries(Object.entries(work).filter(([k])=>k!=="assertions")),
      {step_calls:24,critic_updates:4,target_passes:4,full_menus:3,resource_audits:5,
        resource_rows:25,positive_paths:15,identity_checks:26,generator_commits:1});
    check("semantic_step_work",["actions","atoms","neural_units","states","q32_products","policies"]
      .map(k=>stepWork[k]),[24,31,0,0,0,0]);
    check("complete_call_chain",calls.length===24&&calls.every((c,i)=>c.number===i&&c.response.status==="complete"&&
      c.request.operation==="step"),true);
    check("all_arithmetic_caps",calls.every(c=>Object.keys(c.response.caps).every(k=>
      c.response.work[k]<=c.response.caps[k]))&&Object.keys(REDUCE).every(k=>q.work[k]<=REDUCE[k]),true);
    check("committed_epoch",committed,"generator_good");
    check("call_partition",[
      calls.filter(c=>c.tag==="baseline_menu").length,
      calls.filter(c=>c.tag.startsWith("drift_bad_targets_")).length,
      calls.filter(c=>c.tag.startsWith("generator_good_targets_")).length,
      calls.filter(c=>c.tag==="drift_bad_final_menu").length,
      calls.filter(c=>c.tag==="generator_good_final_menu").length,
      calls.filter(c=>c.epoch==="lift_bad"||c.epoch==="allocation_bad").length],[4,6,6,4,4,0]);
    if(checks.length!==64)q.fail("assertion_count");
    phase="complete";
    return {schema:"hepta.two-scale-bootstrap.result.v1",status:"complete",models,
      model_before:before,model_after:after,baseline,trials,committed_epoch:committed,checks,
      step_calls:calls,work:{outer:{...work},steps:{...stepWork},reductions:{...q.work}},
      caps:{outer:CAPS,per_step:STEP,reductions:REDUCE},scope:"synthetic_fixed_complete_finite_law",
      external_model_evaluations:0,reverse_ad_calls:0,new_exp:0,new_log:0,production_certified:null};
  } catch(e) {
    return {schema:"hepta.two-scale-bootstrap.result.v1",status:"rejected",phase,
      first_error:typeof e.code==="string"?e.code:"unexpected_exception",
      exception_name:typeof e.name==="string"?e.name:"unknown",models,
      model_before:before,model_after:after,baseline,trials,committed_epoch:committed,checks,
      step_calls:calls,work:{outer:{...work},steps:{...stepWork},reductions:q?{...q.work}:null},
      caps:{outer:CAPS,per_step:STEP,reductions:REDUCE}};
  }
}
