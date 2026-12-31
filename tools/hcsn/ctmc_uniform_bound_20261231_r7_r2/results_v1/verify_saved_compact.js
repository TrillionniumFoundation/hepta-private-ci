"use strict";
/* Saved decimal/metadata audit only. No scientific modules, integrals or references.
   Run in JS with auditSaved(JSON), or require this file and call auditSaved.
   All scientific decimal comparisons use BigInt rational arithmetic. */
function auditSaved(data) {
  function rat(s) {
    if (typeof s !== "string") throw Error("Exact decimal string required");
    if (s.includes("/")) {const a=s.split("/");if(a.length!==2)throw Error("Rational");
      return norm(BigInt(a[0]),BigInt(a[1]));}
    const m=/^([+-]?)(\d+)(?:\.(\d*))?(?:[Ee]([+-]?\d+))?$/.exec(s);
    if(!m)throw Error("Decimal");
    const digits=m[2]+(m[3]||""), e=Number(m[4]||0)-(m[3]||"").length;
    if(!Number.isSafeInteger(e)||Math.abs(e)>1000)throw Error("Exponent budget");
    const n=(m[1]==="-"?-1n:1n)*BigInt(digits);
    return e>=0?norm(n*10n**BigInt(e),1n):norm(n,10n**BigInt(-e));
  }
  function norm(n,d){if(d===0n)throw Error("Zero denominator");if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;while(b){const t=a%b;a=b;b=t;}return {n:n/a,d:d/a};}
  function cmp(a,b){const v=a.n*b.d-b.n*a.d;return v<0n?-1:v>0n?1:0;}
  function sub(a,b){return norm(a.n*b.d-b.n*a.d,a.d*b.d);}
  function add(a,b){return norm(a.n*b.d+b.n*a.d,a.d*b.d);}
  function show(a){return a.n.toString()+"/"+a.d.toString();}
  function eq(a,b){return JSON.stringify(a)===JSON.stringify(b);}
  const c=data.compact, receipt=data.receipt, w=receipt.wrapper;
  const progress=data.progress, started=data.started, pre=data.preflight, final=data.final;
  const checks={}, details={};
  function check(name,v){checks[name]=v===true;if(!checks[name])throw Error(name);}
  const expected=["mu0_coarse","mu0_fine","mu1_coarse","mu1_fine","mu2_coarse","mu2_fine"];
  check("execution_identity_and_scientific_rejection_preserved",
    [progress,started,final].every(x=>x.execution_id===c.execution_id)
    &&w.science_execution_id===c.execution_id&&c.wrapper_execution_id===w.execution_id
    &&c.acceptance===false&&receipt.acceptance===false&&w.science_acceptance===false
    &&final.scientific_acceptance===false&&c.status==="bound_method_rejected"
    &&final.status==="bound_method_rejected");
  check("all_six_configs_ordered_and_two_states",
    eq(c.rows.map(r=>r.name),expected)&&eq(started.rows.map(r=>r.name),expected)
    &&eq(progress.rows.map(r=>r.name),expected)
    &&c.rows.every(r=>eq(Object.keys(r.latest.states),["fresh","mixed"])));
  let qualified=0,obstructed=0,minFine=null,minCoarse=null;
  const decisions=[];
  for(let i=0;i<c.rows.length;i++){
    const row=c.rows[i], fine=i%2===1, gate=rat(fine?"1/100":"1/50");
    if(row.mu!==["-1/5","0","1/5"][Math.floor(i/2)]||
       row.delta!==(fine?"1/16":"1/8")||cmp(rat(row.gate),gate)!==0)
      throw Error("Frozen row coordinates");
    for(const name of ["fresh","mixed"]){
      const b=row.latest.bounds[name], integral=row.latest.integrals[name];
      const lo=rat(b.absolute_transform_majorant_lower),hi=rat(b.space_error_upper);
      const tail=rat(b.high_frequency_upper),escape=rat(b.upper_escape_upper);
      if(cmp(lo,rat("0"))<0||cmp(lo,hi)>0||cmp(tail,rat("0"))<0||
        cmp(escape,rat("0"))<0||cmp(add(tail,escape),hi)>0||
        cmp(rat(integral[0]),rat("0"))<0||
        cmp(rat(integral[0]),rat(integral[1]))>0)
        throw Error("Saved interval ordering");
      if(fine){
        if(row.latest.states[name]!=="qualified"||cmp(hi,gate)>0||
          row.status!=="completed"||row.acceptance!==true)throw Error("Fine gate");
        qualified++;const margin=sub(gate,hi);
        if(minFine===null||cmp(margin,minFine)<0)minFine=margin;
        decisions.push({row:row.name,initial:name,status:"qualified",
          gate_margin_exact:show(margin)});
      }else{
        if(row.latest.states[name]!=="fixed_majorant_obstruction"||cmp(lo,gate)<=0||
          row.status!=="bound_method_rejected"||row.acceptance!==false)
          throw Error("Coarse majorant gate");
        obstructed++;const margin=sub(lo,gate);
        if(minCoarse===null||cmp(margin,minCoarse)<0)minCoarse=margin;
        decisions.push({row:row.name,initial:name,status:"fixed_majorant_obstruction",
          majorant_excess_exact:show(margin)});
      }
    }
  }
  check("six_fine_exact_decimal_gates_and_six_coarse_majorant_obstructions",
    qualified===6&&obstructed===6);
  details.decisions=decisions;details.minimum_fine_gate_margin=show(minFine);
  details.minimum_coarse_majorant_excess=show(minCoarse);
  check("checkpoint_final_numeric_payloads_agree",
    c.rows.every((r,i)=>eq(r.latest,progress.rows[i].latest)&&
      r.nodes===progress.rows[i].nodes_in_RAM));
  check("all_operation_attempts_completed_without_failure",
    eq(c.counts,progress.attempts)&&Object.values(c.counts).every(r=>
      Number.isSafeInteger(r.started)&&r.started===r.completed&&r.failed===0));
  const panels=c.rows.reduce((s,r)=>s+r.nodes,0);
  const splits=c.rows.reduce((s,r)=>s+r.iterations-1,0);
  check("panel_jet_split_accounting",panels===1252&&splits===581&&
    panels===6*15+2*splits&&c.counts.panel.completed===panels&&
    c.counts.jet.completed===2*panels&&c.counts.split.completed===splits&&
    c.rows.every(r=>r.nodes===15+2*(r.iterations-1))&&
    c.counts.context.completed===6&&c.counts.tail.completed===6);
  check("six_primitive_checks_passed",
    Object.keys(c.primitive_checks).length===6&&
    Object.values(c.primitive_checks).every(x=>x===true));
  const fs=Object.fromEntries(c.files.map(x=>[x.path.split("/").pop(),x]));
  check("raw_and_zip_identities_bound_by_actual_receipts",
    fs["RESULTS.json"].bytes===7788052&&
    fs["RESULTS.json"].sha256===final.results_sha256&&
    final.results_bytes===7788052&&
    fs["CTMC_UNIFORM_RESULTS.zip"].bytes===receipt.archive_bytes&&
    fs["CTMC_UNIFORM_RESULTS.zip"].sha256===receipt.archive_sha256&&
    receipt.archive_bytes===1387628&&receipt.archive_error===null&&
    eq(final,w.final_science_receipt));
  check("one_child_one_gate_actual_termination_not_all_scientific_pass",
    w.child_attempts===1&&w.child_processes_started===1&&w.science_gate_writes===1&&
    w.child_returncode===2&&w.child_termination_confirmed===true&&
    w.child_spawn_outcome==="popen_returned"&&w.status==="child_terminal"&&
    w.accepted===false&&w.frozen_panel_shape_verified===false&&
    w.source_identity_verified===true&&w.post_source_verified===true&&
    w.result_identities_verified===true&&w.raw_result_receipt_verified===true);
  const lim=w.resource_limits;
  check("actual_parent_child_resources_bound_and_read_back",
    eq(lim.affinity_actual,[1])&&eq(lim.affinity_after,[1])&&
    eq(w.parent_resource_admitted.affinity,[1])&&
    eq(lim.rlimit_as_actual,[1073741824,1073741824])&&
    eq(lim.rlimit_as_after,[1073741824,1073741824])&&
    eq(w.parent_resource_admitted.rlimit_as,[268435456,268435456])&&
    receipt.total_process_address_limit_bytes===1342177280&&
    lim.parent_death_signal_readback===9&&lim.parent_death_signal_after===9&&
    lim.parent_installation_race_check===true&&
    lim.scientific_module_imported_before_gate===false&&
    lim.arithmetic_module_present_after===true&&lim.model_module_present_after===true&&
    lim.rounding_mode_before===0&&lim.rounding_mode_after===0&&
    w.resource_contract_verified===true);
  check("unique_local_provider_and_unchanged_payload_identity",
    pre.request_id===c.request_id&&w.request_id===c.request_id&&
    pre.source_commit===c.source_commit&&w.source_commit===c.source_commit&&
    pre.wrapper_commit===c.runner_commit&&
    pre.payload_sha256==="54d3aac97cef55595ceb4422a1a1f4c4e65886dfcd428eb82d7a1a28edf6b253"&&
    pre.payload_bytes===110544&&pre.provider===w.provider&&
    pre.cloud_plan_submitted===false&&pre.cloud_science_submitted===false&&
    pre.ROG_science_submitted===false&&pre.provider_rejection_claimed===false&&
    pre.new_identity_after_unknown_science===false&&
    pre.external_supervisor_contract.executable==="/usr/bin/timeout");
  check("science_and_wrapper_costs_within_original_limits",
    c.science_seconds>0&&c.science_seconds<=180&&
    c.science_seconds<=final.total_entrypoint_seconds&&
    final.total_entrypoint_seconds<=w.child_seconds&&
    w.child_seconds<=receipt.wrapper_seconds_through_archive&&
    receipt.wrapper_seconds_through_archive<=240&&
    receipt.wrapper_240_seconds===true&&
    !w.global_deadline_triggered&&!w.soft_timeout_triggered&&!w.hard_timeout_triggered&&
    w.parent_signals.length===0);
  check("frozen_scientific_parameters_and_no_new_reference_calls",
    eq(started.frozen_parameters,{
      D:"8/25",reset:"17/20",refractory:"1/5",upper:"4",Tmax:"6/5",
      q:"1/2",omega:"4096",upper_escape_q:"8",
      base_breakpoints:["0","1/4","1/2","1","2","4","8","16","32","64",
        "128","256","512","1024","2048","4096"]})&&
    ["new_gaussian_reference_calls","new_financial_calls",
     "new_trajectory_simulations","new_ctmc_grid_trajectories"].every(k=>started[k]===0));
  const source=w.source_sha256;
  check("scientific_source_identities_pre_post_agree",
    w.post_source_progress.length===4&&w.post_source_progress.every(r=>
      r.status==="completed"&&source[r.path]===r.sha256)&&
    source["tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/model.py"]===
      "43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5"&&
    source["tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/arithmetic.py"]===
      "a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149"&&
    source["tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/qualify.py"]===
      "bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8");
  return {schema:"hepta.hcsn.r7r2.saved-compact-review.v1",
    reviewed_scientific_execution_id:c.execution_id,checks,details,
    review_acceptance:Object.values(checks).every(Boolean),
    scientific_acceptance:c.acceptance,
    scope:"Exact saved-decimal gate/accounting/identity review; no re-evaluation of all raw interval nodes",
    scientific_calls:0,gaussian_calls:0,ode_calls:0,
    raw_archive_recomputed_or_replaced:false};
}
if(typeof module!=="undefined")module.exports={auditSaved};
