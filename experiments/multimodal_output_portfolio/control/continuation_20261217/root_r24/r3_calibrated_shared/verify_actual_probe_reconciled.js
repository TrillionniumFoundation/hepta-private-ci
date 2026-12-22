function verifyR3CompletedProbe(input,I,mathSource,gzipSource,adapterSource,phaseBuilderSource,baselineDonorRequestText,pointBuilderSource,binaryHelperSource){
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"||
   I.pinText(gzipSource).git_blob!=="38b13cb405c5ef89e08c58ea056c236280edb3ea"||
   I.pinText(adapterSource).git_blob!=="e21913fd7b3bda0849385da1a3660c43765e6242"||
   I.pinText(pointBuilderSource).git_blob!=="33a4cbc9446fa5e9edac873fff179294950a815d"||
   I.pinText(binaryHelperSource).git_blob!=="eb086125e40e7045467358b97ab12c443529d975")throw Error("whole fixed original mathematical/gzip and R1 adapter sources");
const B=new Function(binaryHelperSource)();
const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{need,same,R,F,P,sub,cmp,eq,digest}=E,decode=eval("("+gzipSource+")");
const request=JSON.parse(input.request),cfg=JSON.parse(request.stdin),s=JSON.parse(input.status),ho=JSON.parse(input.houtput),
outer=JSON.parse(input.outer),manifest=JSON.parse(input.manifest),rawRoots=JSON.parse(input.rawRoots),launch=JSON.parse(input.launch);
need(I.pinText(phaseBuilderSource).git_blob==="1571d5c8a02fc12b84ebfbbd6cac3ccd6138b62b"&&I.pinText(baselineDonorRequestText).git_blob==="a55c69975db7ded262e44f5108c9a9bf193926ea","whole finite phase builder and actually executed donor");
const allocationFamily=cfg.allocation_family,familyIndex=J.FAMILIES.indexOf(allocationFamily);
const scienceText=cfg.files.find(x=>x.name==="R3_REQUEST.json").content,q=JSON.parse(scienceText),reg=JSON.parse(cfg.registration.content);
const pairedRow=cfg.files.find(x=>x.name==="R3_POINTS.json");
const reconstructed=eval("("+phaseBuilderSource+")")(scienceText,pairedRow?.content??null,baselineDonorRequestText,request.args[3],cfg.caller.content,cfg.files.find(x=>x.name==="r1_core.py").content,cfg.registration.content,I);
need(reconstructed.request_text===input.request&&reconstructed.config_text===request.stdin,"entire actual finite phase request exactly reconstructed");
const isStep=q.phase==="probe_train",withCohort=outer.candidate_assessment_completed===true,withCandidate=isStep;
const selectedPrice=E.SCALES.findIndex(x=>same(x,q.scale)),beta=isStep?reg.expansion_and_probe_beta:q.beta;
need(familyIndex>=0&&selectedPrice>=0&&(isStep||q.phase==="pool_train"),"registered finite actual phase");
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
const outputPaths=["R3_PHASE_CHILD.stdout","R3_PHASE_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/R3_AUDIT.json.gz","work/R3_RESULT.json"];
if(withCandidate)outputPaths.push("work/R3_CANDIDATE.f32");if(withCohort)outputPaths.push("work/R3_COHORT.json.gz");
need(same(Object.keys(actual).sort(),outputPaths.slice().sort())&&same(manifest.files.map(x=>x.path).sort(),outputPaths.slice().sort()),"all complete original phase outputs including candidate and its own optional cohort");
const artifactPins={};for(const row of manifest.files){const p=pinBytes(actual[row.path]);need(same(p,p3(row)),"whole original artifact "+row.path);artifactPins[row.path]=p;}
need(artifactPins["work/R3_AUDIT.json.gz"].bytes<=2097152&&artifactPins["work/R3_RESULT.json"].bytes<=1048576&&
(!withCohort||artifactPins["work/R3_COHORT.json.gz"].bytes<=262144)&&(!isStep||artifactPins["work/R3_CANDIDATE.f32"].bytes===3308492),"same exact science artifact caps");
const readText=path=>ascii(actual[path]),inner=JSON.parse(readText("work/R3_RESULT.json")),resources=JSON.parse(readText("work/hepta-process-resources.json")),attestation=JSON.parse(readText("work/hepta-input-attestation.json"));
need(I.pinText(request.args[3]).git_blob==="b6abc546b56bf175ea0943ebd0798bbea1f9aac0"&&request.args[4]===I.pinText(request.stdin).sha256&&same(request.args.slice(0,3),["-I","-B","-c"]),"whole frozen actual phase outer");
need(cfg.schema==="hepta.R3.rog-phase-envelope.v1"&&cfg.phase===q.phase&&cfg.root===reconstructed.root&&cfg.owning_task===cfg.root.split("/").at(-1),"same finite actual slot identity");
need(q.schema==="hepta.r3.science-request.v1"&&q.family_id==="R3_integer_anchored_audio_repair_v1"&&q.task_kind==="restoration_epic16_known_damage_v1"&&
q.split==="train"&&q.allocation_family===allocationFamily&&same(q.price_grid,E.SCALES),"same restoration data and all prices");
need(I.pinText(cfg.registration.content).git_blob==="2f4de0b0678e831e2f89944071cbaca75b8d1e04"&&q.registration_sha256===I.pinText(cfg.registration.content).sha256&&same(reg.allocation_families,J.FAMILIES),"whole original finite scientific registration");
need(I.pinText(cfg.caller.content).git_blob==="8353e6e02519ed20360930ea549d5424b5757c9e"&&I.pinText(cfg.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&I.pinText(cfg.backend_receipt.content).git_blob==="6bafb11743d2216576a93b53a6736a0044066cc8","same qualified caller/bootstrap/backend");
const fixed={"neural_media_codecs.py":"1e6ede5207f0a41ab642e5d551460e025e1b5f97","neural_media_model.py":"281650ab9c84f747bf87d44b771c5837e12ae51b","actual_ndu_assessment.py":"496220f29ebef58f818ae9a0331ce38c8f664295","joint_core.py":"7df2baa1e8daac7fb930845b40462c78b96fcb2e","ENCODER_ACTUAL.json":"d43d32b08b4043cf9b0917f7a477cf4fc61aa946","J1_LOADER.py":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4","j4_allocation.py":"b3bc4f487cf3256f1013ea254d7a89b55850b57c","j4_seven_assessment.py":"5adbfcbce4319044168a6b88d31a0bca19af472b","r1_native_residual.py":"5c5dededd9cb54b53b25ddd78bf700f76c816127","r1_core.py":"27a83e4f1de683f6315143cc554983ebfd31b722","R3_REGISTRATION.json":"2f4de0b0678e831e2f89944071cbaca75b8d1e04"};
for(const[name,p]of Object.entries(fixed)){const row=cfg.files.find(x=>x.name===name);need(row&&I.pinText(row.content).git_blob===p&&row.bytes===I.pinText(row.content).bytes&&row.sha256===I.pinText(row.content).sha256,"whole original source/data "+name);}
need(cfg.files.length===(isStep?16:15)&&new Set(cfg.files.map(x=>x.name)).size===cfg.files.length&&cfg.files.reduce((n,x)=>n+x.bytes,0)<=8388608,"same exact complete private input set");
need(request.host==="rog"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===120&&request.idempotency_key==="ndu-r3-phase-v1-"+I.pinText(request.stdin).sha256.slice(0,24),"same outer limits and original unique phase key");
need(s.state==="succeeded"&&s.exit_code===0&&s.output_complete&&s.output_durable&&s.terminal_publication_confirmed&&!s.timed_out&&!s.cancelled&&!s.automatic_retry&&ho.job_id===s.job_id,"actual complete native terminal");
for(const name of ["stdout","stderr"]){
 const v=ho[name],bytes=I.utf8(v.text);
 need(v.offset===0&&v.eof&&v.next_offset===v.size&&v.size===bytes.length&&v.bytes_hex===Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join(""),"whole H channel");
 need(s.log_synced[name]&&!s.log_truncated[name]&&s.log_errors[name]===null&&s.log_bytes[name].seen===s.log_bytes[name].stored&&s.log_bytes[name].stored===bytes.length,"complete synchronized H log");
}
need(ho.stdout.text.trim().split("\n").length===1,"one complete final outer publication");
const hf=JSON.parse(ho.stdout.text);
need(hf.schema==="hepta-r3-rog-phase-run-v1"&&hf.status==="R3_PHASE_COMPLETE"&&hf.exit_code===0&&hf.science_completed&&hf.transport_complete&&hf.whole_output_readback&&same(p3(hf.result),I.pinText(input.outer))&&same(p3(hf.manifest),I.pinText(input.manifest)),"actual complete phase publication and full originals");
need(manifest.schema==="hepta-r3-rog-phase-output-manifest-v1"&&same(p3(manifest.result),I.pinText(input.outer))&&manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.transport_complete&&manifest.allocation_family===allocationFamily&&manifest.phase===q.phase&&manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce,"same whole phase manifest");
need(outer.schema==="hepta-r3-rog-phase-run-v1"&&outer.allocation_family===allocationFamily&&outer.phase===q.phase&&outer.science_completed&&outer.transport_complete&&outer.status==="R3_PHASE_COMPLETE"&&outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&outer.retained_output_errors.length===0&&outer.science_entry_attempts===1&&outer.commands.length===1,"one actual complete child and full postimages");
need(same(outer.retained_output_files,manifest.files)&&outer.retry_performed===false&&outer.local_only&&outer.provider==="local_heptaruntime"&&outer.host==="rog","actual original local provenance without retry");
const command=outer.commands[0];
need(command.returncode===0&&command.reaped&&!command.timed_out&&!command.output_limit_exceeded&&command.issue===null&&command.timeout_seconds===60&&command.label==="R3_PHASE_CHILD"&&command.cwd===cfg.root+"/work","one owned bounded child completion");
need(same(command.argv,[cfg.python.requested,"-I","-B",cfg.root+"/source/ROG_CHILD.py",cfg.root+"/source/J1_CALLER.py"]),"exact original interpreter/bootstrap/caller chain");
need(same(p3(command.stdout),artifactPins["R3_PHASE_CHILD.stdout"])&&same(p3(command.stderr),artifactPins["R3_PHASE_CHILD.stderr"]),"whole actual child channels");
const childFinal=JSON.parse(readText("R3_PHASE_CHILD.stdout").trim()),legal=isStep?["ACCEPT","HOLD","F32_BALL_REJECT"]:["POOL_COMPLETE"];
need(readText("R3_PHASE_CHILD.stdout").trim().split("\n").length===1&&childFinal.schema==="hepta.r3.private-science.v1"&&childFinal.exit_code===0&&childFinal.science_completed&&legal.includes(childFinal.status)&&childFinal.all_whole_readback&&same(childFinal,outer.final_caller_message),"nested complete scientific attempt, including genuine negative result");
need(withCohort===(childFinal.status!=="F32_BALL_REJECT")&&outer.scientific_status===childFinal.status,"optional cohort exactly follows actual completed evaluation");
const scienceNames=["R3_AUDIT.json.gz","R3_RESULT.json"];if(isStep)scienceNames.push("R3_CANDIDATE.f32");if(withCohort)scienceNames.push("R3_COHORT.json.gz");
need(childFinal.artifacts.length===scienceNames.length&&same(childFinal.artifacts.map(x=>x.name).sort(),scienceNames.slice().sort())&&
childFinal.artifacts.reduce((n,x)=>n+x.bytes,0)<=7340032,"complete exact scientific inventory and original aggregate cap");
need(childFinal.artifacts.every(x=>x.whole_readback&&same({bytes:x.bytes,sha256:x.sha256},{bytes:artifactPins["work/"+x.name].bytes,sha256:artifactPins["work/"+x.name].sha256})),"whole every inner artifact");
need(same(childFinal.result,childFinal.artifacts.find(x=>x.name==="R3_RESULT.json"))&&same(inner.artifacts,childFinal.artifacts.filter(x=>x.name!=="R3_RESULT.json")),"exact final and nested result announcements");
need(inner.schema==="hepta.r3.private-science.v1"&&inner.exit_code===0&&inner.science_completed&&inner.status===childFinal.status&&inner.allocation_family===allocationFamily&&inner.family_id===q.family_id&&inner.registration_sha256===q.registration_sha256&&same(inner.context_ids,E.IDS)&&same(inner.price_grid,E.SCALES),"actual requested complete phase output");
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
function verifyR3LaunchEvidence(input,request,q,launch,status,I,need,same){
 const ordinary=launch.reused===false;
 need(launch.audit_recorded===true&&(ordinary||launch.reused===true)&&(!ordinary||input.priorObservedJobBinding===undefined)&&launch.job.id===status.job_id&&launch.job.idempotency_key===request.idempotency_key&&
 launch.job.executable===request.executable&&launch.job.cwd===request.cwd&&same(launch.job.args,request.args)&&
 same(launch.job.env_keys.slice().sort(),Object.keys(request.env).sort()),"actual launch or reconciliation bound to exact full original request");
 if(ordinary){
  if(input.expectedNativeJob!==undefined)need(input.expectedNativeJob===launch.job.id,"optional original launch identity");
  return null;
 }
 need(q.phase==="probe_train"&&Number.isInteger(q.probe_id)&&q.probe_id>=1&&q.probe_id<=3,
 "only the three existing original R3 probes with lost initial raw launch");
 need(typeof input.expectedNativeJob==="string"&&input.expectedNativeJob===launch.job.id&&
 typeof input.priorObservedJobBinding==="string"&&I.pinText(input.priorObservedJobBinding).git_blob==="2b8356158a8b3c3a78cd588b312e75124ee28eea",
 "whole ROOT prior-observation recovery statement and expected original id");
 const prior=JSON.parse(input.priorObservedJobBinding),rows=prior.records.filter(x=>x.prefix==="R3_PROBE_"+q.probe_id);
 need(prior.schema==="hepta.root.prior-observed-job-binding.v1"&&prior.scientific_runs_repeated===0&&rows.length===1,
 "one original observation record, not a reconstructed initial response");
 const row=rows[0];
 need(row.original_job_id===input.expectedNativeJob&&row.original_launch_reused_observed===false&&
 row.original_raw_launch_response_retained===false&&same(row.whole_original_request,I.pinText(input.request)),
 "lost initial response explicitly disclosed; original full request and id retained");
 const actualPins=["6747e5e88b7c049c78325e7af9b8cf4302530033","35a83d2a825104524eb65bca84c27fc2b0339382","01ea14055e49b2c5d50b2af17561421955e76c67"];
 need(I.pinText(input.launch).git_blob===actualPins[q.probe_id-1]&&launch.retried_launch===false&&launch.launch===null&&
 launch.job.host===request.host&&launch.job.launch_state==="launched"&&launch.job.launch_error===null&&
 typeof launch.job.request_digest==="string"&&/^[0-9a-f]{64}$/.test(launch.job.request_digest),
 "whole actual same-key reconciliation response; no new or retried launch");
 need(launch.status&&typeof status.launch_nonce==="string"&&status.launch_nonce.length>0,
 "both durable terminal records contain an original launch nonce");
 for(const key of ["job_id","launch_nonce","state","exit_code","output_complete","output_durable",
 "terminal_publication_confirmed","terminal_publication_protocol","timed_out","cancelled","automatic_retry",
 "log_bytes","log_errors","log_synced","log_truncated"])
  need(same(launch.status[key],status[key]),"same reconciled terminal and separately read original status "+key);
 return{kind:"same-key-existing-original-job-reconciliation",expected_original_job_id:input.expectedNativeJob,
 response_reused:true,response_retried_launch:false,response_launch:null,
 reconciliation:I.pinText(input.launch),prior_observed_binding:I.pinText(input.priorObservedJobBinding),
 original_raw_launch_response_retained:false,initial_nonreused_observation_is_ROOT_recovery_assertion:true,
 scope:"The original non-reused launch was observed in this task but its raw response was lost on runtime replacement. The whole actual same-key response reports reused=true with no retried launch; its original id, exact request, nonce and durable terminal/log facts match. This is not a fabricated original launch response or a new scientific execution."};
}
const launchProvenance=verifyR3LaunchEvidence(input,request,q,launch,s,I,need,same);
need(same(outer.envelope,I.pinText(request.stdin))&&outer.identity.outer_source_sha256===I.pinText(request.args[3]).sha256&&outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce&&outer.identity.registration_sha256===q.registration_sha256,"whole immutable original envelope identity");
need(inner.phase===q.phase&&same(inner.input_beta,q.beta)&&same(inner.scale,q.scale)&&inner.arm===q.arm&&inner.probe_id===q.probe_id&&inner.current_checkpoint_sha256===q.current_sha256&&same(inner.same_theta_pool_origin,q.pool_origin),"complete requested actual point and finite slot");
need(inner.source_receipts_independently_authenticated_here===false,"external ROOT receipt authentication remains explicit");
need(inner.all_original_studies_preserved===true&&inner.text_copied===true&&inner.locked_EVAL_execution_pending===true&&
inner.physical_fractional_compute_claimed===false&&inner.original_R1_registration_changed===false&&
inner.original_R2_registration_changed===false&&inner.proxy_feasibility_is_not_actual_admission===true&&
inner.integer_value_anchoring_is_not_codec_differentiation===true&&
inner.original_admitted_checkpoint_sha256===reg.common_checkpoint_sha256&&inner.current_is_expansion_not_incumbent===isStep&&
same(inner.extra_sources,reg.sources.extra),"complete actual new source/scope claims");
const current=binary64(input.currentBase64,3308492),origin=binary64(input.originBase64,3308492),
currentPin=pinBytes(current),originPin=pinBytes(origin),bankPin=pinBytes(bankDecoded.compressed);
need(current.length===3308492&&origin.length===3308492&&currentPin.sha256===q.current_sha256&&
originPin.git_blob==="3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4"&&bankPin.git_blob==="a169781ac3cfdd59063f2f9428c26fea51e96c16"&&reg.origin_sha256===originPin.sha256,"complete actual current point, unchanged theta0 and BANK bytes");
for(const[name,p]of [["CURRENT.f32",currentPin],["THETA0.f32",originPin],["BANK_ORIGINALS.tar.gz",bankPin]]){
const row=cfg.files.find(x=>x.name===name),path=name==="CURRENT.f32"?reconstructed.point_source_paths.current:"/home/qian-qi/HeptaRuntimeTasks/ndu-j1-local-input-recovery-v1/"+name;
need(row.bytes===p.bytes&&row.sha256===p.sha256&&row.source_path===path,"whole actual native point/data source");}
need(I.pinText(input.rawRoots).git_blob==="4946c4e75e1610fa5ba10e2afbb22fcb1a36cced","original independent full raw-quality evidence");
function sphere(raw,reference,claimed){
 need(raw.length===3308492&&reference.length===raw.length,"all827123 F32 words");
 const a=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),b=new DataView(reference.buffer,reference.byteOffset,reference.byteLength);
 function units(u){const e=(u>>>23)&255,m=u&0x7fffff;if(e===255)throw Error("nonfinite whole checkpoint");const z=e?BigInt(m+0x800000)<<BigInt(e-1):BigInt(m);return u>>>31?-z:z;}
 let squared=0n,changed=0;for(let j=0;j<827123;j++){const u=a.getUint32(j*4,true),v=b.getUint32(j*4,true),d=units(u)-units(v);squared+=d*d;changed+=u!==v;}
 const got={squared_distance:P(R(squared,1n<<298n)),radius_squared:["1","64"],inside:squared<=(1n<<292n),changed_from_origin_words:changed,all827123_shared_words_included:true};
 need(same(got,claimed),"independent exact whole original F32 sphere");return got;
}
const originalSphere=sphere(current,origin,inner.ball_before);need(originalSphere.inside&&same(originalSphere,outer.before_ball),"actual input point remains in original entire theta0 sphere; admission is a distinct property");
function verifySharedAudioBytes(raw,reference,proposal){
need(raw.length===reference.length&&raw.length===3308492,"whole original parameter dimensions for audio subspace");
const a=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),b=new DataView(reference.buffer,reference.byteOffset,reference.byteLength);
const shapes=[["adapter_w",12288],["adapter_b",16],["flow1_w",1408],["flow1_b",32],
["flow2_w",512],["flow2_b",16],["policy_w",110],["policy_b",5]];
for(const[m,d]of[16448,3072,16000,12288].entries())for(const k of["w","b"])shapes.push(["head"+m+"_"+k,d*(k==="w"?16:1)]);
const changed={};let offset=0;
for(const[name,count]of shapes){
let n=0;const stride=name.endsWith("_w")?16:1;
for(let j=0;j<count;j++){const equal=a.getUint32(4*(offset+j),true)===b.getUint32(4*(offset+j),true);
if(!equal){n++;need((name==="head2_w"||name==="head2_b")&&j>=4000*stride&&j<12000*stride,"only shared declared audio coordinates may change");}}
changed[name]=n;offset+=count;
}
const radius=1/512,reserve=sub(sub(R(1,8),R(1,1n<<20n)),R(1,512));
need(offset===827123&&cmp(F(originalSphere.squared_distance),E.mul(reserve,reserve))<0,
"actual rejected expansion supports the fixed F64 inscribed proposal radius");
need(same(proposal.changed_words_by_parameter,changed)&&proposal.checkpoint_sha256===pinBytes(raw).sha256&&
proposal.proposal_created===Object.values(changed).some(x=>x>0)&&proposal.all827123_shared_words_included===true&&
proposal.new_parameters===0&&proposal.trust_radius===radius&&Number.isFinite(proposal.F64_direction_l2)&&
proposal.F64_direction_l2>=0&&proposal.F64_direction_l2<=radius*(1+2**-48)&&proposal.F32_only_after_subspace_update===true&&
proposal.all_nonaudio_and_outside_support_parameters_frozen===true&&proposal.radial_whole_parameter_projection_performed===false,
"independent complete frozen-parameter byte and proposed trust report");
return{shared_subspace_words:136000,changed_words_by_parameter:changed,
all_other_parameter_bytes_frozen:true,full_F32_sphere_checked_separately:true,local_trust_is_F64_proposal_only:true};
}
const candidate=isStep?actual["work/R3_CANDIDATE.f32"]:current,candidatePin=pinBytes(candidate),step=inner.step_report;
const candidateSphere=isStep?sphere(candidate,origin,step.proposal.whole_original_sphere):originalSphere;
need(same(candidateSphere,outer.candidate_ball),"complete proposed/shared point exact sphere");
const verifiedSubspace=isStep?verifySharedAudioBytes(candidate,current,step.proposal):null;
if(isStep)need(same(verifiedSubspace,outer.verified_shared_parameter_subspace),"whole independent audio-only subspace report");
if(isStep)need(inner.candidate_checkpoint_sha256===candidatePin.sha256&&step.candidate_checkpoint_sha256===candidatePin.sha256&&
step.schema==="hepta.r3.integer-anchored-shared-audio-repair.v1"&&step.family===allocationFamily&&step.arm===q.arm&&same(step.scale,q.scale)&&
step.initial_admitted_checkpoint_sha256===reg.common_checkpoint_sha256&&same(step.initial_admitted_beta,["0","1"])&&
step.expansion_checkpoint_sha256===currentPin.sha256&&same(step.expansion_beta,q.beta)&&step.expansion_is_not_an_accepted_incumbent===true&&same(step.candidate_beta,beta),"complete actual proposal at its fixed gate");
else need(step===null&&inner.candidate_checkpoint_sha256===null&&inner.baseline===null&&inner.expansion_cohort===null&&inner.paired_points===null&&inner.next_checkpoint_sha256===q.current_sha256&&same(inner.next_beta,q.beta),"pool phase has no proposal or updated point");
const declared=JSON.parse(cfg.declaration.content),expectedInputs=cfg.files.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256})).sort((a,b)=>a.name.localeCompare(b.name));
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),expectedInputs)&&same(attestation.files,declared.files)&&attestation.whole_files_verified===(isStep?16:15)&&attestation.whole_bytes_verified===declared.total_bytes&&attestation.before_science&&attestation.is_private&&!attestation.cloud_session_claimed&&attestation.provider==="local_heptaruntime"&&attestation.host==="rog","whole actual complete phase input attestation");
need(same(attestation.manifest,I.pinText(cfg.declaration.content))&&attestation.identity.manifest_sha256===I.pinText(cfg.declaration.content).sha256&&resources.identity.code_sha256===I.pinText(cfg.caller.content).sha256&&same(inner.caller_source,I.pinText(cfg.caller.content)),"whole input manifest and native executed caller provenance");
const saved=new Map(outer.staged_whole_preimages.map(x=>[x.path,x]));
need(saved.size===(isStep?26:25)&&outer.staged_postimage_count===(isStep?26:25),"full source and private-input postimage inventory");
for(const row of cfg.files){
 const p=saved.get("inputs/"+row.name);need(p&&p.bytes===row.bytes&&p.sha256===row.sha256,"full actual staged input postimage "+row.name);
 if("content" in row)need(same(p3(p),I.pinText(row.content)),"whole actual inline file Git identity");
}
const sourceBodies={"source/J1_CALLER.py":cfg.caller.content,"source/ROG_CHILD.py":cfg.bootstrap.content,"source/ROG_OUTER.py":request.args[3],"source/FAMILY_REGISTRATION.json":cfg.registration.content,"source/PRIVATE_INPUTS.json":cfg.declaration.content,"source/BACKEND_RECEIPT.json":cfg.backend_receipt.content,"source/ENVELOPE.json":request.stdin};
for(const [path,text] of Object.entries(sourceBodies))need(saved.has(path)&&same(p3(saved.get(path)),I.pinText(text)),"complete executed source postimage "+path);
need(saved.get("source/BASE_TRANSPORT.py")?.git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027"&&same(p3(saved.get("work/hepta-input-attestation.json")),artifactPins["work/hepta-input-attestation.json"])&&saved.get("source/CHILD_LAUNCH.json")?.sha256===resources.launch_contract_sha256,"whole accepted base library, attestation and private launch contract");
const nativeInputs=cfg.files.filter(x=>"source_path" in x);
need(outer.original_source_inputs.length===4&&outer.original_source_inputs[0].git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027","source library and complete native point-specific inputs");
for(const row of nativeInputs){const actualSource=outer.original_source_inputs.find(x=>x.path===row.source_path);need(actualSource&&actualSource.bytes===row.bytes&&actualSource.sha256===row.sha256,"complete native original postimage");}
need(outer.input_count===(isStep?16:15)&&outer.input_bytes===declared.total_bytes&&outer.R3_scientific_registration_sha256===q.registration_sha256&&outer.original_J1_J2_J3_J4_R1_R2_scientific_registrations_changed===false,"same independent study, original J1 remains unchanged");
let before=null,beforeTrees=null,beforeDecoded=null,beforeText=null,beforePin=null,beforeReceiptPin=null;
let expanded=null,expandedTrees=null,expandedDecoded=null,expandedText=null,expandedPin=null,expandedReceiptPin=null,
 expandedInnerPin=null,pointsPin=null,beforeBundle=null,expandedBundle=null,pairCheck=null;
if(isStep){
need(typeof input.acceptedBaselineReceipt==="string"&&typeof input.expansionReceipt==="string"&&
 typeof input.expansionInner==="string"&&pairedRow&&typeof pairedRow.content==="string",
 "complete original admitted and rejected expansion receipts plus paired full input");
const wrapper=JSON.parse(pairedRow.content);
pairCheck=eval("("+pointBuilderSource+")")(wrapper.initial_gzip_base64,input.acceptedBaselineReceipt,
 wrapper.expansion_gzip_base64,input.expansionReceipt,input.expansionInner,I,B,gzipSource);
need(pairCheck.passed&&pairCheck.points_text===pairedRow.content&&same(pairCheck.points_descriptor,q.points)&&
 same(pairCheck.expansion_source,q.expansion_source)&&same(q.points,reg.paired_point_bundles[allocationFamily])&&
 same(q.expansion_source,reg.source_expansions[allocationFamily])&&same(q.baseline,reg.source_initializers[allocationFamily]),
 "complete actual prior point bindings, distinct original admission and same-parameter expansion");
pointsPin=I.pinText(pairedRow.content);beforeReceiptPin=I.pinText(input.acceptedBaselineReceipt);
expandedReceiptPin=I.pinText(input.expansionReceipt);expandedInnerPin=I.pinText(input.expansionInner);
beforeDecoded=decode(wrapper.initial_gzip_base64,4194304,I);beforePin=pinBytes(beforeDecoded.compressed);
beforeText=ascii(beforeDecoded.raw);beforeBundle=JSON.parse(beforeText);
expandedDecoded=decode(wrapper.expansion_gzip_base64,4194304,I);expandedPin=pinBytes(expandedDecoded.compressed);
expandedText=ascii(expandedDecoded.raw);expandedBundle=JSON.parse(expandedText);
need(beforePin.bytes===q.baseline.bytes&&beforePin.sha256===q.baseline.sha256&&
 beforeReceiptPin.sha256===q.baseline.actual_receipt_sha256&&same(inner.baseline,beforePin)&&
 expandedPin.bytes===q.expansion_source.bytes&&expandedPin.sha256===q.expansion_source.sha256&&
 expandedReceiptPin.sha256===q.expansion_source.actual_receipt_sha256&&expandedInnerPin.sha256===q.expansion_source.report_sha256&&
 same(inner.expansion_cohort,expandedPin)&&same(inner.paired_points,pointsPin)&&
 same(p3(saved.get("inputs/R3_POINTS.json")),pointsPin),"all complete original gzip, receipt and staged-wrapper identities");
need(beforeBundle.checkpoint_sha256===reg.common_checkpoint_sha256&&same(beforeBundle.beta,["0","1"])&&
 expandedBundle.checkpoint_sha256===currentPin.sha256&&currentPin.sha256===reg.expansion_checkpoint_sha256&&
 same(expandedBundle.beta,q.beta)&&same(q.beta,["1","64"]),"actual rejected expansion never replaces original theta7 beta0");
beforeTrees=J.compact(beforeBundle.items,allocationFamily);before=J.assess(beforeTrees,q.scale);
expandedTrees=J.compact(expandedBundle.items,allocationFamily);expanded=J.assess(expandedTrees,q.scale);
need(before.eligible&&expanded.domain_failures.length===0&&digest(before)===beforeBundle.assessment_hashes[selectedPrice]&&
 digest(expanded)===expandedBundle.assessment_hashes[selectedPrice]&&
 same(step.original_point_exact_work,before.exact_work)&&same(step.expansion_point_exact_work,expanded.exact_work)&&
 same(step.original_point_counts,{reconstructed_node_laws:24})&&same(step.expansion_point_counts,{reconstructed_node_laws:24}),
 "both complete original recursive assessments independently reconstructed; expansion eligibility not required");
}
function exactF64(value){
 need(Number.isFinite(value),"finite scalar for exact represented-double check");
 const a=new ArrayBuffer(8),d=new DataView(a);d.setFloat64(0,value,true);const u=d.getBigUint64(0,true);
 const exp=Number((u>>52n)&2047n),mantissa=u&((1n<<52n)-1n),n=exp?(1n<<52n)+mantissa:mantissa;
 const power=exp?exp-1075:-1074,sign=u>>63n?-1n:1n;
 return power>=0?R(sign*(n<<BigInt(power))):R(sign*n,1n<<BigInt(-power));
}
function checkNearestActualMargin(value,expected){
 need(Number.isFinite(value)&&Math.abs(value)<=1e10,"physically bounded finite actual PCM MSE margin");
 const a=new ArrayBuffer(8),d=new DataView(a);d.setFloat64(0,value,true);const u=d.getBigUint64(0,true);
 const center=exactF64(value),even=(u&1n)===0n;
 function adjacent(up){
  if(value===0)return R(up?1n:-1n,1n<<1074n);
  const bits=value>0?(up?u+1n:u-1n):(up?u-1n:u+1n);
  d.setBigUint64(0,bits,true);return exactF64(d.getFloat64(0,true));
 }
 const low=E.div(E.add(adjacent(false),center),R(2)),high=E.div(E.add(center,adjacent(true)),R(2));
 need((cmp(expected,low)>0||even&&eq(expected,low))&&(cmp(expected,high)<0||even&&eq(expected,high)),
 "actual rational MSE value correctly rounded to represented binary64, including ties");
 return value;
}

const attempts=inner.method_attempt_counters,observed=inner.evaluation_counts,proxy={initial:8,policy:24,pre_flow:24,post_flow:16,head:144,decode:24,backward:40};
need(same(Object.keys(attempts).sort(),["actual","proxy"])&&same(attempts.proxy,isStep?proxy:{})&&same(outer.method_attempt_counters,attempts),"all actual proposal method attempts");
need(inner.input_validation_codec_decodes===64&&inner.new_encoder_calls===0&&inner.new_encoder_VJP_calls===0&&inner.new_parameter_words===0&&
inner.new_backward_attempts===(isStep?40:0)&&inner.new_optimization_proposals===(isStep?1:0)&&
outer.new_encoder_calls===0&&outer.new_optimization_proposals===(isStep?1:0)&&outer.completed_proxy_model_methods===(isStep?216:0)&&
outer.completed_backward_calls===(isStep?40:0),"no hidden encoder/parameter extension or additional proposal");
if(isStep){
const lin=step.linearization,dual=step.dual;
need(same(lin.calls,proxy)&&lin.schema===step.schema&&lin.family===allocationFamily&&same(lin.scale,q.scale)&&
 lin.shared_subspace_words===136000&&lin.actual_integer_value_anchored===true&&lin.integer_codec_derivative_claimed===false&&
 lin.target_visible_only_to_training_loss===true&&lin.same_native_point_for_both_objectives===true&&
 lin.new_encoder_calls===0&&lin.encoder_VJP_calls===0&&lin.context_records.length===8&&
 same(lin.context_records.map(x=>x.video_id),E.IDS),"shared actual-value anchored24 rows and both objective gradients at one native point");
need(dual.schema===step.schema&&dual.method==="bounded cyclic coordinate dual, all24 rows"&&
 Number.isInteger(dual.completed_sweeps)&&dual.completed_sweeps>=1&&dual.completed_sweeps<=64&&dual.sweep_cap===64&&
 dual.coordinate_bisections===48&&Number.isInteger(dual.chosen_sweep)&&dual.chosen_sweep>=-1&&dual.chosen_sweep<dual.completed_sweeps&&
 dual.rows_removed===0&&same(dual.requested_actual_value_guard_MSE,["1","1"])&&
 dual.strict_infeasibility_proved===false&&dual.actual_feasibility_proved===false&&
 typeof dual.guarded_affine_feasible_estimated==="boolean"&&dual.trust_radius===step.proposal.trust_radius&&
 dual.normalized_Gram.length===24&&dual.normalized_Gram.every(row=>row.length===24&&row.every(Number.isFinite))&&
 ["original_actual_value_offsets","normalized_guarded_offsets","native_MSE_row_scales","normalized_objective_cross",
 "multipliers","scaled_guarded_affine_residuals","native_MSE_affine_residuals","native_MSE_guarded_affine_residuals"]
 .every(key=>dual[key].length===24&&dual[key].every(Number.isFinite))&&
 dual.multipliers.every(x=>x>=0&&x<=2**20)&&dual.native_MSE_row_scales.every(x=>x>0)&&
 Number.isInteger(dual.coordinate_updates)&&dual.coordinate_updates>=1&&dual.coordinate_updates<=1536&&
 Number.isInteger(dual.coordinate_derivative_evaluations)&&dual.coordinate_derivative_evaluations>=dual.coordinate_updates&&
 ["FIXED_SWEEP_CAP","FINITE_MULTIPLIER_RANGE_STOP","ESTIMATED_KKT_TOLERANCE"].includes(dual.stop_reason),
 "all retained finite coordinate-dual estimates; no actual feasibility is inferred");
need(same(Object.keys(lin.gradient_norms).sort(),E.ARMS.slice().sort())&&
 same(Object.keys(lin.objectives).sort(),E.ARMS.slice().sort())&&
 same(Object.keys(step.predicted_objective_gains_at_expansion).sort(),E.ARMS.slice().sort())&&
 Object.values(lin.gradient_norms).every(x=>Number.isFinite(x)&&x>=0)&&
 Object.values(lin.objectives).every(Number.isFinite)&&Object.values(step.predicted_objective_gains_at_expansion).every(Number.isFinite)&&
 lin.constraint_gradient_l2.length===24&&lin.constraint_gradient_l2.every(x=>Number.isFinite(x)&&x>=0)&&
 Number.isFinite(lin.gradient_dot)&&(lin.gradient_cosine_estimated===null||Number.isFinite(lin.gradient_cosine_estimated))&&
 Number.isFinite(lin.NDU_component_orthogonal_to_mean_norm_estimated)&&lin.NDU_component_orthogonal_to_mean_norm_estimated>=0&&
 (lin.NDU_orthogonal_fraction_estimated===null||Number.isFinite(lin.NDU_orthogonal_fraction_estimated)),
 "both finite objective-gradient summaries retained as estimates");
const offsets=[],fees=[R(5,32),R(25,64),R(39,64)];
for(let c=0;c<8;c++){
 const record=lin.context_records[c],tree=expandedTrees[c],item=tree.item;
 const sse=item.leaf_quality.map(row=>E.mul(sub(R(1),F(row[2])),R(16000*65535**2)));
 need(sse.every(v=>v[1]===1n&&v[0]>=0n)&&sse[0][0]<=BigInt(Number.MAX_SAFE_INTEGER)&&
 record.raw_audio_SSE===Number(sse[0][0]),"exact actual full integer PCM SSE and original raw loss "+c);
 const margins=E.L.map(law=>E.div(sub(sse[0],E.sum(tree.masses[law].map((w,j)=>E.mul(w,sse[j])))),R(8000)));
 const phi=tree.joint.map((v,j)=>E.rounded32(sub(v,fees[J.DEPTHS[j]])));
 need(same(record.actual_integer_MSE_margins,margins.map(P))&&record.native_MSE_anchored_values.length===3&&
 record.native_MSE_proxy_margins_unrounded.length===3&&record.native_MSE_proxy_margins_unrounded.every(Number.isFinite)&&
 record.detached_calibration_offsets.length===3&&same(record.laws,E.L)&&record.raw_samples===16000&&record.damage_support===8000,
 "all three exact actual audio margin calibrations "+c);
 for(let j=0;j<3;j++){
  const value=checkNearestActualMargin(record.native_MSE_anchored_values[j],margins[j]);
  need(record.detached_calibration_offsets[j]===value-record.native_MSE_proxy_margins_unrounded[j],
   "reported detached calibration difference "+c+"/"+j);offsets.push(value);
 }
 need(record.objective_terminal_values_anchored===true&&record.objective_law==="fine64_q"&&
 same(record.actual_terminal_Q32,phi.map(P))&&same(record.objective_frozen_actual_leaf_masses,tree.masses.fine64_q.map(P))&&
 same(record.frozen_incumbent_public_classes,item.child_classes)&&
 record.actual_integer_or_new_public_history_derivative_claimed===false&&
 record.conditional_root_rounding_bounds.length===2,"original exact Q32/fine64/public-history anchor "+c);
}
need(same(dual.original_actual_value_offsets,offsets)&&same(outer.integer_value_anchoring_checks,{
 actual_integer_MSE_offsets:offsets,actual_value_rows_checked:24,actual_Q32_terminal_values_checked:56,
 actual_fine64_leaf_masses_checked:56,both_objective_gradient_summaries_present:true,
 finite_dual_is_an_estimate_only:true,native_normalized_row_rescaling_is_not_an_independent_original_A_recomputation:true}),
 "whole24 anchored offsets and exact independently reconstructed calibration report");
need(step.actual_proxy_model_methods===216&&step.actual_proxy_codec_decodes===24&&step.actual_backward_calls===40&&
 lin.context_records.reduce((n,x)=>n+x.conditional_root_rounding_bounds.length,0)===16,
 "40 reverse calls and16 explicitly conditional observed-head rounding records");
}
need(typeof input.outputs["work/R3_AUDIT.json.gz"].base64==="string","whole actual compressed audit");
const auditDecoded=decode(input.outputs["work/R3_AUDIT.json.gz"].base64,16777216,I);
need(same(pinBytes(auditDecoded.compressed),artifactPins["work/R3_AUDIT.json.gz"]),"whole audit with independent CRC and ISIZE");
const auditText=ascii(auditDecoded.raw),audit=JSON.parse(auditText);
need(audit.schema==="hepta.r3.full-audit.v1"&&audit.family===allocationFamily&&audit.phase===q.phase&&same(audit.step_report,step)&&
audit.full_media_bytes_retained===false&&audit.independent_full_media_cold_pending===true&&outer.full_media_cold_verification_pending===true,"complete warm audit without fictitious cold qualification");
function commonResult(){
return{schema:"hepta.r3.completed-probe-independent.v1",passed:true,phase:q.phase,allocation_family:allocationFamily,scale:q.scale,arm:q.arm,probe_id:q.probe_id,native_job:s.job_id,
...(launchProvenance===null?{}:{native_launch_provenance:launchProvenance}),
scientific_status:inner.status,all_output_bytes_received_and_verified:true,artifact_count:manifest.files.length,artifact_total_bytes:manifest.files.reduce((n,x)=>n+x.bytes,0),
artifact_pins:artifactPins,request:I.pinText(input.request),outer:I.pinText(input.outer),manifest:I.pinText(input.manifest),inner:artifactPins["work/R3_RESULT.json"],
current:currentPin,origin:originPin,bank:bankPin,candidate:isStep?candidatePin:null,candidate_beta:beta,whole_original_sphere:originalSphere,candidate_sphere:candidateSphere,verified_shared_parameter_subspace:verifiedSubspace,
cohort_gzip:withCohort?artifactPins["work/R3_COHORT.json.gz"]:null,audit_gzip:artifactPins["work/R3_AUDIT.json.gz"],audit_decoded:I.pinText(auditText),
accepted_before_cohort:beforePin,accepted_before_receipt:beforeReceiptPin,
expansion_cohort:expandedPin,expansion_receipt:expandedReceiptPin,expansion_inner:expandedInnerPin,paired_points:pointsPin,
original_admitted_checkpoint_sha256:reg.common_checkpoint_sha256,current_is_expansion_not_incumbent:isStep,
actual_point_exact_math:isStep?{original:before.exact_work,expansion:expanded.exact_work}:null,actual_counts:attempts,
actual_resources:{caller_cpu_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,caller_peak_rss_bytes:inner.peak_process_rss_bytes,
outer_wall_seconds:outer.whole_outer_wall_seconds,outer_peak_rss_bytes:outer.outer_peak_process_rss_bytes,no_sum_of_individual_RSS_peaks:true},
source_scope:{math:I.pinText(mathSource),gzip:I.pinText(gzipSource),adapter:I.pinText(adapterSource),builder:I.pinText(phaseBuilderSource),
mathematical_primitive_bodies_unchanged:true,only_gzip_base64_scan_uses_qualified_linear_validator:true,
point_builder:I.pinText(pointBuilderSource),binary_helper:I.pinText(binaryHelperSource),
core:"27a83e4f1de683f6315143cc554983ebfd31b722",caller:"8353e6e02519ed20360930ea549d5424b5757c9e",outer:"b6abc546b56bf175ea0943ebd0798bbea1f9aac0",registration:"2f4de0b0678e831e2f89944071cbaca75b8d1e04"},
native_executions:0,model_calls:0,H_calls:0,refs_changed:0,new_R3_full_media_cold_verified:false,locked_EVAL_actual_verified:false,
prior_receipt_authenticity_scope:isStep?"Both whole original admitted and rejected expansion qualification/inner receipts are hash-bound and complete gzip points independently replayed. ROOT authenticates their original H provenance. All four new probes are independent; expansion is not an admitted update.":"ROOT authenticates the actual complete source candidate receipt externally; this checker binds full current bytes and the registered opposite-family origin structure.",
scope:"Complete actual phase transport, full F32 spheres, independent exact original seven-leaf laws and recursive objectives, all actual eligibility and acceptance gates. No new model execution, global optimum, encoder training or unperformed independent full-media decode is claimed."};}
if(!withCohort){
need(isStep&&inner.status==="F32_BALL_REJECT"&&!candidateSphere.inside&&step.accepted===false&&
step.actual_candidate_evaluation_completed===false&&inner.logical_eligible===false&&outer.logical_eligible===false&&hf.logical_eligible===false&&
outer.accepted===false&&observed===null&&same(inner.price_family,[])&&same(audit.contexts,[])&&same(audit.price_family,[])&&
same(attempts.actual,{})&&same(inner.residual_quality_attempts,{quality_attempts:0})&&outer.completed_actual_model_methods===0&&
inner.next_checkpoint_sha256===reg.common_checkpoint_sha256&&step.next_checkpoint_sha256===reg.common_checkpoint_sha256&&outer.next_checkpoint_sha256===reg.common_checkpoint_sha256&&
same(inner.next_beta,["0","1"])&&same(step.next_beta,["0","1"])&&same(outer.next_beta,["0","1"]),"complete actual F32 rejection retains old accepted point and full proposal, without fabricated evaluation");
need(same(outer.verification_only_exact_math,[{kind:"original_admitted_selected_price",...before.exact_work},
{kind:"actual_rejected_expansion_selected_price",...expanded.exact_work}]),"separate two-point original-engine verification work");
return{...commonResult(),logical_eligible:false,accepted:false,candidate_assessment_completed:false,scientific_rejection_reasons:["F32_BALL"],
next_checkpoint_sha256:reg.common_checkpoint_sha256,next_beta:["0","1"],accepted_next_cohort:beforePin,accepted_next_source_receipt_sha256:q.baseline.actual_receipt_sha256,
prices:[],attribution:[],completed_model_methods:0,actual_native_exact_math:Object.fromEntries(Object.keys(before.exact_work).map(k=>[k,before.exact_work[k]+expanded.exact_work[k]])),full_exact_checks:E.counters(),
gzip:{bank:{crc32:bankDecoded.crc32,blocks:bankDecoded.blocks,bytes:bankDecoded.raw.length},audit:{crc32:auditDecoded.crc32,blocks:auditDecoded.blocks,bytes:auditDecoded.raw.length},
accepted_before:{crc32:beforeDecoded.crc32,blocks:beforeDecoded.blocks,bytes:beforeDecoded.raw.length},
expansion:{crc32:expandedDecoded.crc32,blocks:expandedDecoded.blocks,bytes:expandedDecoded.raw.length}}};}
need(candidateSphere.inside&&typeof input.outputs["work/R3_COHORT.json.gz"].base64==="string","complete actual inside-sphere evaluated candidate");
const cohortDecoded=decode(input.outputs["work/R3_COHORT.json.gz"].base64,4194304,I);
need(same(pinBytes(cohortDecoded.compressed),artifactPins["work/R3_COHORT.json.gz"]),"whole actual cohort CRC/ISIZE and bytes");
const cohortText=ascii(cohortDecoded.raw),cohort=JSON.parse(cohortText);
need(cohort.schema==="hepta.r1.seven-leaf-baseline.v1"&&cohort.family===allocationFamily&&same(cohort.beta,beta)&&
cohort.checkpoint_sha256===candidatePin.sha256&&same(cohort.context_ids,E.IDS)&&same(cohort.price_grid,E.SCALES)&&
cohort.assessment_hashes.length===3&&cohort.new_encoder_calls===0&&cohort.full_media_cold_pending===true,"whole proposed point cohort, distinct from the retained old point");
const trees=J.compact(cohort.items,allocationFamily),auditValidation=J.verifyAudit(trees,audit,rawRoots.rows,["1","1"]);
const rawByID=new Map(rawRoots.rows.filter(x=>x.split==="train").map(x=>[x.video_id,x])),stats=[];
for(const t of trees){
const raw=rawByID.get(t.item.video_id);need(raw,"actual original raw TRAIN context");
for(let mode=0;mode<4;mode++){
const path="originals/packets/"+String(raw.index).padStart(2,"0")+"/inputs."+["text.txt","image.png","audio.wav","video.avi"][mode],
original=rawRoots.raw_files.find(x=>x.path===path),p=t.item.residual_ledger[mode];
need(original&&p.bytes===original.bytes&&p.sha256===original.sha256,"actual root bytes independently tied to literal original");
}
const ledger=t.item.residual_ledger,positive=cmp(F(beta),R(0))>0;
need(positive&&ledger.every((v,i)=>i%4!==0||v.head_calls===0&&v.changed_integer_coordinates===0&&v.integer_delta_square_sum===0&&v.primitive_emit_calls===0),"text copied; this finite candidate/pool gate is positive");
stats.push({counters:t.item.actual_counters,payload_instance_bytes:ledger.reduce((n,x)=>n+x.bytes,0),
changed_integer_coordinates:ledger.reduce((n,x)=>n+x.changed_integer_coordinates,0),changed_payload_instances:ledger.filter((x,i)=>i>=4&&!x.reused_input_bytes).length,
reused_payload_instances:ledger.filter((x,i)=>i>=4&&x.reused_input_bytes).length,
positive_beta_integer_noop_head_calls:ledger.reduce((n,x,i)=>n+(i>=4&&x.reused_input_bytes?x.head_calls:0),0),
zero_beta:false,actual_changed_byte_count_not_computed_here:true});
}
need(same(stats,outer.per_context_media_ledger_summary),"entire actual integer-change/reuse/head-call decomposition");
const total=Object.fromEntries(Object.keys(stats[0].counters).map(k=>[k,stats.reduce((n,x)=>n+x.counters[k],0)]));total.pre_flow+=96;
need(same(observed.actual_counts,total)&&Object.keys(attempts.actual).every(k=>k in total)&&Object.entries(total).every(([k,v])=>(attempts.actual[k]??0)===v)&&
same(outer.completed_actual_calls,total)&&observed.production_model_methods===248&&observed.extra_vertex_model_methods===96&&
observed.completed_model_methods===344&&outer.completed_actual_model_methods===344&&observed.actual_quality_calls===224&&
observed.reconstructed_actual_actor_records===96&&inner.input_validation_codec_decodes===64&&same(inner.residual_quality_attempts,{quality_attempts:224}),"all complete positive-gate actual methods and codec work, including integer no-ops");
const childClasses=new Set(cohort.items.flatMap(x=>x.child_classes)),rootClasses=new Set(cohort.items.map(x=>x.root_class));
const grouping={root_classes:rootClasses.size,child_classes:childClasses.size,physical_child_branches:16,physical_leaves:56,
alias_branches_retained:16-childClasses.size,class_sizes:Array.from({length:childClasses.size},(_,j)=>cohort.items.reduce((n,x)=>n+x.child_classes.filter(k=>k===j).length,0))};
need(grouping.root_classes===8&&grouping.child_classes>=8&&grouping.child_classes<=16&&same(observed.public_grouping,grouping)&&same(outer.public_grouping,grouping),"all actual post-output public aliases and physical branches retained");
need(same(inner.raw_input_quality,cohort.items.map(x=>x.leaf_quality[0]))&&inner.price_family.length===3&&audit.price_family.length===3&&outer.price_family_eligibility.length===3,"all original quality floors and full preregistered price grid");
function summary(a){return{eligible:a.eligible,domain_failure_count:a.domain_failures.length,
all96_raw_restoration_floors_pass:a.all96_raw_restoration_floors_pass,
all_control_states_distinct_at_every_node:a.all_control_states_distinct_at_every_node,fee_profile:a.fee_profile,
profiles:Object.fromEntries(Object.entries(a.laws).map(([law,row])=>[law,Object.fromEntries(Object.entries(row.profiles).map(([arm,v])=>[arm,v.available?{available:true,interval:v.interval}:{available:false}]))])),
whole_assessment_sha256:digest(a)};}
const family=[],prices=[],attribution=[];
for(let n=0;n<3;n++){
const scale=E.SCALES[n],assessment=J.assess(trees,scale),entry={scale,assessment};
need(same(entry,audit.price_family[n])&&cohort.assessment_hashes[n]===digest(assessment)&&same(inner.price_family[n],{scale,assessment:summary(assessment)}),"entire original global mean/NDU and actual summary independently reproduced");
const fees=[10,25,39].map(x=>E.mul(R(x,64),F(scale))),expectedFees={},qualityAndFees={};
for(const law of E.L){
const expectedFee=E.div(E.sum(trees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,fees[J.DEPTHS[j]]))))),R(8)),
expectedGross=E.div(E.sum(trees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,t.joint[j]))))),R(8));
expectedFees[law]=P(expectedFee);
qualityAndFees[law]={expected_joint_quality:P(expectedGross),expected_fee:P(expectedFee),expected_unrounded_net:P(E.sub(expectedGross,expectedFee)),
expected_modality_quality:assessment.laws[law].quality.map(x=>({context:x.context,mode:x.mode,expected:x.expected,raw_input_floor:x.raw_input_floor,passed:x.passed}))};
}
const gate={scale,eligible:assessment.eligible,domain_failures:assessment.domain_failures.length,
all96_quality:assessment.all96_raw_restoration_floors_pass,controls_distinct:assessment.all_control_states_distinct_at_every_node,expected_fees:expectedFees};
need(same(gate,outer.price_family_eligibility[n]),"all outer qualification gates and expected fees reproduced without assuming success");
family.push(entry);
prices.push({scale,assessment_sha256:digest(assessment),eligible:assessment.eligible,domain_failure_count:assessment.domain_failures.length,
quality_passed:Object.values(assessment.laws).reduce((n,x)=>n+x.quality.filter(y=>y.passed).length,0),
laws:Object.fromEntries(E.L.map(law=>[law,{mean:assessment.laws[law].profiles.mean.interval??null,NDU:assessment.laws[law].profiles.implicit_cubic_q8over9.interval??null}])),exact_work:assessment.exact_work});
attribution.push({scale,quality_and_fees:qualityAndFees,
changed_integer_coordinates:stats.reduce((n,x)=>n+x.changed_integer_coordinates,0),changed_payload_instances:stats.reduce((n,x)=>n+x.changed_payload_instances,0),
positive_changed_byte_count_unmeasured:true,literal_reuse_instances:stats.reduce((n,x)=>n+x.reused_payload_instances,0),numeric_head_calls:total.head,
positive_beta_integer_noop_head_calls:stats.reduce((n,x)=>n+x.positive_beta_integer_noop_head_calls,0),
zero_beta_literal_reuse:false,objective_gain_alone_is_not_media_generation_gain:true});
}
const nativeMath=Object.fromEntries(["inverse_calls","inverse_comparisons","local_evaluations"].map(k=>[k,family[0].assessment.exact_work[k]+family.reduce((n,x)=>n+x.assessment.exact_work[k],0)]));
need(same(nativeMath,observed.all_exact_math_calls),"source direct-price1 plus three compact reconstructions exact work");
const verificationWork=[...(isStep?[{kind:"original_admitted_selected_price",...before.exact_work},
{kind:"actual_rejected_expansion_selected_price",...expanded.exact_work}]:[]),...family.map(x=>({kind:"candidate_price",scale:x.scale,...x.assessment.exact_work}))];
need(same(verificationWork,outer.verification_only_exact_math),"separately reported exact-engine outer verification work");
const after=family[selectedPrice].assessment,eligible=family.every(row=>row.assessment.eligible);
need(inner.logical_eligible===eligible&&outer.logical_eligible===eligible&&hf.logical_eligible===eligible,"actual qualification remains separate from complete transport");
function pointAttribution(list,scale){
 const fees=[R(5,32),R(25,64),R(39,64)].map(v=>E.mul(v,F(scale)));
 return Object.fromEntries(E.L.map(law=>{
  let gross=R(0),fee=R(0),audio=R(0);
  for(const t of list){
   gross=E.add(gross,E.div(E.sum(t.masses[law].map((w,j)=>E.mul(w,t.joint[j]))),R(8)));
   fee=E.add(fee,E.div(E.sum(t.masses[law].map((w,j)=>E.mul(w,fees[J.DEPTHS[j]]))),R(8)));
   audio=E.add(audio,E.div(E.sum(t.masses[law].map((w,j)=>E.mul(w,F(t.item.leaf_quality[j][2])))),R(8)));
  }
  return [law,{gross:P(gross),fee:P(fee),audio_quality:P(audio)}];
 }));
}
function attributionDifference(left,right){
 return Object.fromEntries(E.L.map(law=>[law,Object.fromEntries(["gross","fee","audio_quality"].map(key=>
 [key,P(sub(F(left[law][key]),F(right[law][key])))]))]));
}
function actualPublicComparison(left,right){
 need(left.length===8&&right.length===8,"all original actual public context pairs");
 const keys=["public_history_changes","state_word_changes","policy_word_changes","feedback_word_changes",
 "pre_state_word_changes","allocation_changes"],totals=Object.fromEntries(keys.map(k=>[k,0])),contexts=[];
 function changed(a,b,n){
  need(typeof a==="string"&&typeof b==="string"&&a.length===8*n&&b.length===8*n&&
   /^[0-9a-f]+$/.test(a)&&/^[0-9a-f]+$/.test(b),"complete original public word fields");
  let count=0;for(let j=0;j<a.length;j+=8)count+=a.slice(j,j+8)!==b.slice(j,j+8);return count;
 }
 for(let c=0;c<8;c++){
  const a=left[c],b=right[c],row=Object.fromEntries(keys.map(k=>[k,0]));
  need(a.video_id===b.video_id&&a.video_id===E.IDS[c],"same fixed ordered public context");
  for(let j=0;j<3;j++){
   row.public_history_changes+=a.nodes[j].public_history_sha256!==b.nodes[j].public_history_sha256;
   row.state_word_changes+=changed(a.nodes[j].state_f32_hex,b.nodes[j].state_f32_hex,16);
   row.policy_word_changes+=changed(a.nodes[j].policy_f32_hex,b.nodes[j].policy_f32_hex,5);
   row.pre_state_word_changes+=changed(a.controls[j].pre_state_f32_hex,b.controls[j].pre_state_f32_hex,16);
   row.allocation_changes+=!same(a.allocations[j],b.allocations[j]);
  }
  for(let j=0;j<2;j++)row.feedback_word_changes+=changed(a.child_feedback_f32_hex[j],b.child_feedback_f32_hex[j],16);
  for(const k of keys)totals[k]+=row[k];contexts.push({video_id:a.video_id,...row});
 }
 return{totals,contexts,scope:"Actual pointwise fields only; future state stability is not assumed."};
}

let accepted=false,improvement=null,objectiveComparison=null,grossChange=null,mediaImproved=null,detailedAttribution=null;
if(isStep){
const oldProfiles=Object.fromEntries(E.ARMS.map(a=>[a,before.laws.fine64_q.profiles[a]])),
expandedProfiles=Object.fromEntries(E.ARMS.map(a=>[a,expanded.laws.fine64_q.profiles[a]])),
newProfiles=Object.fromEntries(E.ARMS.map(a=>[a,after.laws.fine64_q.profiles[a]]));
if(after.domain_failures.length===0){need(newProfiles[q.arm].available===true,"whole requested objective");improvement=sub(F(newProfiles[q.arm].interval[0]),F(oldProfiles[q.arm].interval[1]));}
grossChange=Object.fromEntries(E.L.map(law=>{
const old=E.div(E.sum(beforeTrees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,t.joint[j]))))),R(8));
const now=E.div(E.sum(trees.map(t=>E.sum(t.masses[law].map((w,j)=>E.mul(w,t.joint[j]))))),R(8));
return[law,P(sub(now,old))];}));
const changed=stats.reduce((n,x)=>n+x.changed_integer_coordinates,0);
mediaImproved=changed>0&&cmp(F(grossChange.fine64_q),R(0))>0;
accepted=eligible&&improvement!==null&&cmp(improvement,R(1,1n<<32n))>0&&mediaImproved;
need(same(step.gross_joint_quality_change,grossChange)&&same(outer.actual_gross_quality_change,grossChange)&&
step.actual_changed_integer_coordinate_occurrences===changed&&outer.actual_changed_integer_coordinate_occurrences===changed&&
step.actual_media_improved===mediaImproved&&outer.actual_media_improved===mediaImproved&&
same(step.strict_gross_margin,["0","1"]),
"independent exact gross media improvement is required separately from fee and objective gains");
need(inner.status===(accepted?"ACCEPT":"HOLD")&&step.status===inner.status&&step.accepted===accepted&&step.actual_all_three_prices_eligible===eligible&&
step.actual_candidate_evaluation_completed===true&&same(step.strict_objective_margin,["1","4294967296"])&&same(step.objective_improvement_lower,improvement===null?null:P(improvement))&&
same(step.baseline_objectives,oldProfiles)&&same(step.expansion_objectives,expandedProfiles)&&same(step.candidate_objectives,newProfiles),"independent exact full-objective strict acceptance or HOLD");
need(step.new_encoder_calls===0&&step.new_encoder_VJP_calls===0&&step.new_parameter_words===0&&step.inference_target_free===true&&
 step.EVAL_used_for_proposal_or_acceptance===false&&step.targets_only_in_training_loss_and_separate_scoring===true&&
 step.actual_integer_derivative_claimed===false&&step.first_generation_supported===false&&
 same(step.additional_attribution_actor_records,{reconstructed_node_laws:24})&&
 step.gross_media_gain_not_equated_to_fee_or_public_partition_gain===true&&step.old_R1_and_R2_registrations_changed===false,
 "actual TRAIN-only shared-head repair, separate media, fee and public-information scope");
const oldAttr=pointAttribution(beforeTrees,q.scale),expandedAttr=pointAttribution(expandedTrees,q.scale),
 newAttr=pointAttribution(trees,q.scale),fromOld=attributionDifference(newAttr,oldAttr),
 fromExpansion=attributionDifference(newAttr,expandedAttr),publicChanges=actualPublicComparison(expandedBundle.items,cohort.items);
need(same(step.original_attribution,oldAttr)&&same(step.expansion_attribution,expandedAttr)&&same(step.candidate_attribution,newAttr)&&
 same(step.actual_changes_from_original,fromOld)&&same(step.actual_changes_from_rejected_expansion,fromExpansion)&&
 same(outer.actual_changes_from_original,fromOld)&&same(outer.actual_changes_from_rejected_expansion,fromExpansion)&&
 same(step.attribution_price,q.scale)&&step.other_registered_fee_scales_are_linear===true&&
 same(step.public_field_comparison,publicChanges)&&same(outer.public_field_comparison,publicChanges),
 "all exact actual gross/audio/fee contributions and public field changes independently reconstructed");
detailedAttribution={original:oldAttr,rejected_expansion:expandedAttr,candidate:newAttr,
 changes_from_original:fromOld,changes_from_rejected_expansion:fromExpansion,public_field_changes:publicChanges};
objectiveComparison={selected_arm:q.arm,selected_scale:q.scale,accepted_before:oldProfiles,
 rejected_expansion:expandedProfiles,candidate:newProfiles,
 improvement_lower:improvement===null?null:P(improvement),required_strict_margin:["1","4294967296"],actual_candidate_eligible:eligible};
}
const nextSHA=isStep?(accepted?candidatePin.sha256:reg.common_checkpoint_sha256):currentPin.sha256,
nextBeta=isStep?(accepted?beta:["0","1"]):q.beta;
need(outer.accepted===accepted&&inner.next_checkpoint_sha256===nextSHA&&outer.next_checkpoint_sha256===nextSHA&&same(inner.next_beta,nextBeta)&&same(outer.next_beta,nextBeta)&&
(!isStep||step.next_checkpoint_sha256===nextSHA&&same(step.next_beta,nextBeta)),"only exact accepted update advances theta/beta; HOLD returns original admission, never expansion; pool cannot update");
const failures=[];
if(family.some(x=>x.assessment.domain_failures.length))failures.push("ACTUAL_PAYOFF_DOMAIN");
if(family.some(x=>!x.assessment.all96_raw_restoration_floors_pass))failures.push("ACTUAL_96_QUALITY");
if(family.some(x=>!x.assessment.all_control_states_distinct_at_every_node))failures.push("ACTUAL_CONTROL_DISTINCT");
if(isStep&&(improvement===null||cmp(improvement,R(1,1n<<32n))<=0))failures.push("NO_STRICT_OWN_OBJECTIVE_GAIN");
if(isStep&&!mediaImproved)failures.push("NO_STRICT_GROSS_MEDIA_IMPROVEMENT");
return{...commonResult(),logical_eligible:eligible,accepted,candidate_assessment_completed:true,scientific_rejection_reasons:failures,
next_checkpoint_sha256:nextSHA,next_beta:nextBeta,
accepted_next_cohort:isStep?(accepted?artifactPins["work/R3_COHORT.json.gz"]:beforePin):null,
accepted_next_source_receipt_sha256:isStep&&!accepted?q.baseline.actual_receipt_sha256:null,
cohort_decoded:I.pinText(cohortText),accepted_before_decoded:beforeText?I.pinText(beforeText):null,
expansion_decoded:expandedText?I.pinText(expandedText):null,
gzip:{bank:{crc32:bankDecoded.crc32,blocks:bankDecoded.blocks,bytes:bankDecoded.raw.length},
cohort:{crc32:cohortDecoded.crc32,blocks:cohortDecoded.blocks,bytes:cohortDecoded.raw.length},
audit:{crc32:auditDecoded.crc32,blocks:auditDecoded.blocks,bytes:auditDecoded.raw.length},
accepted_before:beforeDecoded?{crc32:beforeDecoded.crc32,blocks:beforeDecoded.blocks,bytes:beforeDecoded.raw.length}:null,
expansion:expandedDecoded?{crc32:expandedDecoded.crc32,blocks:expandedDecoded.blocks,bytes:expandedDecoded.raw.length}:null},
prices,objective_comparison:objectiveComparison,actual_gross_quality_change:grossChange,actual_media_improved:mediaImproved,attribution,two_point_attribution:detailedAttribution,per_context_media_ledger_summary:stats,public_grouping:grouping,
audit_structural_check:auditValidation,full_exact_checks:E.counters(),completed_model_methods:344,actual_native_exact_math:nativeMath};
}
