"use strict";
// Fixed closed cases only. Root executes once after immutable-source review.
function runStoppedOptionBridgeV1(makeArithmetic,makeFinite,makeAlgebra) {
  const arithmeticCaps={integer_ops:200000,gcd_steps:100000,rational_ops:30000,
    comparisons:10000,input_rationals:1024,states:0,actions:0,atoms:0,
    neural_units:0,q32_products:0,policies:0};
  const stepCaps={integer_ops:20000,gcd_steps:10000,rational_ops:3000,
    comparisons:1000,input_rationals:512,states:0,actions:1,atoms:2,
    neural_units:0,q32_products:0,policies:0};
  const partial={fixtures:[],checks:[],finite_calls:[],designated_rejections:[]};
  let q=null,al=null,phase="dependency_binding";
  try {
    if(typeof makeArithmetic!=="function"||typeof makeFinite!=="function"||
       typeof makeAlgebra!=="function")throw Object.assign(new Error("dependency_type"),{code:"dependency_type"});
    q=makeArithmetic(arithmeticCaps);al=makeAlgebra(q);
    const finite=makeFinite(makeArithmetic);
    const {zero:Z,one:O,read:R,text:T,add,sub,mul,div,cmp,Q,sum}=q;
    const half=R("1/2"),quarter=R("1/4"),two=R("2"),three=R("3");
    const ps=[half,half],eq=(x,y)=>cmp(x,y)===0;
    function check(id,actual,expected) {
      al.tick("checks");
      const passed=JSON.stringify(actual)===JSON.stringify(expected);
      partial.checks.push({id,actual,expected,passed});
      if(!passed)q.fail("assertion_"+id);
    }
    function cq(id,actual,expected){check(id,T(actual),expected);}
    function rejected(id,f,expected) {
      let code=null;try{f();}catch(e){code=typeof e.code==="string"?e.code:"unexpected_exception";}
      al.tick("designated_rejections");
      partial.designated_rejections.push({id,actual:code,expected});
      if(code!==expected)q.fail("rejection_contract_"+id);
      return code;
    }
    function atom(p,y,discount,instant,cost) {
      return {p:T(p),m:"0",r:T(instant),beta:T(sub(O,discount)),gamma:"0",
        relu:[],cost_units:cost,y:T(y)};
    }
    function step(id,atoms,budget,expectedStatus) {
      al.tick("finite_api");
      const request={operation:"step",payload:{bounds:["0","4"],budget_units:budget,
        action:{id,kind:"emit",h:"1",noise_dimension:0,variance_floor:"0",
          require_full_span:false,atoms}}};
      const record={id,request,response:null};partial.finite_calls.push(record);
      record.response=finite.execute(request,stepCaps);
      if(record.response.status!==expectedStatus)q.fail("finite_status_"+id);
      if(expectedStatus==="rejected"){
        al.tick("designated_rejections");
        partial.designated_rejections.push({id,actual:record.response.first_error,expected:"pathwise_budget"});
        if(record.response.first_error!=="pathwise_budget")q.fail("finite_rejection_"+id);
      }
      return record.response;
    }

    phase="F1_first_passage_duration";
    const d2=al.discount(2),d1=al.discount(1),d3=al.discount(3);
    const expectedD=al.expectation([O],[two]);
    const expectedR=al.expectation(ps,[O,three]);
    const valueD=al.affine(Z,2,O);
    const branchR=[al.affine(Z,1,O),al.affine(Z,3,O)];
    const valueR=al.expectation(ps,branchR);
    const averageDurationWrong=al.affine(Z,2,O);
    const meanDiscountR=al.expectation(ps,[d1,d3]);
    const fixed=al.branch(Z,Z,two,two,three,two);
    const long=al.branch(Z,Z,three,three,three,two);
    const aD=[atom(O,Z,d2,sub(O,d2),8)];
    const aR=[atom(half,Z,d1,sub(O,d1),4),atom(half,Z,d3,sub(O,d3),12)];
    const fd=step("F1_D",aD,12,"complete"),fr=step("F1_R",aR,12,"complete");
    const bad=step("F1_R_path_cap",aR,8,"rejected");
    cq("F1_01",expectedD,"2");cq("F1_02",expectedR,"2");
    cq("F1_03",valueD,"3/4");cq("F1_04",valueR,"11/16");
    cq("F1_05",sub(valueD,valueR),"1/16");cq("F1_06",averageDurationWrong,"3/4");
    cq("F1_07",d2,"1/4");cq("F1_08",meanDiscountR,"5/16");
    cq("F1_09",expectedR,"2");check("F1_10",fixed.feasible,true);
    check("F1_11",long.feasible,false);
    check("F1_12",fd.result.value,"3/4");check("F1_13",fr.result.value,"11/16");
    check("F1_14",fd.result.physical_expected_cost,"8");
    check("F1_15",fr.result.physical_expected_cost,"8");
    check("F1_16",bad.first_error,"pathwise_budget");
    partial.fixtures.push({id:"F1",scope:"hidden-threshold continuous clock, integrated affine driver",
      same_endpoint:{terminal:"0",reset:"same_cache"},
      duration_D:"2",duration_R:["1","3"],probability_R:["1/2","1/2"],
      mean_duration:T(expectedD),mean_cost:T(expectedR),D:T(valueD),R:T(valueR),
      average_duration_substitution:T(averageDurationWrong),positive_long_branch_rejected:true,
      resource_units:"step cost_units are quarters of declared toy resource"});

    phase="F2_information_timing";
    const phi0=al.quadratic(Z,half),phi1=al.quadratic(O,half);
    const terminalMean=al.expectation(ps,[Z,O]);
    const early=al.expectation(ps,[phi0,phi1]),late=al.quadratic(terminalMean,half);
    const c0=al.expectation(ps,[phi0,phi0]),c1=al.expectation(ps,[phi1,phi1]);
    const reverseEarly=al.expectation(ps,[phi1,phi0]);
    const firstQuarter=al.quadratic(half,quarter);
    const composed=al.quadratic(firstQuarter,quarter);
    const boundary=al.quadratic(O,O);
    const lateJumps=[sub(Z,terminalMean),sub(O,terminalMean)];
    const earlyJumps=[sub(phi0,early),sub(phi1,early)];
    const lateJumpMean=al.expectation(ps,lateJumps);
    const earlyJumpMean=al.expectation(ps,earlyJumps);
    const invalid=rejected("F2_flow_domain",()=>al.quadratic(two,half),
      "quadratic_flow_leaves_clip_domain");
    cq("F2_01",early,"2/3");cq("F2_02",late,"4/7");
    cq("F2_03",sub(early,late),"2/21");cq("F2_04",phi0,"0");
    cq("F2_05",phi1,"4/3");check("F2_06",eq(c0,phi0),true);
    check("F2_07",eq(c1,phi1),true);cq("F2_08",reverseEarly,"2/3");
    cq("F2_09",firstQuarter,"8/15");cq("F2_10",boundary,"2");
    check("F2_11",[...lateJumps.map(T),T(lateJumpMean)],["-1/2","1/2","0"]);
    check("F2_12",[...earlyJumps.map(T),T(earlyJumpMean)],["-2/3","2/3","0"]);
    cq("F2_13",composed,"4/7");cq("F2_14",sub(composed,late),"0");
    check("F2_15",invalid,"quadratic_flow_leaves_clip_domain");
    cq("F2_16",terminalMean,"1/2");
    partial.fixtures.push({id:"F2",scope:"same endpoint/duration/cost law, different filtrations",
      terminal:["0","1"],probabilities:["1/2","1/2"],duration:"1",declared_cost:"0",
      early_reveal_time:"1/2",late_reveal_time:"1",martingale_jump_preserved:true,
      early:T(early),late:T(late),gap:T(sub(early,late)),
      probes:{zero:[T(c0),T(phi0)],one:[T(c1),T(phi1)],
        mixed:[T(early),T(late)],mixed_reversed:[T(reverseEarly),T(late)]},
      first_quarter:T(firstQuarter),composed:T(composed),boundary:T(boundary),
      late_terminal_jump:{values:lateJumps.map(T),physical_mean:T(lateJumpMean)},
      early_reveal_jump:{values:earlyJumps.map(T),physical_mean:T(earlyJumpMean)}});

    phase="F3_reset_augmented_state";
    const budget=R("13/4"),deadline=three,reset=quarter;
    const elapsed=[O,two],spent=elapsed.map(t=>add(t,reset));
    const remaining=spent.map(c=>sub(budget,c));
    const childValues=[half,al.affine(three,2,Z)];
    const gate=elapsed.map((t,i)=>[
      al.branch(t,spent[i],Z,Z,deadline,budget),
      al.branch(t,spent[i],two,two,deadline,budget)]);
    const maps=[];
    for(let left=0;left<2;left++)for(let right=0;right<2;right++){
      al.tick("policy_maps");
      const map=[left,right],g=[gate[0][left],gate[1][right]];
      const formal=al.expectation(ps,[al.affine(childValues[left],1,Z),al.affine(childValues[right],2,Z)]);
      const feasible=g.every(x=>x.feasible);
      const expectedCost=feasible?al.expectation(ps,g.map(x=>x.total)):null;
      maps.push({map,feasible,formal,expectedCost,maximumCost:al.maximum(g.map(x=>x.total)),
        maximumTime:al.maximum(g.map(x=>x.end))});
    }
    const legal=maps.filter(x=>x.feasible);
    const best=al.maximum(legal.map(x=>x.formal));
    const chosen=gate.map(row=>{
      let k=0;for(let a=1;a<2;a++)if(row[a].feasible&&cmp(childValues[a],childValues[k])>0)k=a;
      return k;
    });
    const dp=al.expectation(ps,[al.affine(childValues[chosen[0]],1,Z),al.affine(childValues[chosen[1]],2,Z)]);
    const coarseBest=al.maximum(maps.filter(x=>x.feasible&&x.map[0]===x.map[1]).map(x=>x.formal));
    const fc=step("F3_integrated_child",[atom(O,three,d2,Z,8)],8,"complete");
    const fp=step("F3_integrated_root",[
      atom(half,childValues[1],d1,Z,5),atom(half,childValues[0],d2,Z,9)],13,"complete");
    cq("F3_01",childValues[0],"1/2");cq("F3_02",childValues[1],"3/4");
    cq("F3_03",remaining[0],"2");cq("F3_04",remaining[1],"1");
    check("F3_05",maps.length,4);check("F3_06",legal.length,2);
    cq("F3_07",maps[0].formal,"3/16");cq("F3_08",maps[1].formal,"7/32");
    cq("F3_09",maps[2].formal,"1/4");cq("F3_10",maps[3].formal,"9/32");
    cq("F3_11",best,"1/4");cq("F3_12",dp,"1/4");
    cq("F3_13",coarseBest,"3/16");cq("F3_14",sub(best,coarseBest),"1/16");
    cq("F3_15",maps[2].expectedCost,"11/4");cq("F3_16",maps[2].maximumCost,"13/4");
    check("F3_17",[fc.result.value,fp.result.value],["3/4","1/4"]);
    check("F3_18",[maps[1].feasible,maps[3].feasible,T(maps[3].maximumTime),T(maps[3].maximumCost)],
      [false,false,"4","17/4"]);
    partial.fixtures.push({id:"F3",scope:"time/resource-preserving reset; four complete child maps",
      reset_cache:"one common empty value",reset_resource_cost:T(reset),reset_utility_map:"identity",
      states:elapsed.map((t,i)=>({time:T(t),remaining:T(remaining[i]),spent:T(spent[i])})),
      maps:maps.map(x=>({choices:x.map,feasible:x.feasible,
        value:x.feasible?T(x.formal):null,
        counterfactual_extension_value:x.feasible?null:T(x.formal),
        expected_cost:x.expectedCost===null?null:T(x.expectedCost),
        maximum_cost:T(x.maximumCost),maximum_time:T(x.maximumTime)})),
      selected:chosen,dp:T(dp),enumerated_best:T(best),coarse_feasible_best:T(coarseBest),
      full_expected_cost:T(maps[2].expectedCost),full_maximum_cost:T(maps[2].maximumCost),
      finite_root_immediate_cost_quarters:fp.result.physical_expected_cost});

    phase="F4_root_reweight_not_rectangular";
    const epsilon=R("1/512"),a=div(sub(O,epsilon),Q(4n)),Y=[Z,O,Z,O];
    const vertices=[],roots=[],posteriorA=[],posteriorB=[];
    for(let k=0;k<4;k++){
      al.tick("root_vertices");
      const mu=[0,1,2,3].map(i=>i===k?add(a,epsilon):a);vertices.push(mu);
      roots.push(al.expectation(mu,Y));
      al.tick("posterior_ratios",2);
      posteriorA.push(div(mu[1],add(mu[0],mu[1])));
      posteriorB.push(div(mu[3],add(mu[2],mu[3])));
    }
    const rootMinimum=al.minimum(roots),pa=al.minimum(posteriorA),pb=al.minimum(posteriorB);
    const rect=al.expectation(ps,[pa,pb]);
    const pasted=[mul(half,sub(O,pa)),mul(half,pa),mul(half,sub(O,pb)),mul(half,pb)];
    const pmin=al.minimum(pasted);
    const witness=[posteriorA.findIndex(x=>eq(x,pa)),posteriorB.findIndex(x=>eq(x,pb))];
    const coupled=vertices[witness[0]].map((x,i)=>mul(half,add(x,vertices[witness[1]][i])));
    const coupledRoot=al.expectation(coupled,Y);
    cq("F4_01",a,"511/2048");check("F4_02",vertices.length,4);
    cq("F4_03",rootMinimum,"511/1024");cq("F4_04",pa,"511/1026");
    cq("F4_05",pb,"511/1026");cq("F4_06",rect,"511/1026");
    cq("F4_07",sub(rootMinimum,rect),"511/525312");
    cq("F4_08",sum(pasted),"1");
    check("F4_09",[T(add(pasted[0],pasted[1])),T(add(pasted[2],pasted[3]))],["1/2","1/2"]);
    cq("F4_10",pmin,"511/2052");check("F4_11",cmp(pmin,a)<0,true);
    check("F4_12",witness,[0,2]);cq("F4_13",coupledRoot,"511/1024");
    check("F4_14",[T(add(coupled[0],coupled[1])),T(add(coupled[2],coupled[3]))],["1/2","1/2"]);
    partial.fixtures.push({id:"F4",scope:"synthetic four inputs, original W_epsilon shape",
      epsilon:T(epsilon),floor:T(a),vertices:vertices.map(row=>row.map(T)),
      root_values:roots.map(T),root_minimum:T(rootMinimum),
      conditional_A:posteriorA.map(T),conditional_B:posteriorB.map(T),
      independently_pasted:pasted.map(T),pasted_value:T(rect),pasted_inside_original_set:false,
      consistent_root_mixture:coupled.map(T),consistent_root_value:T(coupledRoot),
      real_scientific_input_reads:0});

    phase="completion";
    if(partial.fixtures.length!==4||partial.checks.length!==64||
       partial.finite_calls.length!==5||partial.designated_rejections.length!==2)
      q.fail("fixed_inventory");
    const completed=partial.finite_calls.filter(x=>x.response.status==="complete");
    const finiteTotals={api:5,complete:completed.length,rejected:5-completed.length,
      actions:sumCounters("actions"),atoms:sumCounters("atoms"),neural_units:sumCounters("neural_units"),
      q32_products:sumCounters("q32_products")};
    function sumCounters(k){return partial.finite_calls.reduce((n,x)=>n+x.response.work[k],0);}
    if(finiteTotals.complete!==4||finiteTotals.actions!==4||finiteTotals.atoms!==6||
       finiteTotals.neural_units!==0||finiteTotals.q32_products!==0)q.fail("finite_work_inventory");
    const result={schema:"hepta.stopped-option-bridge.fixed-result.v1",status:"complete",
      fixed_id:"STOPPED_OPTION_BRIDGE_V1",checks_passed:64,fixtures_passed:4,
      partial,work:{structural:{...al.work},arithmetic:{...q.work},finite_totals:finiteTotals},
      caps:{structural:al.caps,arithmetic:arithmeticCaps,per_finite_api:stepCaps,output_ascii_bytes:262144},
      execution_scope:"closed rational examples; no model/BSDE solver/old-qualification replay",
      exp_calls:0,log_calls:0,model_calls:0,production_encoder_certificate:false};
    const wire=JSON.stringify(result);
    if(wire.length>262144||!(/^[\x00-\x7f]*$/).test(wire))q.fail("output_bound");
    return result;
  }catch(e){
    return {schema:"hepta.stopped-option-bridge.fixed-result.v1",status:"rejected",phase,
      first_error:typeof e.code==="string"?e.code:"unexpected_exception",partial,
      work:{structural:al?{...al.work}:null,arithmetic:q?{...q.work}:null},
      exp_calls:0,log_calls:0,model_calls:0};
  }
}
