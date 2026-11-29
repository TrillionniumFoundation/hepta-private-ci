function auditLayaOriginalRecords(input, utf8, sha) {
  const {inner:i,checker:c,outer:o,reference:r,plan:p,small:fs,binaries:bs,core_pins:pins}=input;
  const checks=[];function req(v,n){if(!v)throw Error(n);checks.push(n);}
  function canonical(v){if(Array.isArray(v))return "["+v.map(canonical).join(",")+"]";if(v&&typeof v==="object")return "{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canonical(v[k])).join(",")+"}";return JSON.stringify(v);}
  const same=(a,b)=>canonical(a)===canonical(b);
  const get=n=>JSON.parse(fs[p.run_directory+"/"+n]);
  function checkPin(v){const s=fs[v.path];req(typeof s==="string","complete_text:"+v.path);req(utf8(s).length===v.bytes&&sha(s)===v.sha256,"text_sha_size:"+v.path);}
  req(i.passed===true&&o.passed===true&&c.passed===true,"three_original_pass_fields");
  req(i.automatic_retry===false&&o.automatic_retry===false&&r.automatic_retry===false,"no_automatic_retry");
  req(i.plan_sha256===o.plan.sha256&&i.plan_sha256===sha(input.plan_text),"full_plan_identity");
  req(i.source_commit===p.source_commit&&i.source_identity===p.source_identity,"frozen_source_identity");
  req(i.run_id===p.run_id&&o.run_id===p.run_id,"run_identity");
  req(same(i.budget,p.budget),"unchanged_budget");
  req(i.all_started_children_reaped===true&&i.all_original_inputs_unchanged===true&&same(i.file_census_errors,[]),"terminal_integrity_flags");
  req(same(i.children_reserved,["native","reference","checker"])&&same(i.children_started,i.children_reserved),"exact_three_children_order");
  req(i.production_eligible===false&&i.full_encoder_reimplementation===false&&i.new_quality_improvement_claim===false,"claim_boundaries");
  req(i.processes.length===3&&new Set(i.processes.map(x=>x.pid)).size===3,"unique_child_processes");
  const admission=get("ADMISSION.json"),claim=get("RUN_ONCE_CLAIM.json");
  req(same(admission.authenticated,i.admission)&&admission.plan_sha256===i.plan_sha256,"complete_admission_match");
  req(claim.plan_sha256===i.plan_sha256&&claim.retry_allowed===false&&same(claim.budget,p.budget)&&claim.runner_sha256===p.runner.sha256,"claim_frozen_binding");
  for(const role of ["runner","protocol","python","packet","native","reference","checker"]){
    const a=i.admission.find(x=>x.role===role),q=p[role];
    req(a&&a.path===q.path&&a.bytes===q.bytes&&a.sha256===q.sha256,"admitted_"+role);
  }
  const runtime=i.admission.filter(x=>x.role==="runtime_file");
  req(runtime.length===p.runtime_files.length,"all_runtime_file_count");
  for(const q of p.runtime_files){const a=runtime.find(x=>x.path===q.path);req(a&&a.sha256===q.sha256&&a.bytes===q.bytes&&a.link_count===1,"runtime_file:"+q.path);}
  req(o.returncode===0&&o.inner_reaped===true&&o.kill_reason===null&&o.unknown_inner_termination===false,"outer_terminal");
  req(o.runner.sha256===p.runner.sha256&&o.launcher.sha256===p.launcher.sha256&&o.inner_result.sha256===pins.inner.sha256&&o.inner_result.bytes===pins.inner.bytes,"outer_sources_and_result");
  req(o.complete_inner_process_boottime_seconds<=90&&o.complete_inner_process_monotonic_seconds<=90&&o.complete_inner_process_realtime_seconds<=90,"outer_complete_wall_budget");
  req(o.wait4_aggregate_cpu_system_seconds+o.wait4_aggregate_cpu_user_seconds<=65&&o.wait4_aggregate_maxrss_bytes<=2147483648,"inclusive_wait4_budget");
  req(o.inner_supervisor_self_cpu_system_seconds+o.inner_supervisor_self_cpu_user_seconds<=30&&o.inner_supervisor_self_peak_rss_bytes<=268435456,"inner_self_budget");
  checkPin(o.stdout);checkPin(o.stderr);
  let precedingRemaining=claim.original_window.remaining_seconds;
  for(const proc of i.processes){
    const role=proc.role,actual=get("PROCESS_"+role+".json"),start=get("START_"+role+".json"),charge=get("CHARGE_"+role+".json");
    req(same(proc,actual),"original_process_full_match:"+role);
    req(proc.returncode===0&&proc.reaped===true&&proc.kill_reason===null&&proc.unknown_child_termination===false,"child_terminal:"+role);
    req(same(proc.limits,p.limits[role]),"child_frozen_limits:"+role);
    req(proc.cpu_user_seconds+proc.cpu_system_seconds<=proc.limits.cpu_seconds&&proc.rusage_peak_rss_bytes<=proc.limits.rss_bytes&&proc.sampled_peak_rss_bytes<=proc.limits.rss_bytes,"child_cpu_rss_budget:"+role);
    req(["external_wall_seconds","external_boottime_seconds","external_realtime_seconds"].every(k=>proc[k]>=0&&proc[k]<=proc.limits.wall_seconds),"child_complete_wall:"+role);
    req(start.pid===proc.pid&&same(start.argv,proc.argv)&&same(start.ordinary_executable,proc.ordinary_executable),"start_process_exact:"+role);
    req(start.plan_sha256===i.plan_sha256&&proc.plan_sha256===i.plan_sha256&&charge.plan_sha256===i.plan_sha256,"child_plan_pins:"+role);
    req(charge.attempt===1&&charge.refundable===false&&charge.role===role,"charge_single_nonrefund:"+role);
    for(const w of [charge.original_window,start.original_window]){
      req(["boottime_origin","monotonic_origin","wall_origin"].every(k=>w[k]===claim.original_window[k]),"original_window:"+role);
      req(w.remaining_seconds>0&&w.remaining_seconds<=precedingRemaining,"remaining_window_monotone:"+role);precedingRemaining=w.remaining_seconds;
    }
    req(proc.parent_death_signal==="SIGKILL"&&proc.parent_pid_checked_before_and_after_prctl===o.inner_pid,"parent_death_binding:"+role);
    const exec=p[role==="native"?"native":"python"];
    req(proc.ordinary_executable.sha256===exec.sha256&&proc.ordinary_executable.bytes===exec.bytes&&proc.ordinary_executable.security_capability_absent===true&&proc.ordinary_executable.set_id_absent===true,"ordinary_exec:"+role);
    if(role==="checker")req(same(charge.logical_work_upper_reserved_before_launch,{neural_calls:0}),"checker_zero_neural_charge");
    else req(same(charge.logical_work_upper_reserved_before_launch,{cohort_phases:2,linear_calls:3072,row_suffixes:1024,scalar_products:11017216}),"science_charge:"+role);
    checkPin(proc.stdout);checkPin(proc.stderr);
  }
  req(same(i.native_outcome,JSON.parse(fs[p.run_directory+"/native.stdout.log"])),"native_stdout_complete_match");
  req(same(i.reference_counts,r.counts),"reference_counts_match");
  for(const q of [i.native_counts,r.counts]){
    req(q.cohort_attempts===2&&q.cohort_completed===2&&q.row_attempts===1024&&q.row_completed===1024&&q.linear_attempts===3072&&q.linear_completed===3072,"completed_scientific_counts");
    req(q.encoder_forwards===0&&q.gradient_steps===0&&q.label_decodes===0&&q.calibrator_fits===0,"zero_extra_science_counts");
  }
  req(i.native_counts.scalar_products===11017216&&r.counts.scalar_products_upper_charged===11017216,"scalar_products_charges");
  req(r.packet_sha256===p.packet.sha256&&r.source_sha256===p.reference.sha256&&r.python_sha256===p.python.sha256,"reference_source_binding");
  req(r.environment.torch===p.torch_version&&r.environment.device==="cpu"&&r.environment.dtype==="float32"&&r.environment.threads===2&&r.environment.interop_threads===1,"actual_reference_backend");
  req(r.environment.same_backend_as_original_cache_claimed===false,"backend_difference_preserved");
  const census=i.file_census_before_result;req(census.length===21,"census_exact_21");
  for(const q of census){
    const b=bs.find(x=>q.path.endsWith(x.implementation==="native"?"/NATIVE_OUTPUT.bin":"/TORCH_OUTPUT.bin"));
    if(b)req(q.bytes===b.bytes&&q.sha256===b.sha256&&b.full_git_bytes_verified===true&&b.numeric_f32_values_decoded_by_this_audit===0,"binary_census:"+b.implementation);
    else checkPin(q);
  }
  const gates={};
  for(const name of ["native_candidate_vs_reference","native_parent_vs_cache","native_parent_vs_reference","reference_parent_vs_cache"]){
    const g=c.four_predeclared_final_logit_gates[name];
    req(g.passed===true&&g.within_tolerance===true&&g.maximum_absolute_tolerance===1e-5&&g.error.max_absolute_error<=1e-5&&g.error.scalars===3584,"original_fixed_gate:"+name);
    req(g.argmax.passed===true&&g.argmax.rows===512&&g.argmax.matching_rows===512&&same(g.argmax.mismatch_rows,[]),"original_argmax_gate:"+name);
    gates[name]={max_absolute_error:g.error.max_absolute_error,scalars:g.error.scalars,tolerance:g.maximum_absolute_tolerance,argmax_matching_rows:g.argmax.matching_rows};
  }
  req(c.accounting.total_actual_scalar_error_comparisons===43008&&c.accounting.argmax_equality_pairs===2048&&c.accounting.output_records_compared===10,"numeric_accounting");
  req(c.counters.output_f32_values_decoded===71680&&c.counters.packet_sections_hash_verified===21&&c.counters.original_feature_chunks_hash_verified===16,"original_checker_payload_accounting");
  req(["encoder_forward_calls","gradient_steps","label_values_decoded","last_input_numeric_values_decoded","model_forward_calls","suffix_forward_calls","weight_mutations","calibrator_fits","base_or_adapter_numeric_values_decoded"].every(k=>c.counters[k]===0),"original_checker_zero_science");
  req(c.intermediate_stage_threshold===null,"no_new_intermediate_threshold");
  req(Object.keys(c.all_ten_stage_diagnostics).length===10,"all_intermediate_diagnostics_preserved");
  req(same(c.all_masked_rows,[])&&Object.values(c.mask_contract).every(v=>v.false_slots===0&&v.passed===true),"actual_no_false_masks_boundary");
  const vectors=Object.values(c.first_argmax_indices);
  req(vectors.length===5&&vectors.every(v=>Array.isArray(v)&&v.length===512&&same(v,vectors[0])),"all_original_argmax_vectors_equal_without_new_f32");
  for(const b of bs){
    req(b.bytes===143384&&same(b.header,[1,512,7,10])&&b.records.length===10,"fixed_output_layout:"+b.implementation);
    const rp=c[b.implementation==="native"?"native_record_sha256":"reference_record_sha256"];
    for(const v of b.records)req(v.bytes===14336&&rp[v.role]===v.sha256,"whole_record_hash:"+b.implementation+"/"+v.role);
  }
  return {schema:"hepta.laya.scorer3.independent-original-record-audit.v1",status:"PASS_ORIGINAL_RECORD_CUSTODY_AND_FROZEN_GATE_AUDIT",passed:true,
    run_id:p.run_id,source_commit:p.source_commit,plan_sha256:i.plan_sha256,checks_passed:checks.length,checks,
    numerical_evidence_scope:"The one pre-reviewed checker child performed the original floating-point comparisons. This audit checks original complete receipts, hashes, byte layout, record digests and reported frozen gates; it performs no second numeric checker, F32-error recomputation or forward.",
    original_fixed_gates:gates,original_checker_accounting:c.accounting,
    intermediate_diagnostic_maxima:Object.fromEntries(Object.entries(c.all_ten_stage_diagnostics).map(([k,v])=>[k,v.max_absolute_error])),
    byte_audit:bs,
    actual_work:{scientific_children:2,checker_children:1,cohort_phases:4,row_suffixes:2048,linear_calls:6144,scalar_products_upper:22034432,encoder_forwards:0,gradient_steps:0,label_decodes:0,parameter_writes:0},
    terminal_costs:{complete_inner_wall_seconds:o.complete_inner_process_monotonic_seconds,inclusive_wait4_cpu_seconds:o.wait4_aggregate_cpu_user_seconds+o.wait4_aggregate_cpu_system_seconds,inclusive_wait4_maxrss_bytes:o.wait4_aggregate_maxrss_bytes,child_processes:i.processes.map(v=>({role:v.role,external_wall_seconds:v.external_wall_seconds,cpu_seconds:v.cpu_user_seconds+v.cpu_system_seconds,rss_bytes:v.rusage_peak_rss_bytes,returncode:v.returncode,reaped:v.reaped})),inclusive_costs_not_added_to_children_again:true},
    boundaries:{intermediate_error_threshold:null,actual_false_mask_slots:0,actual_all_masked_rows:0,false_mask_and_all_masked_actual_coverage_claimed:false,all_five_original_argmax_vectors_equal:true,quality_improvement_claimed:false,new_blind_test:false,full_encoder_reimplementation:false,same_backend_as_historical_cache:false,production_eligible:false,global_ndu_optimality_verified:false},
    work_by_this_audit:{new_model_forwards:0,new_suffix_forwards:0,new_numeric_checker_invocations:0,new_control_runs:0,new_float32_values_decoded:0,new_label_reads:0},
    original_small_file_pins:Object.entries(fs).map(([path,text])=>({path,bytes:utf8(text).length,sha256:sha(text)})),
    original_core_pins:pins};
}
