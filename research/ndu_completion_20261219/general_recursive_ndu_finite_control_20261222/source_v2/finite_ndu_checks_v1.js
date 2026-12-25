"use strict";
// Frozen hand oracles; constructing this source did not execute the kernel.
function runFiniteNduChecksV1(makeKernel, makeArithmetic) {
  const kernel=makeKernel(makeArithmetic), records=[], totals={}, requests=[];
  const B=["-4","4"];
  function atom(y, overrides) {
    return {p:"1",m:"0",r:"0",beta:"0",gamma:"0",relu:[],cost_units:0,y,...overrides};
  }
  function action(atoms, overrides) {
    return {id:"a",kind:"emit",h:"1",noise_dimension:0,variance_floor:"0",require_full_span:atoms.length===1,atoms,...overrides};
  }
  function request(atoms, overrides, bounds=B, budget=4) {
    return {operation:"step",payload:{bounds,budget_units:budget,action:action(atoms,overrides)}};
  }
  function two(gamma="0", overrides) {
    return request([atom("0",{p:"1/2",m:"-1",gamma,cost_units:1}),atom("1",{p:"1/2",m:"1",gamma,cost_units:3})],
      {noise_dimension:1,variance_floor:"1",require_full_span:true,...overrides});
  }
  function qpath(terminal, events, lower="-4294967296",upper="17179869184") {
    return {operation:"q32_path_arithmetic",payload:{lower_raw:lower,upper_raw:upper,terminal_raw:terminal,
      events:events.map(e=>({instant_raw:e[0],discount_raw:e[1]}))}};
  }
  function emit(id,value,cost=1) {
    const a=action([atom(value,{cost_units:cost})],{id,h:"0"});
    const v=a.atoms[0];delete v.y;v.next=null;v.terminal=value;return a;
  }
  function model() {
    const refine=action([atom(null,{p:"1/2",m:"-1",gamma:"1/2",cost_units:1}),
      atom(null,{p:"1/2",m:"1",gamma:"1/2",cost_units:1})],
      {id:"refine",kind:"refine",noise_dimension:1,variance_floor:"1",require_full_span:true});
    refine.atoms.forEach((v,i)=>{delete v.y;v.next=i+1;v.terminal=null;});
    return {schema:"hepta.finite-recursive-ndu.model.v1",scope:"synthetic_complete_finite_law",
      objective_id:"fixed_utility",parameter_epoch:"fixed_parameters",law_id:"complete_toy",
      bounds:B,root:0,nodes:[
        {id:"root",rank:1,budget_units:4,actions:[emit("stop","0"),refine]},
        {id:"minus",rank:0,budget_units:3,actions:[emit("low","0"),emit("high","1")]},
        {id:"plus",rank:0,budget_units:3,actions:[emit("low","0",3),emit("high","2",3)]}]};
  }
  function equal(got,want) {if(JSON.stringify(got)!==JSON.stringify(want))throw new Error("oracle_mismatch");}
  function complete(x){equal(x.status,"complete");return x.result;}
  function reject(x,code){equal(x.status,"rejected");equal(x.first_error,code);equal(x.partial.completed_actions,0);}
  const cases=[
    ["C01_affine_zero_noise","return",call=>{
      const r=complete(call(request([atom("1",{r:"1/4",beta:"1/2",cost_units:2})])));
      equal([r.value,r.z,r.physical_expected_cost],["3/4","0","2"]);
    }],
    ["C02_z_weights_keep_physical_law","return",call=>{
      const r=complete(call(two("1/2")));
      equal([r.value,r.z,r.physical_expected_cost,r.bracket_lower],["3/4","1/2","2",["1/2","3/2"]]);
    }],
    ["C03_nonlinear_relu_all_slopes","return",call=>{
      const x=two("0",{h:"1/2"});for(const a of x.payload.action.atoms)a.relu=[{v:"1",w:"1",b:"-1/2"}];
      const r=complete(call(x));equal([r.value,r.lipschitz,r.euler_z],["5/8","3/2","5/8"]);
    }],
    ["C04_next_z_is_not_euler_z","return",call=>{
      const x=two();for(const a of x.payload.action.atoms)a.beta="-1";
      const r=complete(call(x));equal([r.value,r.z,r.euler_z,r.projection_correction],["1","1/2","1","0"]);
    }],
    ["C05_nonzero_orthogonal_residual","return",call=>{
      const x=request([atom("0",{p:"1/3",m:"-1"}),atom("1",{p:"1/3",m:"0"}),atom("0",{p:"1/3",m:"1"})],
        {h:"0",noise_dimension:1,variance_floor:"1/2",require_full_span:false});
      const r=complete(call(x));equal([r.value,r.covariance,r.z,r.residual],["1/3","2/3","0",["-1/3","2/3","-1/3"]]);
    }],
    ["C06_noise_coordinate_conversion","return",call=>{
      const x=two("1");x.payload.action.atoms[0].m="-2";x.payload.action.atoms[1].m="2";
      const r=complete(call(x));equal([r.value,r.covariance,r.z],["3/4","4","1/4"]);
    }],
    ["C07_clip_order_changes_utility","return",call=>{
      const x=request([atom("0",{p:"1/2",r:"1/2"}),atom("1",{p:"1/2",r:"1/2"})],{require_full_span:false},["0","1"]);
      const r=complete(call(x));equal(r.value,"1");
      const a=complete(call(qpath("0",[["2147483648","4294967296"]],"0","4294967296")));
      const b=complete(call(qpath("4294967296",[["2147483648","4294967296"]],"0","4294967296")));
      equal([a.values_raw[0],b.values_raw[0]],["2147483648","4294967296"]);
      equal(BigInt(a.values_raw[0])+BigInt(b.values_raw[0])===3n*(1n<<31n),true);
    }],
    ["C08_q32_positive_half_even","return",call=>{
      const r=complete(call(qpath("1",[["0","2147483648"]])));
      equal([r.values_raw[0],r.absolute_error,r.bound],["0","1/8589934592","1/8589934592"]);
    }],
    ["C09_q32_negative_half_even","return",call=>{
      const r=complete(call(qpath("-3",[["0","2147483648"]])));
      equal([r.values_raw[0],r.absolute_error],["-2","1/8589934592"]);
    }],
    ["C10_existing_ndu_gv001_arithmetic","return",call=>{
      const r=complete(call(qpath("4294967296",[["2147483648","3435973837"],["1073741824","3435973837"]])));
      equal(r.values_raw,["5755256177","4509715661","4294967296"]);
    }],
    ["C11_bellman_and_all_eight_maps","return",call=>{
      const r=complete(call({operation:"solve",payload:{model:model(),enumerate:true}}));
      equal([r.root_value,r.selected_state_map,r.enum_check.count,r.enum_check.value,
        r.root_expected_physical_cost,r.root_maximum_path_cost],["7/4",[1,1,1],8,"7/4","3",4]);
      equal(r.enum_check.maximum_equal_to_dp,true);
      equal(Object.hasOwn(r.enum_check,"all_equal_to_dp"),false);
    }],
    ["C12_clipping_only_weak_consistency","return",call=>{
      const x=model(), a=action([atom(null,{r:"2"})],{id:"continue",kind:"refine"});
      delete a.atoms[0].y;a.atoms[0].next=1;a.atoms[0].terminal=null;
      x.bounds=["0","1"];x.nodes=[
        {id:"root",rank:1,budget_units:1,actions:[a]},
        {id:"child",rank:0,budget_units:1,actions:[emit("low","0"),emit("high","1")]}];
      const r=complete(call({operation:"solve",payload:{model:x,enumerate:true}}));
      equal([r.root_value,r.selected_state_map,r.enum_check.count,r.enum_check.first_state_map],["1",[0,1],2,[0,0]]);
    }],
    ["C13_reject_lipschitz_noncomparison","reject",call=>{
      reject(call(two("2")),"nonmonotone_driver");
      equal((-1n+3n*0n).toString(),"-1"); // twice the unsafe value at y=(1,0).
    }],
    ["C14_reject_singular_designated_noise","reject",call=>{
      const x=two();for(const a of x.payload.action.atoms)a.m="0";reject(call(x),"covariance_floor");
    }],
    ["C15_reject_uncentered_increment","reject",call=>{
      const x=two();x.payload.action.atoms[0].m="0";reject(call(x),"increment_not_centered");
    }],
    ["C16_reject_false_full_representation","reject",call=>{
      const x=request([atom("0",{p:"1/3",m:"-1"}),atom("1",{p:"1/3",m:"0"}),atom("0",{p:"1/3",m:"1"})],
        {noise_dimension:1,variance_floor:"1/2",require_full_span:true});reject(call(x),"representation_incomplete");
    }],
    ["C17_expected_cost_cannot_hide_bad_branch","reject",call=>{
      const x=two();x.payload.budget_units=1;x.payload.action.atoms[0].cost_units=0;x.payload.action.atoms[1].cost_units=2;
      reject(call(x),"pathwise_budget");
    }],
    ["C18_reject_wrong_remaining_budget","reject",call=>{
      const x=model();x.nodes[1].budget_units=2;
      reject(call({operation:"solve",payload:{model:x,enumerate:false}}),"successor_budget_binding");
    }],
    ["C19_fail_before_unbudgeted_integer","reject",call=>{
      const r=call(request([atom("1")]),{integer_ops:0});reject(r,"work_limit_integer_ops");equal(r.work.integer_ops,0);
    }],
    ["C20_reject_noncanonical_fraction","reject",call=>{
      const x=two();x.payload.action.atoms[0].p="2/4";reject(call(x),"rational_not_canonical");
    }]
  ];
  let firstError=null;
  for(const [id,expected,check] of cases){
    if(firstError){records.push({id,expected,status:"not_run"});continue;}
    const observations=[];
    const call=(req,limits)=>{
      if(requests.length>=22)throw new Error("qualification_request_cap");
      const r=kernel.execute(req,limits);observations.push(r);requests.push({id,status:r.status});
      if(r.work)for(const [k,v] of Object.entries(r.work)){
        if(k==="max_integer_bits")totals[k]=Math.max(totals[k]||0,v);else totals[k]=(totals[k]||0)+v;
      }
      return r;
    };
    try{check(call);records.push({id,expected,status:"passed",observations});}
    catch(e){firstError={id,error:String(e.message||e)};records.push({id,expected,status:"failed",observations,first_error:firstError});}
  }
  const expectedVector={requests:22,complete:14,rejected:8,actions:44,atoms:56,states:33,policies:10,q32_products:6,neural_units:2};
  const actualVector={requests:requests.length,complete:requests.filter(r=>r.status==="complete").length,
    rejected:requests.filter(r=>r.status==="rejected").length,
    ...Object.fromEntries(["actions","atoms","states","policies","q32_products","neural_units"].map(k=>[k,totals[k]||0]))};
  if(!firstError&&JSON.stringify(actualVector)!==JSON.stringify(expectedVector))firstError={id:"work_vector",error:"fixed_work_vector_mismatch"};
  return {schema:"hepta.finite-recursive-ndu.qualification.v1",complete:firstError===null,
    actual_executed_here:true,scope:"fixed_synthetic_exact_laws_no_model_or_continuous_solver",
    first_error:firstError,records,expected_vector:expectedVector,actual_vector:actualVector,work:totals,
    old_crate_tests_rerun:false,model_calls:0,H_calls:0};
}
