"use strict";
function runEndogenousPreferenceFixed(oracle,fixtures,binding){
 const out={schema:"hepta.endogenous-preference.fixed-run.v1",passed:false,first_error:null,binding,
  calls_started:0,calls_returned:0,complete:0,rejected:0,checks:0,records:[],
  work:{integer:0,rational:0,gcd_iterations:0,comparisons:0,guards:0,policies:0,refines:0,preference_steps:0,preference_changes:0,emits_started:0,emits_completed:0,backups:0,nonlinear_backups:0,terminal_worlds:0,risk_terms:0,capital_joins:0,max_bits:0}};
 function must(ok,s){if(!ok)throw Error(s);}
 function check(ok,s){out.checks++;must(ok,s);}
 function get(x,path){for(const k of path)x=x[k];return x;}
 try{
  must(typeof oracle==="function"&&fixtures.schema==="hepta.endogenous-preference.fixtures.v1"&&fixtures.cases.length===7,"fixed_input");
  must(binding&&typeof binding.core_sha256==="string"&&binding.core_sha256.length===64&&typeof binding.fixtures_sha256==="string"&&binding.fixtures_sha256.length===64,"source_binding");
  for(const c of fixtures.cases){
   const row={id:c.id,result:null,completed_checks:0};out.records.push(row);
   out.calls_started++;row.result=oracle(c.input);out.calls_returned++;
   const r=row.result;for(const k of Object.keys(out.work)){must(Number.isSafeInteger(r.work[k])&&r.work[k]>=0,"counter:"+k);out.work[k]=k==="max_bits"?Math.max(out.work[k],r.work[k]):out.work[k]+r.work[k];must(Number.isSafeInteger(out.work[k]),"counter_sum:"+k);}
   if(r.complete)out.complete++;else out.rejected++;
   const begin=out.checks;check(r.complete===c.expected.complete,c.id+":complete");
   check((r.first_error===null?null:r.first_error.message)===c.expected.error,c.id+":first_error");
   for(const e of c.expected.checks)check(JSON.stringify(get(r,e.path))===JSON.stringify(e.equals),c.id+":"+e.path.join("."));
   row.completed_checks=out.checks-begin;
  }
  const expected={policies:20,refines:32,preference_steps:32,preference_changes:24,emits_started:20,emits_completed:16,backups:104,nonlinear_backups:66,terminal_worlds:40,risk_terms:160,capital_joins:80};
  for(const k of Object.keys(expected))check(out.work[k]===expected[k],"aggregate:"+k);
  check(out.complete===6&&out.rejected===1,"six_complete_one_reject");
  must(out.calls_started===7&&out.calls_returned===7&&out.checks===81,"fixed_totals");
  must(out.work.max_bits<=128&&out.work.integer<=7000000&&out.work.rational<=700000,"aggregate_bounds");
  out.scope={Episode_subject:true,dynamic_P_is_not_X_or_H:true,selected_parameters_fixed:true,pure_synthetic:true,
   same_mu_gains_required:true,external_accuracy_improvement_claim:false,
   continuous_HJB_or_FBSDE_implemented:false,infinite_convex_mu_solved:false,physical_price:null,
   models:0,random_samples:0,exp_log:0,H_host_Rust_HIA:0};
  out.passed=true;
 }catch(e){out.passed=false;out.first_error={type:e.name||"Error",message:String(e.message||e),checks:out.checks};}
 return out;
}
