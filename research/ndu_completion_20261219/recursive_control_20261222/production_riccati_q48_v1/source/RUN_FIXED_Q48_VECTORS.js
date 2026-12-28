"use strict";
function runProductionRiccatiVectors(factories,plan) {
  const result={schema:"hepta.production-Riccati-Q48-result.v1",complete:false,first_error:null,stage:"create",
    H:0,model:0,Reader:0,training:0,production_Rust_calls:0,owner_mutations:0,
    scope:"Independent bounded integer mathematical reference, not production Rust qualification",
    plan,exponentials:[],flows:[],signed:[],selectors:[],final_checks:null,work:{},failure_prefix:null};
  let A=null,M=null,V=null;
  try{
    A=factories.createAuditArithmetic();M=factories.createProductionRiccatiReference();V=factories.createProductionRiccatiChecks(A);
    for(const fixture of plan.profiles){
      result.stage="exponential:"+fixture.name;
      const row=M.exponential(fixture.P,fixture.duration);row.profile=fixture.name;
      result.exponentials.push(row);row.independent=V.exponential(row,fixture);
      for(const mean of plan.means){
        result.stage="conditional_mean:"+fixture.name+":"+mean.name;
        const value=M.meanFlow(row,mean.children);value.profile=fixture.name;value.mean_case=mean.name;
        result.flows.push(value);value.independent=V.meanFlow(value,mean,row);
      }
    }
    for(const fixture of plan.signed){
      result.stage="negative_rounding";
      const row=M.negativeOutward(BigInt(fixture.n),BigInt(fixture.d));
      result.signed.push({fixture,returned:row});V.signed(row,fixture);
    }
    for(const fixture of plan.selectors){
      result.stage="strict_selector";
      const row=M.chooseStrict(fixture.menu);
      result.selectors.push({fixture,returned:row});V.selector(row,fixture);
    }
    result.stage="fixed_counts_and_universal_integer_inequalities";
    result.final_checks=V.final(M.snapshot(),A.snapshot(),plan);
    result.complete=true;result.stage="completed";
  }catch(error){
    result.first_error={name:String(error&&error.name||"Error"),message:String(error&&error.message||error),stage:result.stage};
  }finally{
    if(A)result.work.original_exact=A.snapshot();
    if(M){result.work.Q48_reference=M.snapshot();result.failure_prefix={Q48_reference:M.failurePrefix()};}
    if(V){result.work.independent_checker=V.snapshot();result.failure_prefix={...(result.failure_prefix||{}),checker:V.failurePrefix()};}
  }
  return result;
}
return {runProductionRiccatiVectors};
