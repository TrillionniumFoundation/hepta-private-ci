"use strict";
function runFixedFourOutputBenchmark(factories,plan) {
  const result={schema:"hepta.recursive-NDU.four-output-result.v1",complete:false,first_error:null,stage:"create_modules",
    H_calls:0,model_calls:0,Reader_calls:0,new_parameter_candidates:0,original_profile_or_fee_changed:false,
    declared_progress_law_not_hardware_measurement:true,plan,controls:null,grid:null,hjb:null,root:null,checks:{},work:{},failure_prefix:null};
  let A=null,M=null,V=null;
  try{
    A=factories.createAuditArithmetic();M=factories.createFourOutputBenchmark(A);V=factories.createFourOutputChecks();
    result.stage="three_fixed_control_profiles";
    const controls=M.profiles(plan);result.controls=M.packProfiles(controls);
    result.stage="all_den16_simplex_points";result.grid=M.grid();
    result.stage="nine_exact_HJB_points";result.hjb=M.hjb(plan,controls);
    result.stage="original_Taylor_root_and_vertex";result.root=M.roots(plan,controls);
    result.stage="independent_exhaustive_grid_checks";result.checks.grid=V.grid(result.grid);
    result.stage="independent_HJB_checks";result.checks.hjb=V.hjb(result.hjb,plan);
    result.stage="independent_root_and_regret_checks";result.checks.root=V.root(result.root,plan);
    result.stage="actual_counter_checks";result.checks.counts=V.counts(M.snapshot(),A.snapshot());
    result.complete=true;result.stage="completed";
  }catch(error){
    result.first_error={name:String(error&&error.name||"Error"),message:String(error&&error.message||error),stage:result.stage};
  }finally{
    if(A)result.work.exact=A.snapshot();
    if(M){result.work.benchmark=M.snapshot();result.failure_prefix=M.failurePrefix();}
    if(V)result.work.independent_checker=V.snapshot();
  }
  return result;
}
return {runFixedFourOutputBenchmark};
