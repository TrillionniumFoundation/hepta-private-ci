"use strict";
function runFixedWhiteningChecks(factories,plan) {
  const A=factories.createAuditArithmetic(),M=factories.createWhiteningEnvelope(A),V=factories.createWhiteningChecks(A);
  const result={schema:"hepta.standalone-whitening-envelope-result.v1",complete:false,status:"started",
    cases:[],first_unexpected_error:null,actual_work:null,
    scope:{H:0,Rust_calls:0,Reader:0,model:0,owner_changes:0,old_fixture_calls:0,
      existing_API_changed:false,reference:"fixed-bit linear algebra, not a production receipt"}};
  let stage="fixed plan";
  try {
    A.need(plan.schema==="hepta.standalone-whitening-envelope-plan.v1"&&plan.cases.length===9,"fixed nine-case plan");
    for(const c of plan.cases){
      stage=c.name+":reference";const returned=M.convert(c);result.cases.push(returned);
      stage=c.name+":independent checker";V.one(c,returned);
    }
    stage="actual counters";V.finish(M.snapshot(),A.snapshot());
    result.complete=true;result.status="all_fixed_checks_passed";
  }catch(error){
    result.status="incomplete";result.first_unexpected_error={stage,name:error.name,message:String(error.message)};
  }finally{
    result.actual_work={reference:M.snapshot(),exact:A.snapshot(),checker:V.snapshot()};
    result.failure_prefix=M.failurePrefix();
  }
  return result;
}
return {runFixedWhiteningChecks};
