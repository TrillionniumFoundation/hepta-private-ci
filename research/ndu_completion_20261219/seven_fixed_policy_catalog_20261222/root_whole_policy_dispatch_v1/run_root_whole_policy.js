"use strict";
// One synthetic qualification, then one fixed-table quantization; never dispatch a model.
function runRootWholePolicyPlan(packetText,planText,bundleText){
  const result={schema:"hepta.whole-policy-root.execution.v1",passed:false,first_error:null,
    qualification:"not_run",quantization:"not_run",physical_dispatches:0,
    new_model:0,new_AD:0,new_exp:0,new_log:0,new_LP_solve:0,new_RNG:0};
  const artifacts=[];let stage="qualification";
  try{
    const q=runRootWholePolicyQualification();
    artifacts.push({name:"QUALIFICATION.json",text:q.text});
    result.qualification=q.result.passed?"passed":"failed";
    if(!q.result.passed){result.first_error={stage,detail:q.result.first_error};return {result,artifacts};}
    stage="quantization";
    const v=RootWholePolicy.verify(packetText,planText,bundleText);
    artifacts.push({name:"QUANTIZATION.json",text:v.text});
    result.quantization=v.result.passed?"passed":"failed";
    result.passed=v.result.passed;
    if(!v.result.passed)result.first_error={stage,detail:v.result.first_error};
  }catch(e){result[stage]="failed";result.first_error={stage,code:e&&e.code||e&&e.message||"Error"};
    result.complete_artifact_for_failed_stage=artifacts.some(a=>a.name===(stage==="qualification"?"QUALIFICATION.json":"QUANTIZATION.json"));}
  return {result,artifacts};
}
