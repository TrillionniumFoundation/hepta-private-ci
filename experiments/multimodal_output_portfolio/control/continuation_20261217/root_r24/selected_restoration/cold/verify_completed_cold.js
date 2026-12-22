function verifyJ2ColdCompleted(input,I,sources){
"use strict";
const required={warm:"6637440c06470b4b1d733874f7710835e1b2c82a",math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f",gzip:"12e222b5b90ed8907c64b1f09ef0d65212f96904",adapter:"aaf813a7d9b1ec985d93a74096bfc5412e8969cb",codec:"a32dc71ad69281bf498c947013541253c5dc2da1",media:"7a0a736fd663de215cc1d3d0163e5cab044bd6a7",builder:"03889e46e682e75147d90e5727e82be9cc558ee9"};
for(const [k,p] of Object.entries(required))if(typeof sources[k]!=="string"||I.pinText(sources[k]).git_blob!==p)throw Error("whole fixed qualification component "+k);
const J=eval("("+sources.adapter+")")(I,sources.math),E=J.E,{need,same,digest}=E;
const warmCheck=eval("("+sources.warm+")")(input.warm,I,sources.math,sources.gzip,sources.adapter);
const warmReceipt=JSON.parse(input.warmReceipt);
need(same(warmCheck,warmReceipt),"complete independent warm replay precedes cold admission");
const request=JSON.parse(input.request),cfg=JSON.parse(request.stdin),route=cfg.route;
const built=eval("("+sources.builder+")")({originalNativeRequest:input.warm.request,warmReceipt:input.warmReceipt,
 caller:cfg.caller.content,outer:request.args[3],registration:cfg.registration.content},I);
need(input.request===built.nativeRequestText,"whole exact one-route qualification request generated from actual warm receipt");
const q=JSON.parse(cfg.files.find(x=>x.name==="COLD_REQUEST.json").content),registration=JSON.parse(cfg.registration.content);
need(q.route===warmCheck.route&&q.warm.native_job===warmCheck.native_job&&
 same(q.warm.receipt,I.pinText(input.warmReceipt))&&same(q.warm.cohort,warmCheck.cohort_gzip)&&
 same(q.warm.audit,warmCheck.audit_gzip),"same complete qualified original record and unchanged route");
const decode=eval("("+sources.gzip+")"),warmCohortDecoded=decode(input.warm.outputs["work/J2_COHORT.json.gz"].base64,4194304,I),
 warmAuditDecoded=decode(input.warm.outputs["work/J2_AUDIT.json.gz"].base64,16777216,I),unbase64=warmCohortDecoded.unbase64;
function ascii(a){need(a.every(x=>x<128),"canonical complete ASCII scientific JSON");let s="";for(let i=0;i<a.length;i+=8192)s+=String.fromCharCode(...a.subarray(i,i+8192));return s;}
function binary64(text,cap){
 need(typeof text==="string"&&text.length%4===0&&text.length<=4*Math.ceil(cap/3),"whole bounded canonical binary base64");
 const chunks=[];let length=0;for(let at=0;at<text.length;at+=65536){
  const part=text.slice(at,at+65536);if(at+65536<text.length)need(!part.includes("="),"only final whole base64 padding");
  const raw=unbase64(part,cap);length+=raw.length;need(length<=cap,"whole binary size cap");chunks.push(raw);
 }
 const out=new Uint8Array(length);let at=0;for(const raw of chunks){out.set(raw,at);at+=raw.length;}return out;
}
function pinBytes(a){const h=I.utf8("blob "+a.length+"\0"),b=new Uint8Array(h.length+a.length);b.set(h);b.set(a,h.length);return{bytes:a.length,sha256:I.sha256(a),git_blob:I.sha1(b)};}
const p3=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const actual={},paths=["J2_COLD_CHILD.stdout","J2_COLD_CHILD.stderr","work/hepta-input-attestation.json",
 "work/hepta-process-resources.json","work/J2_COLD_MEDIA_0.bin","work/J2_COLD_MEDIA_1.bin","work/J2_COLD_RESULT.json"];
for(const [path,row] of Object.entries(input.outputs)){
 need(row&&typeof row==="object"&&(Object.keys(row).join()==="text"||Object.keys(row).join()==="base64"),"one whole raw output representation");
 actual[path]="text" in row?I.utf8(row.text):binary64(row.base64,4194304);
}
const status=JSON.parse(input.status),ho=JSON.parse(input.houtput),launch=JSON.parse(input.launch),
 outer=JSON.parse(input.outer),manifest=JSON.parse(input.manifest);
need(same(Object.keys(actual).sort(),paths.slice().sort())&&same(manifest.files.map(x=>x.path).sort(),paths.slice().sort()),"all seven complete original cold outputs, no partial substituted");
const artifactPins={};
for(const row of manifest.files){const p=pinBytes(actual[row.path]);need(same(p,p3(row)),"complete cold original bytes "+row.path);artifactPins[row.path]=p;}
need(artifactPins["work/J2_COLD_MEDIA_0.bin"].bytes<=3642468&&artifactPins["work/J2_COLD_MEDIA_1.bin"].bytes<=3642468&&
 artifactPins["work/J2_COLD_RESULT.json"].bytes<=32768&&
 ["work/J2_COLD_MEDIA_0.bin","work/J2_COLD_MEDIA_1.bin","work/J2_COLD_RESULT.json"].reduce((n,k)=>n+artifactPins[k].bytes,0)<=7317704&&
 manifest.files.reduce((n,x)=>n+x.bytes,0)<=16777216,"unchanged individual and complete aggregate output caps");
const text=path=>ascii(actual[path]),inner=JSON.parse(text("work/J2_COLD_RESULT.json")),
 resources=JSON.parse(text("work/hepta-process-resources.json")),attestation=JSON.parse(text("work/hepta-input-attestation.json"));
need(status.state==="succeeded"&&status.exit_code===0&&status.output_complete&&status.output_durable&&status.terminal_publication_confirmed&&
 !status.timed_out&&!status.cancelled&&!status.automatic_retry&&ho.job_id===status.job_id,"actual unambiguous complete native cold terminal");
for(const channel of ["stdout","stderr"]){
 const v=ho[channel],raw=I.utf8(v.text);
 need(v.offset===0&&v.eof&&v.next_offset===v.size&&v.size===raw.length&&v.bytes_hex===Array.from(raw,x=>x.toString(16).padStart(2,"0")).join(""),"whole H cold channel");
 need(status.log_synced[channel]&&!status.log_truncated[channel]&&status.log_errors[channel]===null&&
  status.log_bytes[channel].seen===status.log_bytes[channel].stored&&status.log_bytes[channel].stored===raw.length,"complete synchronized H cold log");
}
need(ho.stdout.text.trim().split("\n").length===1,"one complete final native publication");
const hf=JSON.parse(ho.stdout.text);
need(hf.schema==="hepta-j2-cold-rog-run-v1"&&hf.status==="J2_COLD_FORWARD_COMPLETE"&&hf.exit_code===0&&hf.science_completed&&
 hf.qualification_execution_completed&&hf.transport_complete&&hf.whole_output_readback&&same(p3(hf.result),I.pinText(input.outer))&&
 same(p3(hf.manifest),I.pinText(input.manifest))&&hf.independent_full_media_decode_pending&&!hf.full_cold_qualification_claimed,
 "actual complete qualification publication with independent decode pending");
need(manifest.schema==="hepta-j2-cold-rog-output-manifest-v1"&&same(p3(manifest.result),I.pinText(input.outer))&&
 manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.transport_complete&&manifest.route===route&&
 manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce&&manifest.independent_full_media_decode_pending,
 "same whole complete cold output manifest");
need(outer.schema==="hepta-j2-cold-rog-run-v1"&&outer.route===route&&outer.science_completed&&
 outer.qualification_execution_completed&&outer.transport_complete&&outer.status==="J2_COLD_FORWARD_COMPLETE"&&
 outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&
 outer.retained_output_errors.length===0&&outer.science_entry_attempts===1&&outer.commands.length===1,
 "one complete cold scientific child and full original input postimages");
need(same(outer.retained_output_files,manifest.files)&&outer.retry_performed===false&&outer.local_only&&
 outer.provider==="local_heptaruntime"&&outer.host==="rog"&&outer.qualification_only&&!outer.original_J2_study_changed,
 "separate actual local qualification provenance without retry or study replacement");
const command=outer.commands[0];
need(command.returncode===0&&command.reaped&&!command.timed_out&&!command.output_limit_exceeded&&command.issue===null&&
 command.timeout_seconds===60&&command.label==="J2_COLD_CHILD"&&command.cwd===cfg.root+"/work"&&
 same(command.argv,[cfg.python.requested,"-I","-B",cfg.root+"/source/ROG_CHILD.py",cfg.root+"/source/J1_CALLER.py"]),
 "one original isolated interpreter/bootstrap/cold caller chain");
need(same(p3(command.stdout),artifactPins["J2_COLD_CHILD.stdout"])&&same(p3(command.stderr),artifactPins["J2_COLD_CHILD.stderr"]),"whole actual cold child channels");
const final=JSON.parse(text("J2_COLD_CHILD.stdout").trim());
need(text("J2_COLD_CHILD.stdout").trim().split("\n").length===1&&final.schema==="hepta.j2.cold-forward.v1"&&
 final.exit_code===0&&final.qualification_execution_completed&&final.status==="COLD_FORWARD_COMPLETE"&&final.all_whole_readback&&
 final.independent_full_media_decode_pending&&same(final,outer.final_caller_message),"complete original child report");
need(final.artifacts.length===3&&same(final.artifacts.map(x=>x.name).sort(),["J2_COLD_MEDIA_0.bin","J2_COLD_MEDIA_1.bin","J2_COLD_RESULT.json"].sort())&&
 final.artifacts.every(x=>x.whole_readback&&x.bytes===artifactPins["work/"+x.name].bytes&&x.sha256===artifactPins["work/"+x.name].sha256),
 "whole exact three retained scientific outputs");
need(same(final.result,final.artifacts.find(x=>x.name==="J2_COLD_RESULT.json"))&&
 same(inner.artifacts,final.artifacts.filter(x=>x.name!=="J2_COLD_RESULT.json")),"same nested complete cold artifact announcements");
need(inner.schema===final.schema&&inner.exit_code===0&&inner.qualification_execution_completed&&inner.status==="COLD_FORWARD_COMPLETE"&&
 inner.route===route&&inner.family_id===q.family_id&&inner.qualification_registration_sha256===I.pinText(cfg.registration.content).sha256&&
 inner.original_study_registration_sha256===I.pinText(cfg.files.find(x=>x.name==="J2_REGISTRATION.json").content).sha256&&
 inner.original_native_request_git===warmCheck.request.git_blob&&inner.warm_native_job===warmCheck.native_job&&same(inner.context_ids,E.IDS),
 "same actual complete original scientific identity under separate qualification");

need(same(inner.warm_receipt,I.pinText(input.warmReceipt))&&same(inner.warm_cohort,warmCheck.cohort_gzip)&&
 same(inner.warm_audit,warmCheck.audit_gzip)&&inner.input_postimages_whole_equal&&
 inner.protocol_attestation_and_resources_untouched&&inner.all_listed_artifacts_whole_readback&&
 inner.all_actual_generated_media_raw_bytes_retained&&inner.independent_full_media_decode_pending&&
 !inner.full_cold_qualification_claimed&&!inner.historical_warm_raw_bytes_available&&!inner.original_study_sources_changed,
 "whole actual cold evidence and honest historical-byte/independent-decoding boundary");
need(Number.isFinite(inner.actual_cpu_seconds)&&inner.actual_cpu_seconds>=0&&inner.actual_cpu_seconds<=38&&
 Number.isFinite(inner.actual_wall_seconds)&&inner.actual_wall_seconds>=0&&inner.actual_wall_seconds<=48,
 "unchanged complete scientific/publication bounds");
const profile={wall_seconds:60,CPU:[45,46],AS:[1073741824,1073741824],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0],affinity_count:1,nice_minimum:15};
need(same(resources.profile_requested,profile)&&same(resources.limits_observed,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>[k,profile[k]])))&&
 same(resources.identity,outer.identity)&&same(attestation.identity,outer.identity)&&same(resources,outer.observed_resources)&&
 same(inner.actual_process_limits,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>["RLIMIT_"+k,profile[k]]))),
 "same actual exact process limits and provenance");
need(resources.pid===command.pid&&resources.pgid===command.pid&&Number.isInteger(resources.ppid)&&resources.ppid>0&&
 same(resources.affinity_cpus,[0])&&resources.nice>=15,"sole actual reaped scientific leader and fixed affinity");
need(inner.runtime.python===cfg.runtime.python&&inner.runtime.torch===cfg.runtime.torch&&inner.runtime.device==="cpu"&&
 inner.runtime.single_thread===true&&same(inner.runtime.actual_affinity_cpus,[0])&&
 inner.runtime.torch_config_sha256==="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc",
 "same actual warm/cold qualified single-thread backend");
need(same(outer.interpreter_before,outer.interpreter_after)&&Object.entries(cfg.python).every(([k,v])=>outer.interpreter_before[k]===v)&&
 resources.python_executable_requested===cfg.python.requested&&resources.python_executable_resolved===cfg.python.resolved&&
 resources.python_executable_sha256===cfg.python.sha256&&resources.python===cfg.runtime.python,"whole exact interpreter unchanged");
const threads=["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"];
need(same(resources.thread_environment,Object.fromEntries(threads.map(k=>[k,"1"])))&&resources.schema==="hepta-rog-private-process-resource-v1"&&
 resources.provider==="local_heptaruntime"&&resources.host==="rog"&&!resources.cloud_session_claimed&&
 same(resources.outer_cgroup_additional,outer.outer_limits_before),"actual inherited local process-resource origin");
for(const host of [outer.outer_limits_before,outer.outer_limits_after]){
 need(host.read_only&&host.requested_memory_bytes===536870912&&host.requested_cpu_quota_percent===100&&
  host.values["memory.max"]==="536870912"&&host.values["cpu.max"]==="100000 100000"&&
  host.directory.endsWith("hepta-runtime-job-"+status.job_id+".service"),"actual additional512MiB/oneCPU H limits");
}
need(outer.outer_limits_before.directory===outer.outer_limits_after.directory&&
 ["cpu.max","memory.max","memory.swap.max"].every(k=>outer.outer_limits_before.values[k]===outer.outer_limits_after.values[k]),"unchanged additional host resource bounds");
need(launch.audit_recorded&&launch.reused===false&&launch.job.id===status.job_id&&launch.job.id!==warmCheck.native_job&&
 launch.job.idempotency_key===request.idempotency_key&&launch.job.executable===request.executable&&
 launch.job.cwd===request.cwd&&same(launch.job.args,request.args)&&same(launch.job.env_keys.slice().sort(),Object.keys(request.env).sort()),
 "original unique cold launch bound to full request; no reused original warm invocation");
need(same(outer.envelope,I.pinText(request.stdin))&&outer.identity.outer_source_sha256===I.pinText(request.args[3]).sha256&&
 outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce&&
 outer.identity.registration_sha256===I.pinText(cfg.registration.content).sha256,
 "whole qualification envelope and independent registration identity");
const declared=JSON.parse(cfg.declaration.content),expectedInputs=cfg.files.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256})).sort((a,b)=>a.name.localeCompare(b.name));
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),expectedInputs)&&
 same(attestation.files,declared.files)&&attestation.whole_files_verified===16&&
 attestation.whole_bytes_verified===declared.total_bytes&&attestation.before_science&&attestation.is_private&&
 !attestation.cloud_session_claimed&&attestation.provider==="local_heptaruntime"&&attestation.host==="rog",
 "whole actual sixteen-file complete input attestation");
need(same(attestation.manifest,I.pinText(cfg.declaration.content))&&
 attestation.identity.manifest_sha256===I.pinText(cfg.declaration.content).sha256&&
 resources.identity.code_sha256===I.pinText(cfg.caller.content).sha256&&
 same(inner.caller_source,I.pinText(cfg.caller.content))&&
 same(inner.original_caller_source,I.pinText(cfg.files.find(x=>x.name==="J2_ORIGINAL_CALLER.py").content)),
 "same whole qualification and unchanged original caller bodies");
const saved=new Map(outer.staged_whole_preimages.map(x=>[x.path,x]));
need(saved.size===26&&outer.staged_postimage_count===26,"all26 staged private/source/protocol files fully re-read");
for(const row of cfg.files){
 const p=saved.get("inputs/"+row.name);need(p&&p.bytes===row.bytes&&p.sha256===row.sha256,"whole actual staged input postimage "+row.name);
 if("content" in row)need(same(p3(p),I.pinText(row.content)),"whole inline source/evidence Git identity");
}
const sourceBodies={"source/J1_CALLER.py":cfg.caller.content,"source/ROG_CHILD.py":cfg.bootstrap.content,
 "source/ROG_OUTER.py":request.args[3],"source/FAMILY_REGISTRATION.json":cfg.registration.content,
 "source/PRIVATE_INPUTS.json":cfg.declaration.content,"source/BACKEND_RECEIPT.json":cfg.backend_receipt.content,"source/ENVELOPE.json":request.stdin};
for(const [path,value] of Object.entries(sourceBodies))need(saved.has(path)&&same(p3(saved.get(path)),I.pinText(value)),"complete executed source postimage "+path);
need(saved.get("source/BASE_TRANSPORT.py")?.git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027"&&
 same(p3(saved.get("work/hepta-input-attestation.json")),artifactPins["work/hepta-input-attestation.json"]),
 "same actual accepted bounded capture library and protocol attestation");
function sorted(x){return Array.isArray(x)?x.map(sorted):x!==null&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sorted(x[k])])):x;}
const childLaunch={schema:"hepta-j1-rog-child-launch-v1",identity:outer.identity,profile,runtime:cfg.runtime,
 work:cfg.root+"/work",input_root:cfg.root+"/inputs",caller:{path:cfg.root+"/source/J1_CALLER.py",...I.pinText(cfg.caller.content)},
 attestation:artifactPins["work/hepta-input-attestation.json"],interpreter:cfg.python,outer_cgroup:outer.outer_limits_before,
 outer_pid:resources.ppid,affinity_cpus:[0],thread_env:threads};
const childLaunchPin=I.pinText(JSON.stringify(sorted(childLaunch),null,2)+"\n");
need(same(p3(saved.get("source/CHILD_LAUNCH.json")),childLaunchPin)&&resources.launch_contract_sha256===childLaunchPin.sha256,
 "entire actual private launch contract reconstructed independently");
const nativeInputs=cfg.files.filter(x=>"source_path" in x);
need(nativeInputs.length===4&&outer.original_source_inputs.length===5&&
 outer.original_source_inputs[0].git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027",
 "accepted transport plus current/bank/two actual warm artifact source originals");
for(const row of nativeInputs){
 const p=outer.original_source_inputs.find(x=>x.path===row.source_path);
 need(p&&p.bytes===row.bytes&&p.sha256===row.sha256,"complete native original source whole postimage");
}
need(outer.input_count===16&&outer.input_bytes===declared.total_bytes&&
 outer.qualification_registration_sha256===I.pinText(cfg.registration.content).sha256&&
 outer.original_J2_study_changed===false,"separate bounded qualification leaves original study intact");
const per=J.counts(route),total=Object.fromEntries(Object.entries(per).map(([k,v])=>[k,8*v])),attempts=inner.actual_method_attempt_counters;
need(same(inner.completed_actual_calls_with_zero_keys,total)&&same(Object.keys(attempts).sort(),["actual","proxy"])&&
 same(attempts.proxy,{})&&Object.keys(attempts.actual).every(k=>k in total)&&Object.entries(total).every(([k,v])=>(attempts.actual[k]??0)===v),
 "complete actual cold calls with original absent-zero normalization");
const methods=["initial","policy","pre_flow","post_flow","head"].reduce((n,k)=>n+total[k],0);
need(inner.completed_model_methods===methods&&outer.completed_model_methods===methods&&
 same(outer.actual_method_attempt_counters,attempts)&&same(outer.completed_actual_calls_with_zero_keys,total)&&
 inner.input_validation_codec_decodes===64&&["new_encoder_calls","new_encoder_VJP_calls","new_gradient_calls","new_parameter_updates","training_runs"].every(k=>inner[k]===0),
 "same fixed forward qualification budget; no training, new encoder or gradient");
need(same(inner.current_checkpoint,warmCheck.current)&&same(inner.post_forward_checkpoint,warmCheck.current)&&
 inner.model_parameters_whole_unchanged&&inner.original_sphere_transferred_by_exact_checkpoint_identity&&
 warmCheck.whole_original_sphere.inside&&outer.model_parameters_whole_unchanged,
 "exact same entire current shared checkpoint preserves prior independently checked original sphere");
const cohortText=ascii(warmCohortDecoded.raw),auditText=ascii(warmAuditDecoded.raw),
 cohort=JSON.parse(cohortText),audit=JSON.parse(auditText);
need(inner.contexts.length===8&&same(inner.context_ids,cohort.context_ids)&&same(inner.warm_cohort,warmCheck.cohort_gzip)&&
 same(inner.warm_audit,warmCheck.audit_gzip)&&same(inner.warm_receipt,I.pinText(input.warmReceipt)),
 "all complete actual warm references used by this cold invocation");
for(let ci=0;ci<8;ci++){
 const r=inner.contexts[ci],tr=audit.contexts[ci];
 need(r.context===ci&&r.video_id===E.IDS[ci]&&r.payload_count===per.decode&&same(r.actual_counts,per)&&
 r.warm_audit_sha256===digest(tr)&&r.complete_native_audit_equal===(r.actual_audit_sha256===digest(tr)),
 "whole actual native audit comparison and same complete context budget");
 if(r.complete_native_audit_equal)need(r.controls_distinct===cohort.items[ci].controls_distinct,"same actual control transition distinctions");
}
const expectedFamily=audit.price_family.map(x=>({scale:x.scale,assessment_sha256:digest(x.assessment),eligible:x.assessment.eligible}));
need(inner.actual_three_price_assessments.length===3&&same(inner.actual_three_price_assessments.map(x=>x.scale),E.SCALES)&&
 inner.all_three_price_assessments_equal===same(inner.actual_three_price_assessments,expectedFamily)&&
 inner.complete_cohort_equal===(inner.actual_cohort_sha256===I.sha256(warmCohortDecoded.raw)),
 "exact whole three-price assessment/cohort comparison booleans");
const nativeMatch=inner.model_parameters_whole_unchanged&&inner.complete_cohort_equal&&inner.all_three_price_assessments_equal&&
 inner.contexts.every(x=>x.complete_native_audit_equal);
need(inner.native_warm_match===nativeMatch&&final.native_warm_match===nativeMatch&&outer.native_warm_match===nativeMatch&&hf.native_warm_match===nativeMatch,
 "truthful native equivalence, including a completed negative result");
need(inner.original_warm_logical_eligible===warmCheck.logical_eligible&&outer.original_warm_logical_eligible===warmCheck.logical_eligible,
 "original route logical eligibility not assumed to be true");
need(inner.media_format.magic_hex==="48455054414a32434f4c447631000000"&&inner.media_format.record_header==="<BBHI"&&
 inner.media_format.shards===2&&inner.media_format.all_payload_instances===8*per.decode&&inner.media_format.maximum_each_bytes===3642468,
 "same complete full-media framing and actual record count");
const media=eval("("+sources.media+")")({route,audit,bundle:cohort,contexts:inner.contexts,
 shards:[actual["work/J2_COLD_MEDIA_0.bin"],actual["work/J2_COLD_MEDIA_1.bin"]],bankBase64:input.bankBase64},I,sources.gzip,sources.codec);
need(same(media.report.media_shards,outer.media_shards)&&
 outer.all_warm_media_descriptors_equal===media.report.all_cold_bytes_match_historical_warm_descriptors,
 "independent literal byte records match all outer shard accounting and descriptor comparisons");
need(cfg.files.find(x=>x.name==="BANK_ORIGINALS.tar.gz").sha256===media.report.bank_gzip.sha256&&
 cfg.files.find(x=>x.name==="BANK_ORIGINALS.tar.gz").bytes===media.report.bank_gzip.bytes,
 "independently decoded complete original archive matches actual native input");
let coldFamily=null,coldPrices=null,paired=null,allColdMathRecomputed=false;
if(nativeMatch&&media.report.all_media_quality_history_equal){
 need(same(inner.public_grouping,media.report.public_grouping)&&same(cohort.public_grouping,media.report.public_grouping)&&
  inner.cold_actual_logical_eligible===warmCheck.logical_eligible&&outer.cold_actual_logical_eligible===warmCheck.logical_eligible,
  "same true public partition and preserved original scientific gate, including negative eligibility");
 const trees=J.compact(media.items,route),auditValidation=J.verifyAudit(trees,audit,JSON.parse(input.warm.rawRoots),route);
 need(same(auditValidation.grouping,media.report.public_grouping),"literal media partition also matches complete exact native-law replay");
 coldFamily=[];coldPrices=[];
 for(let n=0;n<3;n++){
  const assessment=J.assess(trees,E.SCALES[n]),entry={scale:E.SCALES[n],assessment};
  need(same(entry,audit.price_family[n])&&digest(assessment)===inner.actual_three_price_assessments[n].assessment_sha256,
   "fresh independently decoded cold quality yields the whole same mean/NDU result at each price");
  coldFamily.push(entry);
  coldPrices.push({scale:E.SCALES[n],assessment_sha256:digest(assessment),eligible:assessment.eligible,
   domain_failure_count:assessment.domain_failures.length,quality_passed:Object.values(assessment.laws).reduce((n,v)=>n+v.quality.filter(x=>x.passed).length,0),
   controls_distinct:assessment.all_control_states_distinct_at_every_node,
   laws:Object.fromEntries(E.L.map(law=>[law,{mean:assessment.laws[law].profiles.mean.interval??null,
    NDU:assessment.laws[law].profiles.implicit_cubic_q8over9.interval??null}])),exact_work:assessment.exact_work});
 }
 paired=J.paired(coldFamily,audit.reference_price_family);
 need(same(paired,audit.paired_comparison),"complete fresh-decoded cold paired comparison against independently replayed original all-four baseline");
 allColdMathRecomputed=true;
}
const qualified=nativeMatch&&media.report.all_media_quality_history_equal&&allColdMathRecomputed;
const reasons=[];
if(!nativeMatch)reasons.push("ACTUAL_NATIVE_AUDIT_COHORT_OR_CHECKPOINT_DIFFERENCE");
if(!media.report.all_cold_bytes_match_historical_warm_descriptors)reasons.push("ACTUAL_MEDIA_WARM_DESCRIPTOR_DIFFERENCE");
if(!media.report.all_exact_leaf_quality_rows_match_warm)reasons.push("ACTUAL_DECODED_QUALITY_DIFFERENCE");
if(!media.report.all_literal_public_histories_match_warm)reasons.push("ACTUAL_PUBLIC_HISTORY_DIFFERENCE");
if(!allColdMathRecomputed)reasons.push("FULL_COLD_GLOBAL_MATH_NOT_ESTABLISHED");
return{schema:"hepta.j2.completed-cold-independent.v1",passed:true,cold_qualified:qualified,qualification_rejection_reasons:reasons,
 route,native_job:status.job_id,warm_native_job:warmCheck.native_job,qualification_only:true,training:false,
 request:I.pinText(input.request),outer:I.pinText(input.outer),manifest:I.pinText(input.manifest),
 inner:artifactPins["work/J2_COLD_RESULT.json"],warm_receipt:I.pinText(input.warmReceipt),
 original_warm_replay:wholeWarmSummary(warmCheck),all_cold_original_output_bytes_received_and_verified:true,
 artifact_count:manifest.files.length,artifact_total_bytes:manifest.files.reduce((n,x)=>n+x.bytes,0),artifact_pins:artifactPins,
 native_whole_audit_cohort_and_three_prices_equal:nativeMatch,complete_current_checkpoint:warmCheck.current,
 original_sphere_transferred_by_identical_whole_checkpoint:warmCheck.whole_original_sphere,
 media:media.report,full_cold_exact_global_math_recomputed:allColdMathRecomputed,cold_prices:coldPrices,
 cold_logical_eligible:qualified?coldFamily[0].assessment.eligible:null,
 paired_comparison_sha256:paired===null?null:digest(paired),
 paired_global_objectives:paired===null?null:paired.map(x=>({scale:x.scale,new_eligible:x.new_eligible,
  reference_eligible:x.reference_eligible,global_objectives:x.global_objectives})),
 cold_exact_checks:E.counters(),actual_counts:attempts,completed_actual_calls:total,completed_model_methods:methods,
 actual_resources:{caller_cpu_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,
  caller_peak_rss_bytes:inner.peak_process_rss_bytes,outer_wall_seconds:outer.whole_outer_wall_seconds,
  outer_peak_rss_bytes:outer.outer_peak_process_rss_bytes,no_sum_of_individual_RSS_peaks:true},
 source_scope:Object.fromEntries(Object.entries(sources).map(([k,v])=>[k,I.pinText(v)])),
 source_math_primitive_bodies_unchanged:true,original_J2_study_changed:false,
 original_warm_generated_raw_byte_arrays_unavailable:true,independent_neural_kernel_or_head_F32_execution_claimed:false,
 new_native_executions:0,new_model_calls:0,H_calls:0,refs_changed:0,
 scope:"Separate actual same-checkpoint/input/noise/backend cold qualification with complete fresh raw media. All PNG/WAV/AVI/text bytes are independently decoded and scored, full literal public histories are rebuilt, and original exact quality/fees/Q32/mean/NDU are replayed when the whole native audit matches. Old generated raw byte arrays were never retained: only their complete descriptors can be matched. This is not training or a new optimum claim. A completed mismatch remains negative qualification, and no partial alternate global assessment is fabricated."};
function wholeWarmSummary(r){return{result:I.pinText(input.warmReceipt),native_job:r.native_job,request:r.request,
 cohort:r.cohort_gzip,audit:r.audit_gzip,full_exact_checks:r.full_exact_checks,logical_eligible:r.logical_eligible};}
}
