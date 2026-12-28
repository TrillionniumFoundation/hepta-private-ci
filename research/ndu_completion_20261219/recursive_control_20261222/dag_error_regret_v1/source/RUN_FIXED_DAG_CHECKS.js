"use strict";
function runFixedDagIntervalChecks(factories,plan) {
  const A=factories.createAuditArithmetic(),K=factories.createProductionRiccatiReference();
  const M=factories.createDagIntervalKernel(A,K),V=factories.createDagIntervalChecks(A);
  const result={schema:"hepta.Q48-DAG-interval-regret-result.v1",complete:false,status:"started",
    graphs:[],special:null,cache_inventory:null,first_error:null,
    scope:{H:0,Reader:0,model:0,Rust_calls:0,owner_changes:0,new_parameters:0,
      Q96_production_admitted:false,law:"fixed declared mathematical graphs only"}};
  let stage="plan";
  try {
    A.need(plan.schema==="hepta.Q48-DAG-interval-regret-plan.v1"&&plan.graphs.length===5,"frozen five graph plan");
    for(const g of plan.graphs) {
      const row={name:g.name};result.graphs.push(row);
      stage=g.name+":coarse";
      const coarse=M.evaluate(g,"Q48_exp_Q32_value");
      row.coarse=M.packed(coarse);V.table(g,row.coarse);
      stage=g.name+":fine";
      const fine=M.evaluate(g,"existing_exact_Taylor_Q96_reference");
      row.fine=M.packed(fine);V.table(g,row.fine);
      stage=g.name+":coarse_fixed";
      const cp=M.evaluate(g,"Q48_exp_Q32_value",true);
      row.coarse_policy=M.packed(cp);V.table(g,row.coarse_policy);
      stage=g.name+":fine_fixed";
      const fp=M.evaluate(g,"existing_exact_Taylor_Q96_reference",true);
      row.fine_policy=M.packed(fp);V.table(g,row.fine_policy);
      stage=g.name+":transport";
      row.coarse_transport=M.transport(g,cp);V.transport(g,row.coarse_policy,row.coarse_transport);
      row.fine_transport=M.transport(g,fp);V.transport(g,row.fine_policy,row.fine_transport);
      stage=g.name+":regret";
      row.coarse_regret=M.regret(g,coarse,cp);row.fine_regret=M.regret(g,fine,fp);
      stage=g.name+":refinement";row.refinement=M.refine(g,coarse,fine);
    }
    stage="independent exact examples";result.special=V.special(result.graphs,plan);
    stage="cache identity";result.cache_inventory=M.cacheInventory();V.cache(result.cache_inventory,plan);
    stage="actual counts";V.counters(M.snapshot(),K.snapshot(),A.snapshot());
    result.complete=true;result.status="all_fixed_checks_passed";
  } catch(error) {
    result.status="incomplete";result.first_error={stage,name:error.name,message:String(error.message)};
  } finally {
    result.actual_work={core:M.snapshot(),production_kernel:K.snapshot(),exact:A.snapshot(),checker:V.snapshot()};
    result.failure_prefix={core:M.failurePrefix(),production_kernel:K.failurePrefix(),checker:V.failurePrefix()};
  }
  return result;
}
return {runFixedDagIntervalChecks};
