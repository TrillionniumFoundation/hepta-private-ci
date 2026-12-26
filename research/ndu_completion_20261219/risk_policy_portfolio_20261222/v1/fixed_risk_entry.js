"use strict";
function runRiskPortfolioFixed(oracle,verify,fixtures,binding){
 const out={schema:"hepta.risk-policy-portfolio.fixed-run.v1",passed:false,first_error:null,binding,
  oracle_started:0,oracle_returned:0,verifier_started:0,verifier_returned:0,completed:0,rejected:0,checks:0,
  work:{integer:0,rational:0,gcd_iterations:0,comparisons:0,guards:0,atoms:0,policies:0,backups:0,forward_steps:0,capital_nodes:0,lp_bases:0,gauss_pivots:0,max_bits:0},
  verifier_work:{normalizations:0,gcd_iterations:0,comparisons:0,integer_products:0,checks:0,max_bits:0},records:[]};
 function must(ok,s){if(!ok)throw Error(s);}
 function check(ok,s){out.checks++;must(ok,s);}
 function get(x,p){for(const k of p)x=x[k];return x;}
 function collect(dst,src){for(const k of Object.keys(dst)){must(Number.isSafeInteger(src[k])&&src[k]>=0,"counter_shape:"+k);dst[k]=k==="max_bits"?Math.max(dst[k],src[k]):dst[k]+src[k];must(Number.isSafeInteger(dst[k]),"counter_sum:"+k);}}
 try{
  must(typeof oracle==="function"&&typeof verify==="function"&&fixtures.schema==="hepta.risk-policy-portfolio.fixtures.v1"&&fixtures.cases.length===8,"frozen_entry_shape");
  must(binding&&typeof binding.core_sha256==="string"&&binding.core_sha256.length===64&&typeof binding.fixtures_sha256==="string"&&binding.fixtures_sha256.length===64,"source_binding_shape");
  for(const c of fixtures.cases){
   const row={id:c.id,oracle:null,verifier:null,completed_checks:0};out.records.push(row);
   out.oracle_started++;row.oracle=oracle(c.input);out.oracle_returned++;
   const r=row.oracle;collect(out.work,r.work);if(r.complete)out.completed++;else out.rejected++;
   const before=out.checks;
   check(r.complete===c.expected.complete,c.id+":complete");
   check((r.first_error===null?null:r.first_error.message)===c.expected.error,c.id+":first_error");
   for(const e of c.expected.checks)check(JSON.stringify(get(r,e.path))===JSON.stringify(e.equals),c.id+":"+e.path.join("."));
   if(c.expected.lp){
    out.verifier_started++;row.verifier=verify(r.result.lp);out.verifier_returned++;const v=row.verifier;
    collect(out.verifier_work,v.work);
    check(v.complete===true,c.id+":independent_primal_dual");
    check(v.first_error===null,c.id+":verifier_first_error");
    check(v.value===r.result.lp.value,c.id+":verified_value");
    check(v.dimension===r.result.lp.dimension,c.id+":verified_dimension");
    check(v.rows===r.result.lp.rows.length,c.id+":verified_rows");
   }
   row.completed_checks=out.checks-before;
  }
  check(out.work.atoms===70,"full_and_partial_structural_atoms");
  check(out.work.policies===11,"enumerated_policy_tables");
  check(out.work.backups===134,"nonlinear_and_linear_backups");
  check(out.work.forward_steps===136,"all_world_forward_paths");
  check(out.work.capital_nodes===250,"conditional_capital_nodes");
  check(out.work.lp_bases===243,"all_vertices_plus_retained_failed_prefix");
  check(out.completed===4&&out.rejected===4,"four_complete_four_rejected");
  must(out.oracle_started===8&&out.oracle_returned===8&&out.verifier_started===3&&out.verifier_returned===3&&out.checks===98,"fixed_totals");
  must(out.work.max_bits<=256&&out.work.integer<=160000000&&out.work.rational<=16000000&&out.work.lp_bases<=8*1365,"work_bounds");
  out.scope={new_pure_entry_invocations:1,random_draws:0,model_or_data_calls:0,H_host_Rust_HIA:0,exp_or_log:0,
   early_public_seed:"A declared enlargement of deterministic policies, with a charged synthetic aux unit and affine seed aggregator.",
   exact_optimum:"Only the admitted finite complete-policy mixture and explicit finite root-law catalogue.",
   infinite_convex_U_solved:false,physical_price:null};
  out.passed=true;
 }catch(e){out.passed=false;out.first_error={type:e.name||"Error",message:String(e.message||e),checks:out.checks};}
 return out;
}
