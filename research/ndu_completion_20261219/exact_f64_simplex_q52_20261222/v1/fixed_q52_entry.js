"use strict";
function runExactQ52Fixed(candidate,oracle,fixtures,binding){
 const out={schema:"hepta.exact-f64-simplex-q52.fixed-run.v1",passed:false,first_error:null,binding,
  candidate_started:0,candidate_returned:0,oracle_started:0,oracle_returned:0,
  checks:0,candidate_accepts:0,candidate_rejects:0,oracle_accepts:0,oracle_rejects:0,
  candidate_work:{steps:0,decode_attempts:0,decode_returns:0,comparisons:0,active_tests:0,small_divisions:0,hamilton_increments:0,max_bits:0},
  oracle_work:{steps:0,rationals:0,gcd_steps:0,comparisons:0,subsets:0,max_result_bits:0,max_intermediate_bits:0},
  comparison_products:0,max_comparison_product_bits:0,records:[]};
 function require0(ok,s){if(!ok)throw Error(s);}
 function check(ok,s){out.checks++;require0(ok,s);}
 function collect(dst,src){for(const k of Object.keys(dst)){
  require0(Number.isSafeInteger(src[k])&&src[k]>=0,"work_shape:"+k);
  dst[k]=k.startsWith("max_")?Math.max(dst[k],src[k]):dst[k]+src[k];
  require0(Number.isSafeInteger(dst[k]),"work_sum:"+k);
 }}
 function path(x,p){for(const k of p)x=x[k];return x;}
 try{
  require0(typeof candidate==="function"&&typeof oracle==="function"&&fixtures.schema==="hepta.exact-f64-simplex-q52.fixtures.v1"&&fixtures.cases.length===26,"frozen_entry_shape");
  require0(binding&&binding.candidate_sha256.length===64&&binding.oracle_sha256.length===64&&binding.fixtures_sha256.length===64,"binding_shape");
  for(const e of fixtures.cases){
   const row={id:e.id,candidate:null,oracle:null,checks_completed:0};out.records.push(row);
   out.candidate_started++;const c=candidate(e.input);row.candidate=c;out.candidate_returned++;
   out.oracle_started++;const o=oracle(e.input.words);row.oracle=o;out.oracle_returned++;
   if(c.complete)out.candidate_accepts++;else out.candidate_rejects++;
   if(o.complete)out.oracle_accepts++;else out.oracle_rejects++;
   collect(out.candidate_work,c.work);collect(out.oracle_work,o.work);
   const start=out.checks;
   check(c.complete===e.expected.complete,e.id+":candidate_complete");
   check((c.first_error===null?null:c.first_error.message)===e.expected.error,e.id+":candidate_error");
   check(o.complete===e.expected.oracle_complete,e.id+":oracle_complete");
   if(e.expected.complete){
    check(JSON.stringify(c.counts)===JSON.stringify(e.expected.counts),e.id+":manual_counts");
    check(c.prefix.rho===e.expected.rho,e.id+":manual_rho");
    check(JSON.stringify(c.prefix.words)===JSON.stringify(e.input.words),e.id+":raw_words_preserved");
    check(JSON.stringify(c.counts)===JSON.stringify(o.counts),e.id+":oracle_counts");
    const active=c.prefix.order.slice(0,c.prefix.rho).sort((a,b)=>a-b);
    check(JSON.stringify(active)===JSON.stringify(o.active_set),e.id+":oracle_positive_active_set");
    check(c.work.small_divisions===4,e.id+":only_four_small_divisions");
    for(let i=0;i<4;i++){
     const a=BigInt(c.prefix.numerators[i]),den=BigInt(c.prefix.rho)<<1074n;
     const p=o.projected[i].split("/").map(x=>BigInt(x)),left=a*p[1],right=den*p[0];
     const bits=Math.max((left<0n?-left:left).toString(2).length,(right<0n?-right:right).toString(2).length);
     out.comparison_products+=2;out.max_comparison_product_bits=Math.max(out.max_comparison_product_bits,bits);
     require0(bits<=2401,"cross_reference_product_bound");
     check(left===right,e.id+":oracle_exact_projection:"+i);
    }
   }
   for(const x of e.expected.extra)check(JSON.stringify(path(c,x.path))===JSON.stringify(x.equals),e.id+":"+x.path.join("."));
   row.checks_completed=out.checks-start;
  }
  require0(out.candidate_started===26&&out.candidate_returned===26&&out.oracle_started===26&&out.oracle_returned===26&&
   out.candidate_accepts===19&&out.candidate_rejects===7&&out.oracle_accepts===20&&out.oracle_rejects===6&&out.checks===275,"fixed_totals");
  require0(out.candidate_work.steps<=26*4096&&out.candidate_work.max_bits<=1151&&out.oracle_work.steps<=26*50000&&
   out.oracle_work.max_result_bits<=1200&&out.oracle_work.max_intermediate_bits<=2401&&out.comparison_products===152,"fixed_work_bounds");
  out.scope={new_qualification_invocations:1,python_candidate_runs:0,rust_compiles:0,rust_runs:0,HIA_runs:0,
   models:0,PEN_or_UJI_reads:0,H_or_host:0,exp:0,log:0,
   equivalence:"exact projection of original F64 values and Hamilton Q52; no raw-Q52-first approximation",
   performance_or_integration_claim:false};
  out.passed=true;
 }catch(e){out.passed=false;out.first_error={type:e.name||"Error",message:String(e.message||e),checks:out.checks};}
 return out;
}
