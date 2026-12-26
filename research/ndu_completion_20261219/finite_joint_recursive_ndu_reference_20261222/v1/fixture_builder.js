"use strict";
function buildJointExactFixtures(){
 const clone=x=>JSON.parse(JSON.stringify(x));
 function B(N,law,lim=[0,0,0],deadline=2,paid=0,cursors=[0,0]){
  const model={world_count:N,laws:law.map((weights,k)=>({id:"mu"+k,weights})),limit:lim.map(String),deadline:String(deadline),required_paid:paid,nodes:[]};
  function node(ws,rank,history,state){
   const id=model.nodes.length;
   model.nodes.push({id,rank,worlds:ws.slice(),history:history.slice(),state,
    capital:law.map(()=>["0","0"]),terminal:null,actions:[]});return id;
  }
  const root=node(Array.from({length:N},(_,i)=>i),0,[],{used:["0","0","0"],held:["0","0","0"],remaining:lim.map(String),clock:"0",paid:0,completed:0,cursors:cursors.slice()});
  function action(v,name,kind,branches,opt={}){
   const p=model.nodes[v],reserve=opt.reserve||[0,0,0],id=p.actions.length,atoms=[];
   const children=branches.map(b=>{
    const debit=b.debit||[0,0,0],release=b.release||[0,0,0],dt=b.dt||0,advance=b.advance||[0,0],complete=b.complete===undefined?(b.paid||0):b.complete;
    const used=p.state.used.map((x,j)=>String(Number(x)+debit[j]));
    const held=p.state.held.map((x,j)=>String(Number(x)+reserve[j]-debit[j]-release[j]));
    const remaining=lim.map((x,j)=>String(x-Number(used[j])-Number(held[j])));
    const child=node(b.ws,p.rank+1,p.history.concat(name+":"+b.obs),{used,held,remaining,clock:String(Number(p.state.clock)+dt),paid:p.state.paid|(b.paid||0),completed:p.state.completed|complete,cursors:p.state.cursors.map((x,j)=>x+advance[j])});
    atoms.push({child,obs:b.obs,worlds:b.ws.slice(),debit:debit.map(String),release:release.map(String),dt:String(dt),paid_add:b.paid||0,complete_add:complete,advance:advance.slice()});
    return child;
   });
   p.actions.push({id,name,kind,driver:opt.driver||"zero",hat_driver:opt.hat_driver||opt.driver||"zero",
    reserve:reserve.map(String),...(kind==="head"?{side:opt.side}:{}),atoms});
   return children;
  }
  function terminal(v,values,errors=null,baseline=null,kind="assessment"){
   model.nodes[v].terminal={kind,values:values.slice(),
    errors:errors||Array.from({length:N},()=>[0,0]),baseline:baseline||Array.from({length:N},()=>[1,1])};
  }
  return{model,root,action,terminal};
 }
 const entries=[];
 const eq=(path,value)=>({path:path.split("."),equals:value});
 function entry(id,b,checks,options={}){
  entries.push({id,input:{schema:"hepta.joint-exact-reference.input.v1",model:clone(b.model),
    restricted_serials:options.restricted||[0],improvement:options.improvement||null,ce_witness:options.ce||null},
    expected:{complete:options.error===undefined,first_error:options.error||null,checks}});
 }
 const r="result.";
 let b=B(2,[["1/2","1/2"]]);
 let c; b.action(0,"correlated","observe",[{ws:[0],obs:"w0"},{ws:[1],obs:"w1"}]).forEach(t=>b.terminal(t,["3/4","0"],[[0,0],[1,1]]));
 b.action(0,"anticorrelated","observe",[{ws:[0],obs:"w0"},{ws:[1],obs:"w1"}]).forEach(t=>b.terminal(t,["1/2","1/2"],[[0,1],[1,0]]));
 entry("F01_joint_correlation",b,[
  eq(r+"policy_count",2),eq(r+"attainable_value_vectors.0.values",["3/8"]),
  eq(r+"attainable_value_vectors.1.values",["1/2"]),eq(r+"restricted_gap","1/8"),
  eq(r+"attainable_value_vectors.0.risk",[["-1/2","-1/2"]]),
  eq(r+"attainable_value_vectors.1.risk",[["-1/2","-1/2"]])
 ]);
 function observed(swapped){
  const z=B(2,[["1/2","1/2"]],[1,0,0]),children=z.action(0,"reveal","observe",[{ws:[0],obs:"O0"},{ws:[1],obs:"O1"}]);
  for(let w=0;w<2;w++)for(let a=0;a<2;a++){
   const j=z.action(children[w],a===0?"L":"R","refine",[{ws:[w],obs:"done",advance:a===0?[1,0]:[0,1],debit:[1,0,0]}],{reserve:[1,0,0]})[0];
   let y=a===0?w:1-w;if(swapped)y=1-y;
   z.terminal(j,[String(y),String(y)]);
  }return z;
 }
 entry("F02_visible_coupling_P",observed(false),[
  eq(r+"policy_count",4),eq(r+"full_catalogue_best_serial",1),eq(r+"finite_mu_robust_value","1"),
  eq(r+"restricted_best_value","1/2"),eq(r+"restricted_gap","1/2"),
  eq(r+"attainable_value_vectors.2.values",["0"])
 ],{restricted:[0,3]});
 entry("F03_visible_coupling_Q",observed(true),[
  eq(r+"full_catalogue_best_serial",2),eq(r+"finite_mu_robust_value","1"),
  eq(r+"attainable_value_vectors.1.values",["0"]),eq(r+"restricted_best_value","1/2")
 ],{restricted:[0,3]});
 b=B(2,[["1/2","1/2"]],[4,0,0],1,0,[4,4]);
 const early=b.action(0,"66_LR","observe",[{ws:[0,1],obs:"start"}])[0];
 const late=b.action(0,"66_RL","observe",[{ws:[0,1],obs:"start"}])[0];
 const es=b.action(early,"refineL","refine",[{ws:[0],obs:"X0",advance:[2,0],debit:[2,0,0]},{ws:[1],obs:"X1",advance:[2,0],debit:[2,0,0]}],{reserve:[2,0,0]});
 const lp=b.action(late,"refineR","refine",[{ws:[0,1],obs:"elapsed",dt:1,advance:[0,2],debit:[2,0,0]}],{driver:"quadratic",reserve:[2,0,0]})[0];
 for(let w=0;w<2;w++){c=b.action(es[w],"refineR","refine",[{ws:[w],obs:"elapsed",dt:1,advance:[0,2],debit:[2,0,0]}],{driver:"quadratic",reserve:[2,0,0]})[0];b.terminal(c,["0","1"]);}
 const ls=b.action(lp,"refineL","refine",[{ws:[0],obs:"X0",advance:[2,0],debit:[2,0,0]},{ws:[1],obs:"X1",advance:[2,0],debit:[2,0,0]}],{reserve:[2,0,0]});ls.forEach(x=>b.terminal(x,["0","1"]));
 entry("F04_early_late_order",b,[
  eq(r+"policy_count",2),eq(r+"attainable_value_vectors.0.values",["1/2"]),
  eq(r+"attainable_value_vectors.1.values",["3/8"]),
  eq(r+"attainable_value_vectors.0.paths.1.state.clock","1"),
  eq(r+"attainable_value_vectors.1.paths.1.state.clock","1"),
  eq(r+"attainable_value_vectors.0.paths.0.trace.0.action","66_LR"),
  eq(r+"attainable_value_vectors.1.paths.0.trace.0.action","66_RL"),
  eq(r+"attainable_value_vectors.0.paths.1.state.cursors",[6,6]),
  eq(r+"attainable_value_vectors.1.paths.1.state.cursors",[6,6]),
  eq(r+"attainable_value_vectors.0.paths.1.state.used",["4","0","0"])
 ]);
 b=B(4,Array.from({length:4},(_,i)=>Array.from({length:4},(_,j)=>i===j?"515/2048":"511/2048")));
 const ab=b.action(0,"region","observe",[{ws:[0,1],obs:"A"},{ws:[2,3],obs:"B"}]);
 for(let j=0;j<2;j++){const ws=j===0?[0,1]:[2,3];const ls2=b.action(ab[j],"reveal","observe",ws.map(w=>({ws:[w],obs:"w"+w})));ls2.forEach(x=>b.terminal(x,["0","1","0","1"]));}
 entry("F05_root_nonrectangular",b,[
  eq(r+"policy_count",1),eq(r+"finite_mu_robust_value","511/1024"),
  eq(r+"independent_node_mu_value_NOT_original_problem","511/1026"),
  eq(r+"full_catalogue_best_values",["511/1024","513/1024","511/1024","513/1024"])
 ]);
 function paidProgram(bothFirst){
  const z=B(2,[["1/2","1/2"]],[0,2,2],0,3);
  let p=z.action(0,"Emit0","emit",[{ws:[0,1],obs:"paid0",debit:[0,1,0],paid:1}],{reserve:[0,1,0]})[0];
  if(bothFirst)p=z.action(p,"Emit1","emit",[{ws:[0,1],obs:"paid1",debit:[0,1,0],paid:2}],{reserve:[0,1,0]})[0];
  const ends=z.action(p,"head0","head",[
   {ws:[0],obs:"failure",debit:[0,0,1]},
   {ws:[1],obs:"success",debit:[0,0,1],release:[0,0,1]}
  ],{reserve:[0,0,2],side:0});
  z.terminal(ends[0],["0","1"],null,null,"failure");
  if(!bothFirst){p=z.action(ends[1],"Emit1","emit",[{ws:[1],obs:"paid1",debit:[0,1,0],paid:2}],{reserve:[0,1,0]})[0];}
  else p=ends[1];
  z.terminal(p,["0","1"],null,null,"success");return z;
 }
 entry("F06_interleaved_paid_failure",paidProgram(false),[
  eq(r+"finite_mu_robust_value","1/2"),eq(r+"attainable_value_vectors.0.paths.0.state.paid",1),
  eq(r+"attainable_value_vectors.0.paths.0.state.used",["0","1","1"]),
  eq(r+"attainable_value_vectors.0.paths.0.state.held",["0","0","1"]),
  eq(r+"attainable_value_vectors.0.paths.1.state.paid",3),
  eq(r+"attainable_value_vectors.0.paths.1.state.used",["0","2","1"])
 ]);
 entry("F07_both_paid_before_head",paidProgram(true),[
  eq(r+"finite_mu_robust_value","1/2"),eq(r+"attainable_value_vectors.0.paths.0.state.paid",3),
  eq(r+"attainable_value_vectors.0.paths.0.state.used",["0","2","1"])
 ]);
 function gain(hat="quadratic"){
  const z=B(1,[["1"]],undefined,1),p=z.action(0,"flow","flow",[{ws:[0],obs:"elapsed",dt:1}],{driver:"quadratic",hat_driver:hat})[0];
  for(let i=0;i<2;i++){const t=z.action(p,i===0?"low":"high","refine",[{ws:[0],obs:"done"}])[0];z.terminal(t,[String(i)]);}return z;
 }
 const imp=(old_serial,new_serial,old_critic=null,new_critic=null)=>({old_serial,new_serial,old_critic,new_critic});
 entry("F08_signed_negative_gain",gain(),[
  eq(r+"improvement.0.actual_gain","-1"),eq(r+"improvement.0.lower_signed.0","-3/2"),
  eq(r+"improvement.0.incorrect_use_m_for_negative.0","-1/2"),
  eq(r+"improvement.0.actor_gap.1","1"),eq(r+"improvement.0.two_policy_lower","-1")
 ],{improvement:imp(1,0)});
 entry("F09_positive_gain_and_conditional_J22",gain(),[
  eq(r+"improvement.0.actual_gain","1"),eq(r+"improvement.0.lower_Lipschitz.0","0"),
  eq(r+"improvement.0.lower_signed.0","1/2"),eq(r+"improvement.0.two_policy_lower","1"),
  eq(r+"J22_conditional.finite_mu_difference_upper","-1/8"),
  eq(r+"J22_conditional.eta5_CE_lower_if_certified_moments","1/40")
 ],{improvement:imp(0,1),ce:[{old:"5/8",next:"1/2"}]});
 entry("F10_critic_residual",gain(),[
  eq(r+"improvement.0.E_old",["3/8","1/4","0","0"]),
  eq(r+"improvement.0.residual_old",["0","1/4","0","0"]),
  eq(r+"improvement.0.actual_gain","1"),eq(r+"improvement.0.two_policy_lower","15/32")
 ],{improvement:imp(0,1,[["5/32","1/4","0","1"]])});
 entry("F11_uniform_driver_defect",gain("zero"),[
  eq(r+"improvement.0.E_old",["7/8","1/2","0","0"]),
  eq(r+"improvement.0.E_new",["1/8","0","0","0"]),
  eq(r+"improvement.0.actual_gain","1"),eq(r+"improvement.0.two_policy_lower","-1/2")
 ],{improvement:imp(0,1,[["1/2","1/2","0","1"]])});
 b=B(2,[["1","0"],["0","1"]]);
 for(let a=0;a<2;a++)b.action(0,a===0?"L":"R","refine",[{ws:[0],obs:"w0"},{ws:[1],obs:"w1"}]).forEach(t=>b.terminal(t,a===0?["1","0"]:["0","1"]));
 entry("F12_shared_policy_conflict",b,[
  eq(r+"policy_count",2),eq(r+"finite_mu_robust_value","0"),eq(r+"individually_best_serials",[0,1]),
  eq(r+"attainable_value_vectors.0.values",["1","0"]),eq(r+"attainable_value_vectors.1.values",["0","1"])
 ]);
 function convex(mid){
  const laws=[["1/2","0","0","1/2"],["0","1/2","1/2","0"]];if(mid)laws.push(["1/4","1/4","1/4","1/4"]);
  const z=B(4,laws,undefined,1),ab=z.action(0,"region","observe",[{ws:[0,1],obs:"A"},{ws:[2,3],obs:"B"}]);
  for(let j=0;j<2;j++){const ws=j===0?[0,1]:[2,3],t=z.action(ab[j],"flow","flow",[{ws,obs:"elapsed",dt:1}],{driver:"quadratic"})[0];z.action(t,"assessment","observe",ws.map(w=>({ws:[w],obs:"w"+w}))).forEach(u=>z.terminal(u,["0","1","0","1"]));}return z;
 }
 entry("F13_only_two_mu",convex(false),[
  eq(r+"finite_mu_robust_value","1/2"),eq(r+"infinite_convex_U_solved",false)
 ]);
 entry("F14_interior_mu_changes_value",convex(true),[
  eq(r+"finite_mu_robust_value","3/8"),eq(r+"full_catalogue_best_values",["1/2","1/2","3/8"])
 ]);
 b=B(2,[["1","0"]],undefined,0);
 const branches=b.action(0,"reveal","observe",[{ws:[0],obs:"seen"},{ws:[1],obs:"zero_mass"}]);
 for(let w=0;w<2;w++){c=b.action(branches[w],"continue","refine",[{ws:[w],obs:"done",release:w===1?[1,0,0]:[0,0,0]}],{reserve:w===1?[1,0,0]:[0,0,0]})[0];b.terminal(c,["0","0"]);}
 entry("F15_zero_probability_does_not_waive_budget",b,[],{error:"action_reserve"});
 b=B(1,[["1"]]);b.terminal(0,["1/2"],[[0,1]],[[1,0]]);
 entry("F16_right_risk_not_joint_scalar",b,[],{error:"terminal_risk_capital"});
 b=observed(false);b.model.nodes[2].history=b.model.nodes[1].history.slice();
 entry("F17_hidden_history_split_rejected",b,[],{error:"duplicate_observable_history"});
 entry("F18_common_box_rejected",gain(),[eq("prefix.2.serial",1)],{improvement:imp(0,1,[["2","0","0","1"]]),error:"common_value_box"});
 b=B(2,[["1/2","1/2"]]);
 const rc=b.action(0,"risk_reveal","observe",[{ws:[0],obs:"plus"},{ws:[1],obs:"minus"}]);
 b.terminal(rc[0],["0","1"],[[0,1],[0,0]],[[0,0],[0,1]]);
 b.terminal(rc[1],["0","1"],[[0,1],[0,0]],[[0,0],[0,1]]);
 b.model.nodes[rc[0]].capital=[["0","1"]];b.model.nodes[rc[1]].capital=[["0","-1"]];
 entry("F19_conditional_capital_allocation",b,[
  eq(r+"finite_mu_robust_value","1/2"),eq(r+"attainable_value_vectors.0.risk",[["0","0"]]),
  eq(r+"attainable_value_vectors.0.paths.0.errors",[0,1]),eq(r+"attainable_value_vectors.0.paths.1.errors",[0,0])
 ]);
 return{schema:"hepta.joint-exact-reference.fixtures.v1",candidate_calls:19,entries};
}