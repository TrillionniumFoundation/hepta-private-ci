function verifyR1CompletedBaseline(input,I,mathSource,gzipSource,adapterSource){
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"||
   I.pinText(gzipSource).git_blob!=="12e222b5b90ed8907c64b1f09ef0d65212f96904"||
   I.pinText(adapterSource).git_blob!=="e21913fd7b3bda0849385da1a3660c43765e6242")throw Error("whole fixed original mathematical/gzip and R1 adapter sources");
const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{need,same,R,F,P,sub,cmp,eq,digest}=E,decode=eval("("+gzipSource+")");
const request=JSON.parse(input.request),cfg=JSON.parse(request.stdin),s=JSON.parse(input.status),ho=JSON.parse(input.houtput),
outer=JSON.parse(input.outer),manifest=JSON.parse(input.manifest),rawRoots=JSON.parse(input.rawRoots),launch=JSON.parse(input.launch);
const requestPins={adaptive_vertex:"a55c69975db7ded262e44f5108c9a9bf193926ea",simultaneous_dyadic16:"12d7786b4843e2d87f962a17508e66582e8830e0"};
const allocationFamily=cfg.allocation_family,familyIndex=Object.keys(requestPins).indexOf(allocationFamily);
need(familyIndex>=0&&I.pinText(input.request).git_blob===requestPins[allocationFamily],"one whole immutable R1 native baseline request");
const q=JSON.parse(cfg.files.find(x=>x.name==="R1_REQUEST.json").content),reg=JSON.parse(cfg.registration.content);
const bankDecoded=decode(input.bankBase64,4194304,I),unbase64=bankDecoded.unbase64;
function binary64(text,cap){need(typeof text==="string"&&text.length%4===0&&text.length<=4*Math.ceil(cap/3),"bounded canonical binary base64");const chunks=[];let size=0;for(let i=0;i<text.length;i+=65536){const part=text.slice(i,i+65536);if(i+65536<text.length)need(!part.includes("="),"padding only at whole end");const b=unbase64(part,cap);size+=b.length;need(size<=cap,"whole binary cap");chunks.push(b);}const out=new Uint8Array(size);let at=0;for(const b of chunks){out.set(b,at);at+=b.length;}return out;}
function ascii(bytes){need(bytes.every(x=>x<128),"canonical ASCII scientific JSON");let s="";for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return s;}
function pinBytes(a){const prefix=I.utf8("blob "+a.length+"\0"),all=new Uint8Array(prefix.length+a.length);all.set(prefix);all.set(a,prefix.length);return {bytes:a.length,sha256:I.sha256(a),git_blob:I.sha1(all)};}
function p3(x){return {bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
const actual={};
for(const [path,v] of Object.entries(input.outputs)){
 need(v&&typeof v==="object"&&(Object.keys(v).join()==="text"||Object.keys(v).join()==="base64"),"one whole raw output representation");
 actual[path]="text" in v?I.utf8(v.text):binary64(v.base64,4194304);
}
const outputPaths=["R1_CHILD.stdout","R1_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R1_COHORT.json.gz","work/R1_AUDIT.json.gz","work/R1_RESULT.json"];
need(same(Object.keys(actual).sort(),outputPaths.slice().sort())&&same(manifest.files.map(x=>x.path).sort(),outputPaths.slice().sort()),"all seven complete original R1 outputs");
const artifactPins={};
for(const row of manifest.files){const p=pinBytes(actual[row.path]);need(same(p,p3(row)),"whole original artifact "+row.path);artifactPins[row.path]=p;}
need(artifactPins["work/R1_COHORT.json.gz"].bytes<=262144&&artifactPins["work/R1_AUDIT.json.gz"].bytes<=2097152&&artifactPins["work/R1_RESULT.json"].bytes<=1048576,"same unchanged individual science output caps");
const readText=path=>ascii(actual[path]),inner=JSON.parse(readText("work/R1_RESULT.json")),resources=JSON.parse(readText("work/hepta-process-resources.json")),attestation=JSON.parse(readText("work/hepta-input-attestation.json"));
need(I.pinText(request.args[3]).git_blob==="7cf57b6edf9b95e370b004f15479d835e2bcedc1"&&request.args[4]===I.pinText(request.stdin).sha256&&same(request.args.slice(0,3),["-I","-B","-c"]),"whole actually executed qualified R1 outer");
need(cfg.schema==="hepta.R1.rog-baseline-envelope.v1"&&cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r1-byte-anchor-baseline-v1-"+String(familyIndex).padStart(2,"0")&&cfg.owning_task==="ndu-r1-beta0-"+allocationFamily.replace(/_/g,"-")+"-v1","new fixed baseline task identity");
need(q.schema==="hepta.r1.science-request.v1"&&q.family_id==="R1_byte_anchor_shared_restoration_v1"&&
q.phase==="baseline_train"&&q.task_kind==="restoration_epic16_known_damage_v1"&&q.split==="train"&&q.allocation_family===allocationFamily&&
same(q.beta,["0","1"])&&same(q.scale,["1","1"])&&same(q.price_grid,E.SCALES)&&q.arm===null&&q.step===null&&q.baseline===null&&q.pool_origin===null&&same(q.prior_steps,[]),"one complete actual zero-gate inference initializer");
need(I.pinText(cfg.registration.content).git_blob==="79571976de49bb5d90b82ecb5d411a772a52e9ca"&&q.registration_sha256===I.pinText(cfg.registration.content).sha256&&same(reg.allocation_families,J.FAMILIES),"whole original finite R1 registration");
need(I.pinText(cfg.caller.content).git_blob==="f22c7825bd2e4e6753271b16e225f2340cc3f984"&&I.pinText(cfg.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&I.pinText(cfg.backend_receipt.content).git_blob==="6bafb11743d2216576a93b53a6736a0044066cc8","whole same caller/bootstrap and actual qualified backend");
const fixed={"neural_media_codecs.py":"1e6ede5207f0a41ab642e5d551460e025e1b5f97","neural_media_model.py":"281650ab9c84f747bf87d44b771c5837e12ae51b","actual_ndu_assessment.py":"496220f29ebef58f818ae9a0331ce38c8f664295","joint_core.py":"7df2baa1e8daac7fb930845b40462c78b96fcb2e","ENCODER_ACTUAL.json":"d43d32b08b4043cf9b0917f7a477cf4fc61aa946","J1_LOADER.py":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4","j4_allocation.py":"b3bc4f487cf3256f1013ea254d7a89b55850b57c","j4_seven_assessment.py":"5adbfcbce4319044168a6b88d31a0bca19af472b","r1_native_residual.py":"5c5dededd9cb54b53b25ddd78bf700f76c816127","r1_core.py":"9a480465de6b758b134d53975068468d779428ab","R1_REGISTRATION.json":"79571976de49bb5d90b82ecb5d411a772a52e9ca"};
for(const[name,p]of Object.entries(fixed)){const row=cfg.files.find(x=>x.name===name);need(row&&I.pinText(row.content).git_blob===p&&row.bytes===I.pinText(row.content).bytes&&row.sha256===I.pinText(row.content).sha256,"whole original source/data "+name);}
need(cfg.files.length===15&&new Set(cfg.files.map(x=>x.name)).size===15&&cfg.files.reduce((n,x)=>n+x.bytes,0)<=8388608,"same bounded complete private input set");
need(request.host==="rog"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===120&&request.idempotency_key==="ndu-r1-beta0-v1-"+I.pinText(request.stdin).sha256.slice(0,24),"same outer limits and original unique key");
need(s.state==="succeeded"&&s.exit_code===0&&s.output_complete&&s.output_durable&&s.terminal_publication_confirmed&&!s.timed_out&&!s.cancelled&&!s.automatic_retry&&ho.job_id===s.job_id,"actual complete native terminal");
for(const name of ["stdout","stderr"]){
 const v=ho[name],bytes=I.utf8(v.text);
 need(v.offset===0&&v.eof&&v.next_offset===v.size&&v.size===bytes.length&&v.bytes_hex===Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join(""),"whole H channel");
 need(s.log_synced[name]&&!s.log_truncated[name]&&s.log_errors[name]===null&&s.log_bytes[name].seen===s.log_bytes[name].stored&&s.log_bytes[name].stored===bytes.length,"complete synchronized H log");
}
need(ho.stdout.text.trim().split("\n").length===1,"one complete final outer publication");
const hf=JSON.parse(ho.stdout.text);
need(hf.schema==="hepta-r1-rog-baseline-run-v1"&&hf.status==="R1_BASELINE_COMPLETE"&&hf.exit_code===0&&hf.science_completed&&hf.transport_complete&&hf.whole_output_readback&&same(p3(hf.result),I.pinText(input.outer))&&same(p3(hf.manifest),I.pinText(input.manifest)),"actual outer completion and whole original pins");
need(manifest.schema==="hepta-r1-rog-output-manifest-v1"&&same(p3(manifest.result),I.pinText(input.outer))&&manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.transport_complete&&manifest.allocation_family===allocationFamily&&manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce,"same immutable complete route output manifest");
need(outer.schema==="hepta-r1-rog-baseline-run-v1"&&outer.allocation_family===allocationFamily&&outer.science_completed&&outer.transport_complete&&outer.status==="R1_BASELINE_COMPLETE"&&outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&outer.retained_output_errors.length===0&&outer.science_entry_attempts===1&&outer.commands.length===1,"one complete original R1 child and full input postimages");
need(same(outer.retained_output_files,manifest.files)&&outer.retry_performed===false&&outer.local_only&&outer.provider==="local_heptaruntime"&&outer.host==="rog","complete actual local provenance without retry");
const command=outer.commands[0];
need(command.returncode===0&&command.reaped&&!command.timed_out&&!command.output_limit_exceeded&&command.issue===null&&command.timeout_seconds===60&&command.label==="R1_CHILD"&&command.cwd===cfg.root+"/work","one owned bounded child completion");
need(same(command.argv,[cfg.python.requested,"-I","-B",cfg.root+"/source/ROG_CHILD.py",cfg.root+"/source/J1_CALLER.py"]),"exact original interpreter/bootstrap/caller chain");
need(same(p3(command.stdout),artifactPins["R1_CHILD.stdout"])&&same(p3(command.stderr),artifactPins["R1_CHILD.stderr"]),"whole actual child channels");
const childFinal=JSON.parse(readText("R1_CHILD.stdout").trim());
need(readText("R1_CHILD.stdout").trim().split("\n").length===1&&childFinal.schema==="hepta.r1.private-science.v1"&&childFinal.exit_code===0&&childFinal.science_completed&&childFinal.status==="BASELINE_COMPLETE"&&childFinal.all_whole_readback&&same(childFinal,outer.final_caller_message),"nested actual whole completion");
need(childFinal.artifacts.length===3&&same(childFinal.artifacts.map(x=>x.name).sort(),["R1_COHORT.json.gz","R1_AUDIT.json.gz","R1_RESULT.json"].sort()),"exact full child science artifact inventory");
need(childFinal.artifacts.every(x=>x.whole_readback&&same({bytes:x.bytes,sha256:x.sha256},{bytes:artifactPins["work/"+x.name].bytes,sha256:artifactPins["work/"+x.name].sha256})),"whole actual inner artifact pins");
need(same(childFinal.result,childFinal.artifacts.find(x=>x.name==="R1_RESULT.json"))&&same(inner.artifacts,childFinal.artifacts.filter(x=>x.name!=="R1_RESULT.json")),"final result and nested artifact announcements agree");
need(inner.schema==="hepta.r1.private-science.v1"&&inner.exit_code===0&&inner.science_completed&&inner.status==="BASELINE_COMPLETE"&&inner.allocation_family===allocationFamily&&inner.family_id===q.family_id&&inner.registration_sha256===q.registration_sha256&&same(inner.context_ids,E.IDS)&&same(inner.price_grid,E.SCALES),"actual requested baseline scientific output");
need(inner.input_postimages_whole_equal&&inner.protocol_attestation_and_resources_untouched&&inner.all_listed_artifacts_whole_readback&&inner.full_media_cold_verification_pending&&inner.restoration_only&&!inner.missing_or_first_generation_supported&&!inner.free_STOP_global_optimum_claimed&&!inner.EVAL_used_for_proposal_or_selection,"actual complete input and scientific claim boundaries");
need(inner.actual_cpu_seconds>=0&&inner.actual_cpu_seconds<=38&&inner.actual_wall_seconds>=0&&inner.actual_wall_seconds<=48,"original complete scientific publication budgets");
const profile={wall_seconds:60,CPU:[45,46],AS:[1073741824,1073741824],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0],affinity_count:1,nice_minimum:15};
need(same(resources.profile_requested,profile)&&same(resources.limits_observed,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>[k,profile[k]])))&&same(resources.identity,outer.identity)&&same(attestation.identity,outer.identity)&&same(resources,outer.observed_resources),"actual unchanged limits and shared whole provenance");
need(same(inner.actual_process_limits,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>["RLIMIT_"+k,profile[k]]))),"actual inner scientific RLIMIT values");
need(resources.pid===command.pid&&resources.pgid===command.pid&&resources.ppid===outer.observed_resources.ppid&&same(resources.affinity_cpus,[0])&&resources.nice>=15,"actual owned single leader and affinity");
need(inner.runtime.python===cfg.runtime.python&&inner.runtime.torch===cfg.runtime.torch&&inner.runtime.device==="cpu"&&inner.runtime.torch_config_sha256==="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc","same actual qualified single-thread CPU backend");
need(same(outer.interpreter_before,outer.interpreter_after)&&Object.entries(cfg.python).every(([k,v])=>outer.interpreter_before[k]===v)&&resources.python_executable_requested===cfg.python.requested&&resources.python_executable_resolved===cfg.python.resolved&&resources.python_executable_sha256===cfg.python.sha256&&resources.python===cfg.runtime.python,"actual unchanged complete interpreter");
const threads=["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"];
need(same(resources.thread_environment,Object.fromEntries(threads.map(k=>[k,"1"])))&&resources.schema==="hepta-rog-private-process-resource-v1"&&resources.provider==="local_heptaruntime"&&resources.host==="rog"&&!resources.cloud_session_claimed&&same(resources.outer_cgroup_additional,outer.outer_limits_before),"actual local inherited resource provenance");
for(const host of [outer.outer_limits_before,outer.outer_limits_after]){
 need(host.read_only&&host.requested_memory_bytes===536870912&&host.requested_cpu_quota_percent===100&&host.values["memory.max"]==="536870912"&&host.values["cpu.max"]==="100000 100000"&&host.directory.endsWith("hepta-runtime-job-"+s.job_id+".service"),"actual native additional aggregate cgroup limits");
}
need(same(outer.outer_limits_before.directory,outer.outer_limits_after.directory)&&["cpu.max","memory.max","memory.swap.max"].every(k=>outer.outer_limits_before.values[k]===outer.outer_limits_after.values[k]),"same unchanged host limits");
need(launch.audit_recorded&&launch.reused===false&&launch.job.id===s.job_id&&launch.job.idempotency_key===request.idempotency_key&&launch.job.executable===request.executable&&launch.job.cwd===request.cwd&&same(launch.job.args,request.args)&&same(launch.job.env_keys.slice().sort(),Object.keys(request.env).sort()),"original actual launch bound to exact full request");
need(same(outer.envelope,I.pinText(request.stdin))&&outer.identity.outer_source_sha256===I.pinText(request.args[3]).sha256&&outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce&&outer.identity.registration_sha256===q.registration_sha256,"whole immutable original envelope identity");
need(inner.phase==="baseline_train"&&same(inner.input_beta,["0","1"])&&same(inner.next_beta,["0","1"])&&
same(inner.scale,["1","1"])&&inner.arm===null&&inner.step===null&&inner.baseline===null&&inner.step_report===null&&
inner.candidate_checkpoint_sha256===null&&inner.current_checkpoint_sha256===q.current_sha256&&inner.next_checkpoint_sha256===q.current_sha256,
"complete unchanged baseline point, no implicit candidate or training");
need(inner.all_original_studies_preserved===true&&inner.text_copied===true&&inner.locked_EVAL_execution_pending===true&&
inner.physical_fractional_compute_claimed===false&&same(inner.extra_sources,reg.sources.extra),"complete actual new source/scope claims");
const current=binary64(input.currentBase64,3308492),origin=binary64(input.originBase64,3308492),
currentPin=pinBytes(current),originPin=pinBytes(origin),bankPin=pinBytes(bankDecoded.compressed);
need(current.length===3308492&&origin.length===3308492&&currentPin.git_blob==="6e23126d078e4eadb22154bd8598bcd25d83f877"&&
originPin.git_blob==="3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4"&&
bankPin.git_blob==="a169781ac3cfdd59063f2f9428c26fea51e96c16","whole fixed original checkpoint, theta0 and original BANK bytes");
need(currentPin.sha256===q.current_sha256&&reg.common_checkpoint_sha256===q.current_sha256&&
reg.origin_sha256===originPin.sha256,"same registered common shared point");
for(const[name,p]of [["CURRENT.f32",currentPin],["THETA0.f32",originPin],["BANK_ORIGINALS.tar.gz",bankPin]]){
const row=cfg.files.find(x=>x.name===name);need(row.bytes===p.bytes&&row.sha256===p.sha256&&
row.source_path==="/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/"+name,"whole native original input source");
}
need(I.pinText(input.rawRoots).git_blob==="4946c4e75e1610fa5ba10e2afbb22fcb1a36cced","original independent full raw-quality evidence");
function sphere(raw,reference,claimed){
 need(raw.length===3308492&&reference.length===raw.length,"all827123 F32 words");
 const a=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),b=new DataView(reference.buffer,reference.byteOffset,reference.byteLength);
 function units(u){const e=(u>>>23)&255,m=u&0x7fffff;if(e===255)throw Error("nonfinite whole checkpoint");const z=e?BigInt(m+0x800000)<<BigInt(e-1):BigInt(m);return u>>>31?-z:z;}
 let squared=0n,changed=0;for(let j=0;j<827123;j++){const u=a.getUint32(j*4,true),v=b.getUint32(j*4,true),d=units(u)-units(v);squared+=d*d;changed+=u!==v;}
 const got={squared_distance:P(R(squared,1n<<298n)),radius_squared:["1","64"],inside:squared<=(1n<<292n),changed_from_origin_words:changed,all827123_shared_words_included:true};
 need(same(got,claimed),"independent exact whole original F32 sphere");return got;
}
const originalSphere=sphere(current,origin,inner.ball_before);need(originalSphere.inside,"actual fixed common checkpoint is in original full sphere");
const declared=JSON.parse(cfg.declaration.content),expectedInputs=cfg.files.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256})).sort((a,b)=>a.name.localeCompare(b.name));
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),expectedInputs)&&same(attestation.files,declared.files)&&attestation.whole_files_verified===15&&attestation.whole_bytes_verified===declared.total_bytes&&attestation.before_science&&attestation.is_private&&!attestation.cloud_session_claimed&&attestation.provider==="local_heptaruntime"&&attestation.host==="rog","whole actual15-file input attestation");
need(same(attestation.manifest,I.pinText(cfg.declaration.content))&&attestation.identity.manifest_sha256===I.pinText(cfg.declaration.content).sha256&&resources.identity.code_sha256===I.pinText(cfg.caller.content).sha256&&same(inner.caller_source,I.pinText(cfg.caller.content)),"whole input manifest and native executed caller provenance");
const saved=new Map(outer.staged_whole_preimages.map(x=>[x.path,x]));
need(saved.size===25&&outer.staged_postimage_count===25,"full source and private-input postimage inventory");
for(const row of cfg.files){
 const p=saved.get("inputs/"+row.name);need(p&&p.bytes===row.bytes&&p.sha256===row.sha256,"full actual staged input postimage "+row.name);
 if("content" in row)need(same(p3(p),I.pinText(row.content)),"whole actual inline file Git identity");
}
const sourceBodies={"source/J1_CALLER.py":cfg.caller.content,"source/ROG_CHILD.py":cfg.bootstrap.content,"source/ROG_OUTER.py":request.args[3],"source/FAMILY_REGISTRATION.json":cfg.registration.content,"source/PRIVATE_INPUTS.json":cfg.declaration.content,"source/BACKEND_RECEIPT.json":cfg.backend_receipt.content,"source/ENVELOPE.json":request.stdin};
for(const [path,text] of Object.entries(sourceBodies))need(saved.has(path)&&same(p3(saved.get(path)),I.pinText(text)),"complete executed source postimage "+path);
need(saved.get("source/BASE_TRANSPORT.py")?.git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027"&&same(p3(saved.get("work/hepta-input-attestation.json")),artifactPins["work/hepta-input-attestation.json"])&&saved.get("source/CHILD_LAUNCH.json")?.sha256===resources.launch_contract_sha256,"whole accepted base library, attestation and private launch contract");
const nativeInputs=cfg.files.filter(x=>"source_path" in x);
need(outer.original_source_inputs.length===4&&outer.original_source_inputs[0].git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027","actual source library plus three original native inputs");
for(const row of nativeInputs){const actualSource=outer.original_source_inputs.find(x=>x.path===row.source_path);need(actualSource&&actualSource.bytes===row.bytes&&actualSource.sha256===row.sha256,"complete native original postimage");}
need(outer.input_count===15&&outer.input_bytes===declared.total_bytes&&outer.R1_scientific_registration_sha256===q.registration_sha256&&outer.original_J1_J2_J3_J4_scientific_registrations_changed===false,"same independent study, original J1 remains unchanged");
const total={initial:8,policy:24,pre_flow:120,post_flow:48,head:0,emit:0,decode:32,feedback:224},
attempts=inner.method_attempt_counters,observed=inner.evaluation_counts;
need(same(Object.keys(attempts).sort(),["actual","proxy"])&&same(attempts.proxy,{})&&Object.keys(attempts.actual).every(k=>k in total)&&
Object.entries(total).every(([k,v])=>(attempts.actual[k]??0)===v)&&same(observed.actual_counts,total),"all true zero-gate methods, absent zero keys normalized");
need(observed.production_model_methods===104&&observed.extra_vertex_model_methods===96&&observed.completed_model_methods===200&&
outer.completed_model_methods===200&&same(outer.method_attempt_counters,attempts)&&same(outer.completed_actual_calls,total)&&
inner.input_validation_codec_decodes===64&&observed.actual_quality_calls===224&&
observed.reconstructed_actual_actor_records===96&&same(inner.residual_quality_attempts,{quality_attempts:224}),"complete actual production/diagnostic/evaluator calls");
need(["new_encoder_calls","new_encoder_VJP_calls","new_backward_attempts","new_optimization_proposals","new_parameter_words"].every(k=>inner[k]===0)&&
outer.new_encoder_calls===0&&outer.new_backward_calls===0&&outer.new_optimization_proposals===0,"zero new encoder/backwards/proposals/parameters on actual baseline");
need(typeof input.outputs["work/R1_COHORT.json.gz"].base64==="string"&&typeof input.outputs["work/R1_AUDIT.json.gz"].base64==="string","both complete original scientific gzip artifacts");
const cohortDecoded=decode(input.outputs["work/R1_COHORT.json.gz"].base64,4194304,I),auditDecoded=decode(input.outputs["work/R1_AUDIT.json.gz"].base64,16777216,I);
need(same(pinBytes(cohortDecoded.compressed),artifactPins["work/R1_COHORT.json.gz"])&&same(pinBytes(auditDecoded.compressed),artifactPins["work/R1_AUDIT.json.gz"]),"whole actual compressed outputs with independent CRC/ISIZE");
const cohortText=ascii(cohortDecoded.raw),auditText=ascii(auditDecoded.raw),cohort=JSON.parse(cohortText),audit=JSON.parse(auditText);
need(cohort.schema==="hepta.r1.seven-leaf-baseline.v1"&&cohort.family===allocationFamily&&same(cohort.beta,["0","1"])&&
cohort.checkpoint_sha256===currentPin.sha256&&same(cohort.context_ids,E.IDS)&&same(cohort.price_grid,E.SCALES)&&
cohort.assessment_hashes.length===3&&cohort.new_encoder_calls===0&&cohort.full_media_cold_pending===true,"whole actual shared-point baseline cohort");
need(audit.schema==="hepta.r1.full-audit.v1"&&audit.family===allocationFamily&&audit.phase==="baseline_train"&&audit.step_report===null&&
audit.full_media_bytes_retained===false&&audit.independent_full_media_cold_pending===true&&outer.full_media_cold_verification_pending===true,
"complete warm audit does not invent generated media retention or cold qualification");
const trees=J.compact(cohort.items,allocationFamily),auditValidation=J.verifyAudit(trees,audit,rawRoots.rows,["1","1"]);
const rawByID=new Map(rawRoots.rows.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
for(const t of trees){
const old=rawByID.get(t.item.video_id);need(old,"original actual TRAIN raw identity");
for(let mode=0;mode<4;mode++){
const name=["text.txt","image.png","audio.wav","video.avi"][mode];
const path="originals/packets/"+String(old.index).padStart(2,"0")+"/inputs."+name;
const original=rawRoots.raw_files.find(x=>x.path===path),p=t.item.residual_ledger[mode];
need(original&&p.bytes===original.bytes&&p.sha256===original.sha256,"actual root descriptor matches independently decoded literal original");
}
need(t.item.leaf_quality.every(v=>same(v,t.item.leaf_quality[0]))&&t.item.residual_ledger.every(v=>v.head_calls===0&&v.changed_integer_coordinates===0&&v.integer_delta_square_sum===0&&v.primitive_emit_calls===0),"zero gate is complete unchanged media, never a generated improvement");
}
const childClasses=new Set(cohort.items.flatMap(x=>x.child_classes)),rootClasses=new Set(cohort.items.map(x=>x.root_class));
const grouping={root_classes:rootClasses.size,child_classes:childClasses.size,physical_child_branches:16,physical_leaves:56,
alias_branches_retained:16-childClasses.size,class_sizes:Array.from({length:childClasses.size},(_,j)=>cohort.items.reduce((n,x)=>n+x.child_classes.filter(k=>k===j).length,0))};
need(grouping.root_classes===8&&grouping.child_classes===8&&grouping.class_sizes.every(x=>x===2)&&
same(observed.public_grouping,grouping)&&same(outer.public_grouping,grouping),"all exact post-output public aliases with physical masses retained");
need(same(inner.raw_input_quality,cohort.items.map(x=>x.leaf_quality[0]))&&inner.price_family.length===3&&
audit.price_family.length===3&&outer.price_family_eligibility.length===3,"all original raw floors and all preregistered prices");
function summary(a){return{eligible:a.eligible,domain_failure_count:a.domain_failures.length,
all96_raw_restoration_floors_pass:a.all96_raw_restoration_floors_pass,
all_control_states_distinct_at_every_node:a.all_control_states_distinct_at_every_node,fee_profile:a.fee_profile,
profiles:Object.fromEntries(Object.entries(a.laws).map(([law,row])=>[law,Object.fromEntries(Object.entries(row.profiles).map(([arm,v])=>[arm,v.available?{available:true,interval:v.interval}:{available:false}]))])),
whole_assessment_sha256:digest(a)};}
const family=[],prices=[],attribution=[];
for(let n=0;n<3;n++){
const scale=E.SCALES[n],assessment=J.assess(trees,scale),entry={scale,assessment};
need(same(entry,audit.price_family[n])&&cohort.assessment_hashes[n]===digest(assessment),"entire independently recomputed original global mean/NDU at each price");
need(same(inner.price_family[n],{scale,assessment:summary(assessment)}),"whole actual summaries from exact body");
const fees=[10,25,39].map(x=>E.mul(R(x,64),F(scale))),expectedFees={},qualityAndFees={};
for(const law of E.L){
const expectedFee=E.div(E.sum(trees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,fees[J.DEPTHS[j]]))))),R(8));
const expectedGross=E.div(E.sum(trees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,t.joint[j]))))),R(8));
expectedFees[law]=P(expectedFee);
qualityAndFees[law]={expected_joint_quality:P(expectedGross),expected_fee:P(expectedFee),expected_unrounded_net:P(E.sub(expectedGross,expectedFee)),
expected_modality_quality:assessment.laws[law].quality.map(x=>({context:x.context,mode:x.mode,expected:x.expected,raw_input_floor:x.raw_input_floor,passed:x.passed}))};
}
const gate={scale,eligible:assessment.eligible,domain_failures:assessment.domain_failures.length,
all96_quality:assessment.all96_raw_restoration_floors_pass,controls_distinct:assessment.all_control_states_distinct_at_every_node,
expected_fees:expectedFees,media_improvement_claimed:false,integer_coordinate_changes:0,head_calls:0};
need(same(gate,outer.price_family_eligibility[n]),"all native outer gates and exact expected fees independently reproduced");
family.push(entry);
prices.push({scale,assessment_sha256:digest(assessment),eligible:assessment.eligible,domain_failure_count:assessment.domain_failures.length,
quality_passed:Object.values(assessment.laws).reduce((n,x)=>n+x.quality.filter(y=>y.passed).length,0),
laws:Object.fromEntries(E.L.map(law=>[law,{mean:assessment.laws[law].profiles.mean.interval??null,NDU:assessment.laws[law].profiles.implicit_cubic_q8over9.interval??null}])),
exact_work:assessment.exact_work});
attribution.push({scale,quality_and_fees:qualityAndFees,changed_integer_coordinates:0,changed_bytes:0,numeric_heads:0,
positive_beta_noop:false,zero_beta_literal_reuse:true,media_generation_gain_claimed:false});
}
const nativeMath=Object.fromEntries(["inverse_calls","inverse_comparisons","local_evaluations"].map(k=>[k,family[0].assessment.exact_work[k]+family.reduce((n,x)=>n+x.assessment.exact_work[k],0)]));
need(same(nativeMath,observed.all_exact_math_calls),"original direct-price1 plus three compact reconstructions exact numerical work");
const eligible=family[0].assessment.eligible;
need(inner.logical_eligible===eligible&&outer.logical_eligible===eligible&&hf.logical_eligible===eligible,"true eligibility distinct from complete native delivery");
const failures=[];
if(family[0].assessment.domain_failures.length)failures.push("ACTUAL_PAYOFF_DOMAIN");
if(!family[0].assessment.all96_raw_restoration_floors_pass)failures.push("ACTUAL_96_QUALITY");
if(!family[0].assessment.all_control_states_distinct_at_every_node)failures.push("ACTUAL_CONTROL_DISTINCT");
return{schema:"hepta.r1.completed-baseline-independent.v1",passed:true,allocation_family:allocationFamily,native_job:s.job_id,
scientific_status:"BASELINE_COMPLETE",logical_eligible:eligible,scientific_rejection_reasons:failures,
all_output_bytes_received_and_verified:true,artifact_count:manifest.files.length,artifact_total_bytes:manifest.files.reduce((n,x)=>n+x.bytes,0),
artifact_pins:artifactPins,request:I.pinText(input.request),outer:I.pinText(input.outer),manifest:I.pinText(input.manifest),
inner:artifactPins["work/R1_RESULT.json"],current:currentPin,origin:originPin,bank:bankPin,whole_original_sphere:originalSphere,
cohort_gzip:artifactPins["work/R1_COHORT.json.gz"],audit_gzip:artifactPins["work/R1_AUDIT.json.gz"],
cohort_decoded:I.pinText(cohortText),audit_decoded:I.pinText(auditText),
gzip:{bank:{crc32:bankDecoded.crc32,blocks:bankDecoded.blocks,bytes:bankDecoded.raw.length},
cohort:{crc32:cohortDecoded.crc32,blocks:cohortDecoded.blocks,bytes:cohortDecoded.raw.length},
audit:{crc32:auditDecoded.crc32,blocks:auditDecoded.blocks,bytes:auditDecoded.raw.length}},
prices,attribution,public_grouping:grouping,audit_structural_check:auditValidation,full_exact_checks:E.counters(),
actual_counts:attempts,completed_model_methods:200,actual_native_exact_math:nativeMath,
actual_resources:{caller_cpu_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,caller_peak_rss_bytes:inner.peak_process_rss_bytes,
outer_wall_seconds:outer.whole_outer_wall_seconds,outer_peak_rss_bytes:outer.outer_peak_process_rss_bytes,no_sum_of_individual_RSS_peaks:true},
source_scope:{math:I.pinText(mathSource),gzip:I.pinText(gzipSource),adapter:I.pinText(adapterSource),
mathematical_primitive_bodies_unchanged:true,core:"9a480465de6b758b134d53975068468d779428ab",caller:"f22c7825bd2e4e6753271b16e225f2340cc3f984",
outer:"7cf57b6edf9b95e370b004f15479d835e2bcedc1",registration:"79571976de49bb5d90b82ecb5d411a772a52e9ca"},
native_executions:0,model_calls:0,H_calls:0,refs_changed:0,new_R1_full_media_cold_verified:false,locked_EVAL_actual_verified:false,
scope:"Complete original baseline delivery, exact all827123-word sphere, three physical laws, public ties, quality/fees/Q32 and entire recursive global mean/NDU. Original root descriptors/qualities are bound to previously independent whole raw evidence. This verifier does not pretend new neural execution, retention/decoding of unretained output bytes, completed cold qualification, encoder training, numerical-media improvement at beta0, or a global optimum."};
}
