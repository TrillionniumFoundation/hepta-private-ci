"use strict";
function runSevenSavedCatalog(payloadText,expected,reducedCaps={}) {
  let w=null;
  const result={schema:"hepta.seven-fixed-columns.exact-LP-result.v1",execution_complete:false,first_error:null,
    admission:null,baseline:null,solution:null,work:null,physical_dispatcher:null,physical_mixture_verified:false,
    evaluation:"Exact arithmetic on pinned saved F64 values; no certification of Torch exp or future physical implementation",
    new_model:0,new_AD:0,new_exp:0,new_log:0,new_training:0,new_sampling:0};
  try{
    w=makeSevenLPWork(reducedCaps);result.work=w.state;
    const bound=admitSevenCatalog(payloadText,expected,w);result.admission=bound.admission;
    const p=bound.problem,den=w.mul(BigInt(p.population),1n<<BigInt(p.unit_exponent));
    result.baseline={column:0,feasible_for_saved_relative_rows:true,objective:w.fraction(p.C[0],den),strict_gain:false,
      interpretation:"retains original saved baseline without constructing a new dispatcher"};
    result.solution=solveSevenSavedProblem(p,w);result.execution_complete=true;
  }catch(e){
    result.first_error={code:e?.code||e?.name||"Error",message:String(e?.message||e)};
    if(w&&w.state.first_error===null)w.state.first_error={code:result.first_error.code,details:result.first_error.message};
  }
  const text=JSON.stringify(result)+"\n";
  const outputBytes=text.length>2097152?text.length:utf8(text).length;
  if(outputBytes>2097152){result.execution_complete=false;result.first_error=result.first_error||{code:"seven_LP_output_cap",message:"Serialization refused; partial result and work retained in memory"};
    if(w&&w.state.first_error===null)w.state.first_error={code:"seven_LP_output_cap",details:{bytes:outputBytes}};
    return {result,text:null,output_refused:true,output_bytes:outputBytes};}
  return {result,text,output_bytes:outputBytes};
}
