function buildR3Registration(callerText,coreText,donorText,pointInputs,I,B,gzipSource,pointBuilderSource){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sort=v=>Array.isArray(v)?v.map(sort):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])])):v;
const canonical=v=>JSON.stringify(sort(v))+"\n",same=(a,b)=>canonical(a)===canonical(b);
for(const [text,git] of [[callerText,"8353e6e02519ed20360930ea549d5424b5757c9e"],
 [coreText,"27a83e4f1de683f6315143cc554983ebfd31b722"],[donorText,"a55c69975db7ded262e44f5108c9a9bf193926ea"],
 [pointBuilderSource,"33a4cbc9446fa5e9edac873fff179294950a815d"],[gzipSource,"38b13cb405c5ef89e08c58ea056c236280edb3ea"]])
 need(I.pinText(text).git_blob===git,"whole final sources and bounded original point reader");
const cfg=JSON.parse(JSON.parse(donorText).stdin),old=JSON.parse(cfg.registration.content);
need(I.pinText(cfg.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca",
 "original accepted R1 registration is a donor only");
need(Array.isArray(pointInputs)&&pointInputs.length===2,"both actual original and expansion family input sets");
const families=["adaptive_vertex","simultaneous_dyadic16"],arms=["mean","implicit_cubic_q8over9"],
 prices=[["1","1"],["1","2"],["1","4"]],
 EXPANSION="ef31c76962e9fb60e2d1c752e510b5aaaefba32aaad3013d6107a529600dd6a0",
 makePoint=eval("("+pointBuilderSource+")"),pointResults=[],initial={},expansions={},bundles={};
for(let i=0;i<2;i++){
 const p=pointInputs[i];
 need(p&&same(Object.keys(p).sort(),["initialBase64","initialQualificationText","expansionBase64","expansionQualificationText","expansionInnerText"].sort()),
 "complete five-original point builder arguments");
 const q=makePoint(p.initialBase64,p.initialQualificationText,p.expansionBase64,p.expansionQualificationText,p.expansionInnerText,I,B,gzipSource);
 need(q.passed&&q.family===families[i],"actual paired cohort has the fixed family");
 pointResults.push(q);
 initial[q.family]={bytes:q.inputs.initial_gzip.bytes,sha256:q.inputs.initial_gzip.sha256,
 actual_receipt_sha256:q.inputs.initial_qualification.sha256};
 expansions[q.family]=q.expansion_source;bundles[q.family]=q.points_descriptor;
}
const sources=JSON.parse(JSON.stringify(old.sources));
sources.caller=I.pinText(callerText);sources.extra["r1_core.py"]=I.pinText(coreText);
const registration={"schema":"hepta.r3.value-anchored-repair-registration.v1","family_id":"R3_integer_anchored_audio_repair_v1",
        "task_kind":"restoration_epic16_known_damage_v1","allocation_families":families,
        "arms":arms,"price_grid":prices,"training_price":["1","1"],
        "initial_admitted_beta":["0","1"],"expansion_and_probe_beta":["1","64"],
        "trust_radius":["1","512"],"quality_guard_MSE":["1","1"],
        "trust_radius_scope":"F64 proposal only; final F32 is checked by original exact whole theta0 sphere",
        "coordinate_sweeps_maximum":64,"coordinate_bisections":48,"rows_removed":0,
        "update_subspace":{"shared_parameters":["head2_w","head2_b"],"rows":[4000,12000],
                          "words":136000,"all_other_parameter_bytes_frozen":true},
        "runtime":old.runtime,"torch_config_sha256":old.torch_config_sha256,"common_checkpoint_sha256":old.common_checkpoint_sha256,
        "expansion_checkpoint_sha256":EXPANSION,"origin_sha256":old.origin_sha256,
        "source_initializers":initial,"source_expansions":expansions,
        "paired_point_bundles":bundles,
        "sources":sources,
        "train_ids":old.train_ids,"fees":[["5","32"],["25","64"],["39","64"]],
        "limits":{"science_cpu_wall":[33,43],"publication_cpu_wall":[38,48],"CPU":[45,46],
                  "AS":[1073741824,1073741824],"FSIZE":[4194304,4194304],"NOFILE":[64,64],"CORE":[0,0],
                  "affinity":[0],"nice_minimum":15,"outer_H_memory_max":536870912,"child_wall_seconds":60,
                  "outer_H_wall_seconds":120},
        "input_caps":{"count":16,"total_bytes":8388608,"registration_bytes":8192,"request_bytes":4096,
                      "paired_point_wrapper_bytes":131072,"each_original_cohort_gzip_bytes":262144},
        "output_caps":{"total_bytes":7340032,"candidate_bytes":3308492,"cohort_bytes":262144,
                       "audit_bytes":2097152,"report_bytes":1048576},
        "scientific_budget":{"new_baseline_phases":0,"independent_training_probes":4,
             "counterfamily_pool_phases_maximum":4,"all_new_phases_maximum":8,
             "backwards_per_training_phase":40,"proxy_constraints_per_training_phase":24,
             "proxy_model_methods_per_training_phase":216,"proxy_codec_decodes_per_training_phase":24,
             "conditional_root_rounding_analyses_per_training_phase":16,
             "actual_positive_gate_methods_including_diagnostics":344,
             "actual_quality_calls_per_complete_forward":224,"new_encoder_calls":0,"new_encoder_VJP":0,
             "same_theta_beta_points_including_existing_initial_and_expansion_maximum":6,
             "family_reports_per_price_pool_including_existing_sources_maximum":12,
             "existing_source_runs_not_counted_as_new_executions":true},
        "acceptance":{"all_three_prices_original_quality_domain_and_control_gates":true,
             "all827123_original_theta0_ball":true,"selected_fine64_objective_strict_margin":["1","4294967296"],
             "selected_fine64_gross_quality_strict_margin":["0","1"],"actual_changed_integer_coordinates_required":true,
             "finite_dual_or_proxy_pass_is_not_acceptance":true,
             "HOLD_keeps_original_admitted_theta7_beta0_not_expansion":true},
        "claims":{"restoration_only":true,"first_generation_supported":false,"original_R1_and_R2_changed":false,
             "original_theta0_ball_preserved":true,"target_free_inference":true,"text_copied":true,
             "actual_all96_and_original_domain_gates":true,"strong_adaptive_vertex_same_theta_pool":true,
             "source_receipt_authentication_by_ROOT":true,"UNKNOWN_not_closed":true,"automatic_probe_replay":false,
             "EVAL_used_for_training_or_selection":false,"EVAL_actual_execution_in_this_registration":false,
             "future_locked_EVAL_and_full_media_cold_pending":true,"global_optimum_claimed":false,
             "physical_fractional_compute_claimed":false,"CPU_calibrated_prices_claimed":false,
             "finite_float_dual_gap_is_estimated":true,"integer_value_anchored_surrogate_not_actual_derivative":true,
             "terminal_Q32_values_and_fine64_masses_anchored_in_proxy":true,
             "full_both_objective_gradients_measured_at_same_point":true,
             "expansion_source_authenticity_external_not_proved_by_JSON_descriptor":true}};
need(same(initial,{
 adaptive_vertex:{bytes:13631,sha256:"4e6d5a98eed75dfa763a9466da114783e6c280eb347b44864cd13f26297e009b",
 actual_receipt_sha256:"cf8cea7951c308ed261f9f7eec3806d54f0e914012bd8501a1202f8db6887458"},
 simultaneous_dyadic16:{bytes:14821,sha256:"0be0ac9f97843dac6d25f7f6cf58a8061e1577a1d27ee010a85f4e4274d0e6b8",
 actual_receipt_sha256:"7fa2f372993d5f357d9cdc3625f3d5dd9a84df7ab87b7a6e6d16173dc55f127d"}}),
 "the two frozen original admitted comparator receipts");
const registration_text=canonical(registration),registration_pin=I.pinText(registration_text),requests=[];
need(registration_pin.bytes<=8192,"whole final finite registration bound");
for(let i=0;i<4;i++){
 const family=families[Math.floor(i/2)],arm=arms[i%2],r={
 schema:"hepta.r3.science-request.v1",family_id:registration.family_id,phase:"probe_train",allocation_family:family,
 task_kind:registration.task_kind,split:"train",runtime:registration.runtime,price_grid:prices,scale:["1","1"],arm,
 probe_id:i,current_sha256:EXPANSION,beta:["1","64"],baseline:initial[family],
 expansion_source:expansions[family],points:bundles[family],pool_origin:null,registration_sha256:registration_pin.sha256};
 const text=canonical(r);need(I.pinText(text).bytes<=4096,"complete fixed request cap");
 requests.push({probe_id:i,family,arm,scale:["1","1"],content:text,pin:I.pinText(text),
 points_pin:pointResults[Math.floor(i/2)].points_pin});
}
return{schema:"hepta.r3.registration-package.v1",registration_text,registration_pin,probe_requests:requests,
 paired_points:pointResults,existing_source_runs_not_counted_as_new_executions:true,
 old_registrations_changed:false,H_calls:0,native_executions:0,
 pool_requests:"Only after complete new candidate receipts; no future pins are filled.",
 source_receipt_scope:"ROOT authenticates the actual original execution and qualification records. This constructor binds their complete bytes and both original gzip point cohorts; expansion is never an accepted incumbent."};
}