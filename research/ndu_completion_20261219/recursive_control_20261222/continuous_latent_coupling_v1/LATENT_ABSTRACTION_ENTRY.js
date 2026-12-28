"use strict";
// One frozen pure-mathematical entry. Factories and plan are bound by REQUEST.
function runLatentAbstractionReference(createArithmetic,createProducer,createChecker,plan) {
  const result={schema:"hepta.continuous-latent-abstraction-result.v1",complete:false,
    stage:"construct",first_error:null,core:null,verification:null,
    work:{core:null,independent:null},scope:{H:0,Rust:0,Reader:0,model:0,owner:0,
      new_training_candidates:0,RNG:0,old_fixture_entries:0}};
  let coreA=null,checkA=null,producer=null,checker=null;
  try {
    coreA=createArithmetic();producer=createProducer(coreA);
    result.stage="core";
    result.core=producer.compute(plan);
    checkA=createArithmetic();checker=createChecker(checkA);
    result.stage="independent_checks";
    result.verification=checker.check(plan,result.core);
    result.stage="complete";result.complete=true;
  } catch(error) {
    result.first_error=String(error&&error.message||error);
    if(result.core===null&&producer)result.core=producer.snapshot();
    if(result.verification===null&&checker)result.verification=checker.snapshot();
  } finally {
    result.work.core=coreA?coreA.snapshot():null;
    result.work.independent=checkA?checkA.snapshot():null;
  }
  return result;
}
return {runLatentAbstractionReference};
