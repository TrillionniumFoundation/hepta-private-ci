"use strict";
function makeRiskPortfolioFixtures(){
 const clone=x=>JSON.parse(JSON.stringify(x));
 function state(point,heads,paid,clock){
  return{used:[String(point),String(heads),"1"],held:["0","0","0"],remaining:[String(2-point),String(2-heads),"0"],
   clock:String(clock),paid,completed:paid,cursors:point===0?[0,0]:point===1?[1,0]:[1,1]};
 }
 function problem(errorPrograms,baseline,lawWeights,driver){
  const N=baseline.length,worlds=Array.from({length:N},(_,i)=>i);
  const root={id:0,rank:0,worlds:worlds.slice(),history:[],state:state(0,0,0,0),terminal:null,actions:[]},nodes=[root];
  const makeNode=(rank,ws,h,s,t=null)=>{const n={id:nodes.length,rank,worlds:ws.slice(),history:h.slice(),state:s,terminal:t,actions:[]};nodes.push(n);return n;};
  function atom(child,obs,ws,debit,paid,advance,dt){return{child:child.id,obs,worlds:ws.slice(),debit:debit.map(String),release:["0","0","0"],dt:String(dt),paid_add:paid,complete_add:paid,advance};}
  for(let p=0;p<errorPrograms.length;p++){
   const name="P"+p;
   const n1=makeNode(1,worlds,[name+":ready"],state(1,0,0,0));
   const n2=makeNode(2,worlds,n1.history.concat("point_R:ready"),state(2,0,0,0));
   const n3=makeNode(3,worlds,n2.history.concat("emit_L:paid"),state(2,1,1,0));
   root.actions.push({id:p,name,kind:"refine",driver:"zero",reserve:["1","0","0"],atoms:[atom(n1,"ready",worlds,[1,0,0],0,[1,0],0)]});
   n1.actions.push({id:0,name:"point_R",kind:"refine",driver:"zero",reserve:["1","0","0"],atoms:[atom(n2,"ready",worlds,[1,0,0],0,[0,1],0)]});
   n2.actions.push({id:0,name:"emit_L",kind:"emit",side:0,driver:"zero",reserve:["0","1","0"],atoms:[atom(n3,"paid",worlds,[0,1,0],1,[0,0],0)]});
   const terminals=worlds.map(w=>makeNode(4,[w],n3.history.concat("emit_R:w"+w),state(2,2,3,driver==="zero"?0:1),{kind:"success",errors:clone(errorPrograms[p])}));
   n3.actions.push({id:0,name:"emit_R",kind:"emit",side:1,driver,reserve:["0","1","0"],atoms:terminals.map((n,w)=>atom(n,"w"+w,[w],[0,1,0],2,[0,0],driver==="zero"?0:1))});
  }
  return{schema:"hepta.risk-policy-portfolio.input.v1",mode:"portfolio",
   seed:{timing:"before_policy",visible:true,aggregator:"affine_expectation",independent_of_world_and_mu:true,cost_mode:"resource_only",debit:["0","0","1"],physical_price:null},
   lp_basis_limit:1365,baseline_serial:0,restricted_serials:[0],
   model:{world_count:N,laws:lawWeights.map((weights,i)=>({id:"mu"+i,weights})),limit:["2","2","1"],deadline:"1",
    utility_by_error:["1","1/2","1/2","0"],baseline_errors:clone(baseline),nodes}};
 }
 const base1=[[1,0],[1,0],[0,1],[0,1]],A=[[0,0],[0,1],[0,1],[1,1]],B=[[0,0],[1,0],[1,0],[1,1]];
 const p1=problem([base1,A,B],base1,[["1/4","1/4","1/4","1/4"]],"convex");
 const base2=[[1,0],[1,0]],gain2=[[0,0],[0,1]];
 const p2=problem([base2,gain2],base2,[["511/512","1/512"]],"zero");
 const base3=[[1,1],[1,1]],left3=[[0,0],[1,1]],right3=[[1,1],[0,0]];
 const p3=problem([base3,left3,right3],base3,[["3/4","1/4"],["1/4","3/4"]],"zero");
 const hidden=clone(p1);hidden.seed.timing="terminal";
 const badzero=clone(p2);badzero.model.laws[0].weights=["1","0"];badzero.model.nodes[8].actions[0].atoms[1].debit[2]="1";
 const missing=clone(p2);missing.model.laws[0].weights=["1","0"];missing.model.nodes[8].actions[0].atoms.pop();
 const exhausted=clone(p1);exhausted.lp_basis_limit=1;
 const at=(path,equals)=>({path:path.split("."),equals});
 const cases=[
  {id:"F1_capital_cross_funding",input:p1,expected:{complete:true,error:null,lp:true,checks:[
   at("result.policy_count",3),at("result.lp.weights",["0","1/2","1/2"]),at("result.lp.value","7/16"),
   at("result.lp.unique_weights",true),at("result.best_deterministic",{serial:0,value:"3/8"}),
   at("result.best_restricted",{serial:0,value:"3/8"}),at("result.individually_feasible_serials",[0]),
   at("result.randomized_minus_best_deterministic","1/16"),at("result.root_capital",[["1/2","1/2"]]),
   at("result.risk_residuals",[["0","0"]]),at("columns.1.root_capital",[["1/4","3/4"]]),
   at("columns.2.root_capital",[["3/4","1/4"]]),at("result.lp.rows.length",8),at("work.lp_bases",56),at("result.seed_plan.denominator","2"),at("result.seed_plan.counts",["0","1","1"])
  ]}},
  {id:"F2_positive_mixture_cannot_repair_right",input:p2,expected:{complete:true,error:null,lp:true,checks:[
   at("result.lp.weights",["1","0"]),at("result.lp.value","1/2"),at("result.lp.unique_weights",true),
   at("result.individually_feasible_serials",[0]),at("columns.1.risk_difference",[["-1","1/512"]]),
   at("columns.1.values",["1023/1024"]),at("result.randomized_minus_best_deterministic","0"),
   at("result.lp.rows.length",7),at("work.lp_bases",21),at("result.seed_plan.denominator","1"),at("result.seed_plan.counts",["1","0"])
  ]}},
  {id:"F3_one_shared_weight_vector_for_two_mu",input:p3,expected:{complete:true,error:null,lp:true,checks:[
   at("result.lp.weights",["0","1/2","1/2"]),at("result.lp.value","1/2"),at("result.lp.values_by_mu",["1/2","1/2"]),
   at("result.lp.unique_weights",true),at("result.best_deterministic",{serial:1,value:"1/4"}),
   at("result.randomized_minus_best_deterministic","1/4"),at("result.per_mu_pure_upper_relaxation",["3/4","3/4"]),
   at("result.root_capital",[["1/2","1/2"],["1/2","1/2"]]),at("result.risk_residuals",[["-1/2","-1/2"],["-1/2","-1/2"]]),
   at("result.lp.rows.length",11),at("work.lp_bases",165),at("result.seed_plan.denominator","2"),at("result.seed_plan.counts",["0","1","1"])
  ]}},
  {id:"F4_same_terminal_law_different_seed_time",input:{schema:"hepta.risk-policy-portfolio.input.v1",mode:"timing_witness",weight:"1/2"},expected:{complete:true,error:null,lp:false,checks:[
   at("result.early","1/2"),at("result.late","5/8"),at("result.false_linear_column_value","1/2"),at("result.difference","1/8"),
   at("result.same_terminal_joint_masses",["1/4","1/4","1/4","1/4"]),at("work.lp_bases",0)
  ]}},
  {id:"F5_late_seed_rejected_by_linear_LP",input:hidden,expected:{complete:false,error:"seed_profile_not_linear",lp:false,checks:[
   at("phase","admission"),at("work.policies",0),at("work.lp_bases",0)
  ]}},
  {id:"F6_zero_mu_branch_still_costs",input:badzero,expected:{complete:false,error:"debit_release_reserve",lp:false,checks:[
   at("phase","admission"),at("columns.length",0),at("work.lp_bases",0)
  ]}},
  {id:"F7_zero_mu_atom_must_not_be_omitted",input:missing,expected:{complete:false,error:"complete_joint_partition",lp:false,checks:[
   at("phase","admission"),at("columns.length",0),at("work.lp_bases",0)
  ]}},
  {id:"F8_partial_LP_prefix_on_cap",input:exhausted,expected:{complete:false,error:"lp_basis_cap",lp:false,checks:[
   at("phase","LP"),at("columns.length",3),at("work.lp_bases",1),at("prefix.4.status","singular"),at("result",null)
  ]}}
 ];
 for(const c of cases){c.input.subject="Episode";c.input.preference_profile="frozen_no_update";}
 return{schema:"hepta.risk-policy-portfolio.fixtures.v1",construction:"Fixed literal synthetic worlds; no samples, PEN/UJI data, optimizer or model evaluation used in materialization.",
  cases,expected:{oracle_calls:8,completed:4,rejected:4,LP_verifier_calls:3,
   manual_checks:cases.reduce((s,c)=>s+2+c.expected.checks.length+(c.expected.lp?5:0),0),normal_full_LP_bases:56+21+165,partial_LP_bases:1,global_structural_checks:7,total_checks:98,aggregate_work:{atoms:70,policies:11,backups:134,forward_steps:136,capital_nodes:250,lp_bases:243}}};
}
