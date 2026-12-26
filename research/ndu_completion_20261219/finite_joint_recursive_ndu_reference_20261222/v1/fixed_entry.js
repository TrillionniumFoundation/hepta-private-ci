"use strict";
function runJointExactFixed(reference,fixtures,binding){
 const out={schema:"hepta.joint-exact-reference.fixed-run.v1",passed:false,first_error:null,
  binding,planned_calls:19,calls_started:0,calls_returned:0,checks:0,accepted:0,rejected:0,
  records:[],work:{integer:0,rational:0,gcd:0,comparisons:0,guards:0,atoms:0,policy_tables:0,node_backups:0,forward_steps:0,error_nodes:0,max_bits:0}};
 function check(ok,label){out.checks++;if(!ok)throw Error(label);}
 function get(x,path){for(const k of path){if(x===null||x===undefined)throw Error("missing_expected_path:"+path.join("."));x=x[k];}return x;}
 try{
  if(typeof reference!=="function"||!fixtures||fixtures.schema!=="hepta.joint-exact-reference.fixtures.v1"||
    fixtures.candidate_calls!==19||!Array.isArray(fixtures.entries)||fixtures.entries.length!==19)throw Error("fixed_entry_shape");
  if(!binding||binding.execution_kind!=="pure_v8_exact_mathematics"||binding.source_sha256.length!==64||binding.fixtures_sha256.length!==64)throw Error("binding_shape");
  for(const e of fixtures.entries){
   out.calls_started++;
   const actual=reference(e.input);
   out.calls_returned++;
   const rec={id:e.id,checks_started:out.checks,checks_completed:null,actual};out.records.push(rec);
   if(actual.complete)out.accepted++;else out.rejected++;
   for(const k of Object.keys(out.work)){
    if(!Number.isSafeInteger(actual.work[k])||actual.work[k]<0)throw Error("work_counter:"+k);
    out.work[k]=k==="max_bits"?Math.max(out.work[k],actual.work[k]):out.work[k]+actual.work[k];
    if(!Number.isSafeInteger(out.work[k]))throw Error("aggregate_work_integer");
   }
   check(actual.complete===e.expected.complete,e.id+":complete");
   check((actual.first_error===null?null:actual.first_error.message)===e.expected.first_error,e.id+":first_error");
   for(const x of e.expected.checks)check(JSON.stringify(get(actual,x.path))===JSON.stringify(x.equals),e.id+":"+x.path.join("."));
   rec.checks_completed=out.checks-rec.checks_started;
  }
  if(out.calls_started!==19||out.calls_returned!==19||out.checks!==110||out.accepted!==15||out.rejected!==4)throw Error("fixed_totals");
  if(out.work.integer>19000000||out.work.rational>3800000||out.work.comparisons>5700000||
    out.work.guards>3800000||out.work.node_backups>950000||out.work.forward_steps>622592||
    out.work.max_bits>128)throw Error("aggregate_work_cap");
  out.scope={models:0,host_jobs:0,data_access:0,random_draws:0,exp_calls:0,log_calls:0,
    fixed_PEN_or_UJI_experiments:false,infinite_convex_U_solution:false,neural_global_optimum:false,
    physical_cost:null,reference:"19 fixed synthetic exact finite mathematical inputs"};
  out.passed=true;
 }catch(e){out.passed=false;out.first_error={type:e.name||"Error",message:String(e.message||e),calls_started:out.calls_started,calls_returned:out.calls_returned,checks:out.checks};}
 return out;
}
