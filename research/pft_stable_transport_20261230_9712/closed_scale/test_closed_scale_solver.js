"use strict";
function runClosedScaleControls(A) {
  const {q,prepare,evaluate,solve,probabilityGate}=A;
  const checks=[],start=Date.now();
  const base={q2:"0",q1:"0",q0:"0",c:"1",hinges:[]};
  function check(id,fn) { const detail=fn(); if(detail===false)throw new Error(id); checks.push({id,passed:true}); }
  function eq(x,y) { if(q(x).cmp(y)!==0)throw new Error("rational mismatch"); }
  function throws(fn) { let yes=false;try{fn();}catch(_){yes=true;}if(!yes)throw new Error("expected rejection"); }
  const smooth={...base,q2:"8"}, kink={...smooth,hinges:[{weight:"1",lines:[
    {intercept:"0",slope:"2"},{intercept:"2",slope:"-2"}]}]};
  check("head_only_right_boundary",()=>{
    const r=solve(base,{minimum:"1/8",iterations:64});eq(r.candidate,"1");eq(r.candidate_gap_upper,"0");
    if(r.status!=="right_boundary")throw new Error("boundary");
  });
  check("known_smooth_interior_minimum",()=>{
    const r=solve(smooth,{minimum:"1/3",iterations:64});eq(r.candidate,"1/2");eq(r.minimum_value_interval[0],"3");
    if(r.status!=="zero_subgradient")throw new Error("interior");
  });
  check("probability_gate_clamps_interior_optimum",()=>{
    const r=solve(smooth,{minimum:"3/4",iterations:64});eq(r.candidate,"3/4");eq(r.minimum_value_interval[0],"83/18");
    if(r.status!=="left_boundary")throw new Error("clamp");
  });
  check("singleton_domain",()=>{
    const r=solve(smooth,{minimum:"1",iterations:64});eq(r.candidate,"1");eq(r.minimum_value_interval[0],"8");
    if(r.status!=="singleton")throw new Error("singleton");
  });
  check("nonsmooth_global_minimum",()=>{
    const r=solve(kink,{minimum:"1/3",iterations:64});eq(r.candidate,"1/2");eq(r.minimum_value_interval[0],"4");
  });
  check("nonsmooth_one_sided_derivatives",()=>{
    const r=evaluate(prepare(kink),"1/2");eq(r.left,"-4");eq(r.right,"4");
  });
  check("nonsmooth_left_endpoint_is_admitted",()=>{
    const r=solve(kink,{minimum:"1/2",iterations:64});eq(r.candidate,"1/2");
    if(r.status!=="left_boundary")throw new Error("endpoint");
  });
  check("zero_branch_prevents_negative_hinge_square",()=>{
    const r=evaluate(prepare({...base,hinges:[{weight:"1",lines:[{intercept:"-2",slope:"1"}]}]}),"1/2");
    eq(r.value,"1");
  });
  check("nonrational_quartic_root_enclosure",()=>{
    const r=solve({...base,q2:"1"},{minimum:"1/4",iterations:64});
    const a=q(r.minimizer_interval[0]),b=q(r.minimizer_interval[1]);
    const poly=x=>x.sq().sq().add(x).sub(1);
    if(r.status!=="fixed_budget_bracket" || poly(a).cmp(0)>=0 || poly(b).cmp(0)<=0)throw new Error("quartic signs");
    const maxWidth=q("3/4").div(1n<<64n);
    if(b.sub(a).cmp(maxWidth)>0 || q(r.candidate_gap_upper).cmp(0)<=0)throw new Error("width or gap");
    const lo=q(r.minimum_value_interval[0]),hi=q(r.minimum_value_interval[1]);
    if(lo.cmp(hi)>0)throw new Error("value enclosure");
    eq(r.candidate_distance_squared_upper,r.candidate_gap_upper);
  });
  check("zero_derivative_at_right_endpoint",()=>{
    const r=solve({...base,q2:"1",q1:"-2",q0:"1"},{minimum:"1/10",iterations:32});
    eq(r.candidate,"1");eq(r.minimum_value_interval[0],"0");
  });
  check("conditional_probability_gate_includes_scale_66",()=>{
    const r=probabilityGate("11676/1000","1/2097152","5/448");
    if(!r.sufficient_interval_nonempty || q(r.minimum).mul(66).cmp(1)>0)throw new Error("gate");
  });
  check("empty_sufficient_gate_is_not_global_impossibility",()=>{
    const r=probabilityGate("1","1","1/2");eq(r.minimum,"2");
    if(r.sufficient_interval_nonempty || r.failure_implies_global_infeasibility)throw new Error("scope");
  });
  check("reject_indefinite_quadratic",()=>throws(()=>prepare({...base,q1:"1"})));
  check("reject_nonpositive_head_penalty",()=>throws(()=>prepare({...base,c:"0"})));
  check("reject_negative_hinge_weight",()=>throws(()=>prepare({...base,hinges:[{weight:"-1",lines:[]}]})));
  check("reject_implicit_float",()=>throws(()=>prepare({...base,q2:0.5})));
  check("reject_zero_lower_endpoint",()=>throws(()=>solve(base,{minimum:"0",iterations:64})));
  check("reject_invalid_iteration_budget",()=>throws(()=>solve(base,{minimum:"1/2",iterations:0})));
  check("physics_and_model_scope_are_explicit",()=>{
    const r=solve(smooth,{minimum:"1/3",iterations:32});
    if(r.physical_mapping_verified!==false || r.model_forwards!==0)throw new Error("scope");
  });
  return {schema:"hepta.closed_scale.exact_controls.v1",passed:checks.length,total:checks.length,
    checks,wall_ms:Date.now()-start,private_data_reads:0,candidate_constructions:0,
    model_forwards:0,transcendental_numeric_evaluations:0,real_physical_mapping_qualified:false};
}
if(typeof module!=="undefined" && module.exports) module.exports=runClosedScaleControls;
