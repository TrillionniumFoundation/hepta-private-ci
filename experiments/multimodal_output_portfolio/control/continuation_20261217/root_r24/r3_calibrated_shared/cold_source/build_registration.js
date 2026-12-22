function buildR3ColdRegistration(callerText,studyRegistrationText,I){
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const sp=I.pinText(studyRegistrationText),s=JSON.parse(studyRegistrationText);
need(sp.git_blob==="2f4de0b0678e831e2f89944071cbaca75b8d1e04","whole fixed R3 study registration");
need(I.pinText(callerText).git_blob==="f72ccc671dec5c62539a1a315f88d722481c5e38","whole reviewed cold caller");
const r={schema:"hepta.r3.cold-qualification-registration.v1",family_id:"R3_cold_forward_qualification_v1",
 original_study_registration:sp,warm_source_scope:{core:"27a83e4f1de683f6315143cc554983ebfd31b722",caller:"8353e6e02519ed20360930ea549d5424b5757c9e",outer:"b6abc546b56bf175ea0943ebd0798bbea1f9aac0",registration:sp.git_blob},
 qualification_caller:I.pinText(callerText),loader:s.sources.loader,extra_sources:s.sources.extra,
 original_science_sources:s.sources.original_science,runtime:s.runtime,torch_config_sha256:s.torch_config_sha256,
 allocation_families:s.allocation_families,warm_phase_order:["probe_train","pool_train"],probe_ids:[0,1,2,3],
 origin_family_rule:"probe_id//2; pool target family is the opposite",beta:["1","64"],train_ids:s.train_ids,price_grid:s.price_grid,
 budget:{maximum_cold_jobs:8,contexts:8,physical_leaves:56,payload_instances:224,production_model_methods:248,vertex_diagnostic_model_methods:96,all_model_methods:344,actual_quality_calls:224,input_validation_codec_decodes:64,new_encoder_calls:0,new_encoder_VJP_calls:0,new_gradients:0,new_updates:0},
 resources:{science_CPU_wall:[33,43],publication_CPU_wall:[38,48],child_CPU:[45,46],child_wall:60,child_AS:1073741824,child_FSIZE:4194304,child_NOFILE:64,child_CORE:0,affinity:[0],nice_minimum:15,additional_H_memory:536870912,additional_H_CPU_percent:100,outer_H_wall:120},
 inputs:{max_files:16,max_file_bytes:4194304,max_total_bytes:8388608,maximum_declared_worst_case_bytes:8273965,warm_receipt_cap:1048576,cohort_cap:262144,audit_cap:2097152,request_cap:16384,origin_reloaded:false,sphere_scope:"Whole identical candidate and unchanged post-forward bytes preserve the original qualified exact sphere; no new origin read or sphere recomputation."},
 media:{magic_hex:Array.from(I.utf8("HEPTAR3COLDv1\0\0\0"),v=>v.toString(16).padStart(2,"0")).join(""),record_header:"<BBHI",contexts_per_shard:4,shards:2,maximum_shard_bytes:3642468,maximum_media_bytes:7284936,result_cap:32768,maximum_total_outputs_bytes:7317704,original_output_cap:7340032,keep_all_payload_instances:true},
 scope:{qualification_only:true,original_study_changed:false,warm_raw_media_available:false,whole_warm_receipt_authenticated_by_ROOT:true,actual_media_vs_all_warm_descriptors_required:true,independent_media_decode_and_math_after_native_required:true,targets_only_for_scoring:true,foundation_encoder_VJP_claimed:false,global_optimum_claimed:false,silent_retry:false}};
const stable=x=>Array.isArray(x)?"["+x.map(stable).join(",")+"]":x!==null&&typeof x==="object"?"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}":JSON.stringify(x);
const text=stable(r)+"\n";need(I.pinText(text).bytes<=8192,"bounded separate registration");
return{registration:r,text,pin:I.pinText(text)};
}