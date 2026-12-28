"use strict";
function runFixedCostLocation(factories,plan) {
  const result={schema:"hepta.recursive-NDU.cost-location-result.v1",complete:false,first_error:null,
    stage:"create_modules",H_calls:0,model_calls:0,Reader_calls:0,new_parameter_candidates:0,
    original_owner_profile_changed:false,plan,identities:[],B:null,trees:[],driver:null,checks:{},work:{},failure_prefix:null};
  let M=null,V=null;
  try {
    M=factories.createCostLocationReference();V=factories.createCostLocationChecks();
    result.stage="cost_position_witness";
    const E=M.read(plan.witness.E),y=M.read(plan.witness.A.gross),cost=M.read(plan.witness.A.cost);
    result.identities.push(M.packIdentity(M.costPositionIdentity(E,y,cost)));
    result.stage="zero_cost_competitor";result.B=M.pack(M.flow(E,M.read(plan.witness.B.gross)));
    for(let j=0;j<plan.identity_boundaries.length;j++){
      result.stage="identity_boundary_"+j;const x=plan.identity_boundaries[j];
      result.identities.push(M.packIdentity(M.costPositionIdentity(M.read(x.E),M.read(x.y),M.read(x.cost))));
    }
    result.stage="compile_two_level_random_cost_graph";const tree=M.compileTree(plan.tree);
    result.model_counts={nodes:tree.node_count,edges:tree.edge_count};
    for(let j=0;j<plan.tree_cases.length;j++){
      const row={initial_cost:plan.tree_cases[j].C,net:null,shifted:null};result.trees.push(row);
      result.stage="net_tree_"+j;row.net=M.evaluate(tree,M.read(row.initial_cost),"net");
      result.stage="shifted_tree_"+j;row.shifted=M.evaluate(tree,M.read(row.initial_cost),"shifted");
    }
    result.stage="BSDE_drift_and_diffusion_point";
    const d=plan.driver,args=Object.fromEntries(["w","C","zW","k","rate"].map(k=>[k,M.read(d[k])]));
    const f=(u,z)=>M.add(M.mul(u,M.add(u,M.four)),M.mul(z,z));
    result.driver=M.packIdentity(M.transformedDriver(f,args));
    result.stage="general_polynomial_identity";result.checks.polynomial=V.polynomial();
    result.stage="independent_rank_and_identity_checks";result.checks.witness=V.witnesses(result,plan);
    result.stage="independent_random_cost_tree_checks";result.checks.trees=V.trees(result.trees,plan);
    result.stage="independent_BSDE_checks";result.checks.driver=V.driver(result.driver,plan);
    result.stage="fixed_actual_counts";result.checks.counts=V.counts(M.snapshot(),plan);
    result.complete=true;result.stage="completed";
  }catch(error){
    result.first_error={name:String(error&&error.name||"Error"),message:String(error&&error.message||error),stage:result.stage};
  }finally{
    if(M){result.work.reference=M.snapshot();result.failure_prefix=M.failurePrefix();}
    if(V)result.work.independent_checker=V.snapshot();
  }
  return result;
}
return {runFixedCostLocation};
