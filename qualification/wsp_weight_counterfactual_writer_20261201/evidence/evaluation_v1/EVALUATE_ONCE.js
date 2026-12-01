const expectedProtocolSha="d8b9a6a092416d9bf6908973a5ab4cd8db5657430331079dabcfa5ac18d833df";
const expectedWriterSealSha="172244089b1e1d55fa44d48b90990cb91063f09c97769783b6b34b4d10d712f1";
const bundle=load("wi_eval_bundle");
if(load("wi_evaluation_attempted")===true)throw Error("evaluation already attempted; no retry");
if(load("wi_evaluation_intent_readback_complete")!==true)throw Error("durable intent not authenticated");
const callSource=load("wi_eval_frozen_call_source");
store("wi_evaluation_attempted",true);
const begin=Date.now();
store("wi_evaluation_started",{date_utc:new Date(begin).toISOString(),attempt:1});
let outcome;
try{
  const entry=new Function("expectedProtocolSha","expectedWriterSealSha","bundle",callSource);
  const result=entry(expectedProtocolSha,expectedWriterSealSha,bundle);
  outcome={schema:"wsp-counterfactual-evaluation-observation-v1",status:"ENTRY_RETURNED",attempts:1,
    date_utc_started:new Date(begin).toISOString(),date_utc_finished:new Date().toISOString(),
    observed_entry_wall_milliseconds:Date.now()-begin,CPU_seconds:null,
    result,no_retry:true};
}catch(error){
  outcome={schema:"wsp-counterfactual-evaluation-observation-v1",status:"ENTRY_THROWN",attempts:1,
    date_utc_started:new Date(begin).toISOString(),date_utc_finished:new Date().toISOString(),
    observed_entry_wall_milliseconds:Date.now()-begin,CPU_seconds:null,
    error:{name:error.name,message:String(error.message)},scientific_prefix_unavailable:true,no_retry:true};
}
store("wi_evaluation_observation",outcome);
if(outcome.result)store("wi_evaluation_result",outcome.result);
text({status:outcome.status,result_status:outcome.result?.status,
  functional_successes:outcome.result?.functional_successes,ledger:outcome.result?.ledger,
  wall_ms:outcome.observed_entry_wall_milliseconds,CPU_seconds:null,error:outcome.error||outcome.result?.error||null});
