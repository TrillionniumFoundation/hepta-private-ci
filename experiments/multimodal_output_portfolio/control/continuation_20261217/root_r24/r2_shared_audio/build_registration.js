function buildR2Registration(callerText,coreText,donorText,vertexReceiptText,simultaneousReceiptText,I){
"use strict";
const need=(x,m)=>{if(!x)throw Error(m);},sort=x=>Array.isArray(x)?x.map(sort):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sort(x[k])])):x,canonical=x=>JSON.stringify(sort(x))+"\n";
need(I.pinText(callerText).git_blob==="ce7992290f53bfea2b3d0e01306784b68de2a9ed"&&I.pinText(coreText).git_blob==="abb487def11865ce85d0bab604ab6531e1163ffd"&&I.pinText(donorText).git_blob==="a55c69975db7ded262e44f5108c9a9bf193926ea","whole unique R2 source and actual donor");
need(I.pinText(vertexReceiptText).git_blob==="f6369df72af75df37b546231dcde1adfcc1a4321"&&I.pinText(simultaneousReceiptText).git_blob==="77f39984ec94b6e13a96f557f85467ea1f2fc880","whole independently qualified source initializers");
const cfg=JSON.parse(JSON.parse(donorText).stdin),old=JSON.parse(cfg.registration.content),receipts=[JSON.parse(vertexReceiptText),JSON.parse(simultaneousReceiptText)];
need(I.pinText(cfg.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca","unchanged original R1 registration");
const families=["adaptive_vertex","simultaneous_dyadic16"],arms=["mean","implicit_cubic_q8over9"],prices=[["1","1"],["1","2"],["1","4"]],initial={};
for(let i=0;i<2;i++){
const a=receipts[i],text=i?simultaneousReceiptText:vertexReceiptText;
need(a.passed&&a.logical_eligible&&a.all_output_bytes_received_and_verified&&a.allocation_family===families[i]&&a.current.sha256===old.common_checkpoint_sha256&&a.prices.length===3&&a.prices.every(p=>p.eligible&&p.quality_passed===96&&p.domain_failure_count===0),"complete actual source baseline eligibility");
initial[families[i]]={bytes:a.cohort_gzip.bytes,sha256:a.cohort_gzip.sha256,actual_receipt_sha256:I.pinText(text).sha256};
}
const sources=JSON.parse(JSON.stringify(old.sources));sources.caller=I.pinText(callerText);sources.extra["r1_core.py"]=I.pinText(coreText);
const registration={schema:"hepta.r2.constrained-probe-registration.v1",family_id:"R2_shared_audio_constraint_probe_v1",task_kind:"restoration_epic16_known_damage_v1",
allocation_families:families,arms,price_grid:prices,initial_beta:["0","1"],probe_beta:["1","64"],trust_radius:["1","256"],dual_iterations_maximum:512,
update_subspace:{shared_parameters:["head2_w","head2_b"],rows:[4000,12000],words:136000,all_other_parameter_bytes_frozen:true},
runtime:old.runtime,torch_config_sha256:old.torch_config_sha256,common_checkpoint_sha256:old.common_checkpoint_sha256,origin_sha256:old.origin_sha256,
source_initializers:initial,sources,train_ids:old.train_ids,fees:old.fees,limits:old.limits,input_caps:old.input_caps,output_caps:old.output_caps,
scientific_budget:{new_baseline_phases:0,independent_training_probes:12,counterfamily_pool_phases_maximum:12,all_phases_maximum:24,
backwards_per_training_phase:32,proxy_constraints_per_training_phase:24,proxy_model_methods_per_training_phase:216,proxy_codec_decodes_per_training_phase:24,
conditional_root_rounding_analyses_per_training_phase:16,actual_positive_gate_methods_including_diagnostics:344,actual_quality_calls_per_complete_forward:224,
new_encoder_calls:0,new_encoder_VJP:0,same_theta_candidates_per_price_maximum:5,family_reports_per_price_pool_maximum:10},
acceptance:{all_three_prices_original_quality_domain_and_control_gates:true,all827123_original_theta0_ball:true,selected_fine64_objective_strict_margin:["1","4294967296"],
selected_fine64_gross_quality_strict_margin:["0","1"],actual_changed_integer_coordinates_required:true,finite_dual_or_proxy_pass_is_not_acceptance:true},
claims:{restoration_only:true,first_generation_supported:false,original_R1_registration_changed:false,original_theta0_ball_preserved:true,target_free_inference:true,text_copied:true,
actual_all96_and_original_domain_gates:true,strong_adaptive_vertex_same_theta_pool:true,source_receipt_authentication_by_ROOT:true,UNKNOWN_not_closed:true,
automatic_probe_replay:false,EVAL_used_for_training_or_selection:false,EVAL_actual_execution_in_this_registration:false,future_locked_EVAL_and_full_media_cold_pending:true,
global_optimum_claimed:false,physical_fractional_compute_claimed:false,CPU_calibrated_prices_claimed:false,finite_float_dual_gap_is_estimated:true,frozen_proxy_history_is_not_actual_new_history:true}};
const text=canonical(registration),pin=I.pinText(text),requests=[];
need(pin.bytes<=8192,"finite independent registration cap");
for(let i=0;i<12;i++){
const family=families[Math.floor(i/6)],scale=prices[Math.floor(i/2)%3],arm=arms[i%2],request={
schema:"hepta.r2.science-request.v1",family_id:registration.family_id,phase:"probe_train",allocation_family:family,task_kind:registration.task_kind,split:"train",
runtime:registration.runtime,price_grid:prices,scale,arm,probe_id:i,current_sha256:registration.common_checkpoint_sha256,beta:["0","1"],
baseline:initial[family],pool_origin:null,registration_sha256:pin.sha256},body=canonical(request);
need(I.pinText(body).bytes<=4096,"finite independent probe request");
requests.push({probe_id:i,family,scale,arm,content:body,pin:I.pinText(body),source_baseline:receipts[Math.floor(i/6)].cohort_gzip});
}
return{schema:"hepta.r2.registration-package.v1",registration_text:text,registration_pin:pin,probe_requests:requests,
original_R1_registration_changed:false,H_calls:0,native_executions:0,pool_requests:"Pending complete future actual source candidate receipts; no placeholder pins.",
scope:"Finite new study source registration. Original actual-receipt authentication remains ROOT external; zero new science."};
}