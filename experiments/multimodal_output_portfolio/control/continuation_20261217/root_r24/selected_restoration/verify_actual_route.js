function verifyJ2CompletedRoute(input,I,mathSource,gzipSource,adapterSource){
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"||I.pinText(gzipSource).git_blob!=="12e222b5b90ed8907c64b1f09ef0d65212f96904"||I.pinText(adapterSource).git_blob!=="aaf813a7d9b1ec985d93a74096bfc5412e8969cb")throw Error("whole fixed exact math, gzip and route adapter");
const J=eval("("+adapterSource+")")(I,mathSource),E=J.E,{need,same,R,F,P,sub,cmp,eq,digest}=E,decode=eval("("+gzipSource+")");
const request=JSON.parse(input.request),cfg=JSON.parse(request.stdin),s=JSON.parse(input.status),ho=JSON.parse(input.houtput),outer=JSON.parse(input.outer),manifest=JSON.parse(input.manifest),rawRoots=JSON.parse(input.rawRoots),launch=JSON.parse(input.launch);
const requestPins={identity:"89be1ea1628cac4b4c4a0c82abfdea1d0a424ca6",selected_overwrite:"9fbf6e5107f4c4449f1b3decf94b6f71eddc535c",selected_residual_quarter:"8fea688ddff729678741047818966ec6f9d42d51",numeric_identity_text_head:"035b40e516f535a477d7b65b4210651608eee5b3"};
const route=cfg.route,routeIndex=Object.keys(requestPins).indexOf(route);
need(routeIndex>=0&&I.pinText(input.request).git_blob===requestPins[route],"one full fixed route native request");
const q=JSON.parse(cfg.files.find(x=>x.name==="J2_REQUEST.json").content),reg=JSON.parse(cfg.registration.content);
const oldDecoded=decode(input.priorBaselineBase64,4194304,I),unbase64=oldDecoded.unbase64;
function binary64(text,cap){need(typeof text==="string"&&text.length%4===0&&text.length<=4*Math.ceil(cap/3),"bounded canonical binary base64");const chunks=[];let size=0;for(let i=0;i<text.length;i+=65536){const part=text.slice(i,i+65536);if(i+65536<text.length)need(!part.includes("="),"padding only at whole end");const b=unbase64(part,cap);size+=b.length;need(size<=cap,"whole binary cap");chunks.push(b);}const out=new Uint8Array(size);let at=0;for(const b of chunks){out.set(b,at);at+=b.length;}return out;}
function ascii(bytes){need(bytes.every(x=>x<128),"canonical ASCII scientific JSON");let s="";for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));return s;}
function pinBytes(a){const prefix=I.utf8("blob "+a.length+"\0"),all=new Uint8Array(prefix.length+a.length);all.set(prefix);all.set(a,prefix.length);return {bytes:a.length,sha256:I.sha256(a),git_blob:I.sha1(all)};}
function p3(x){return {bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob};}
const actual={};
for(const [path,v] of Object.entries(input.outputs)){
 need(v&&typeof v==="object"&&(Object.keys(v).join()==="text"||Object.keys(v).join()==="base64"),"one whole raw output representation");
 actual[path]="text" in v?I.utf8(v.text):binary64(v.base64,4194304);
}
const outputPaths=["J2_CHILD.stdout","J2_CHILD.stderr","work/hepta-input-attestation.json","work/hepta-process-resources.json","work/J2_COHORT.json.gz","work/J2_AUDIT.json.gz","work/J2_RESULT.json"];
need(same(Object.keys(actual).sort(),outputPaths.slice().sort())&&same(manifest.files.map(x=>x.path).sort(),outputPaths.slice().sort()),"all seven complete original J2 outputs");
const artifactPins={};
for(const row of manifest.files){const p=pinBytes(actual[row.path]);need(same(p,p3(row)),"whole original artifact "+row.path);artifactPins[row.path]=p;}
need(artifactPins["work/J2_COHORT.json.gz"].bytes<=262144&&artifactPins["work/J2_AUDIT.json.gz"].bytes<=2097152&&artifactPins["work/J2_RESULT.json"].bytes<=1048576,"same unchanged individual science output caps");
const readText=path=>ascii(actual[path]),inner=JSON.parse(readText("work/J2_RESULT.json")),resources=JSON.parse(readText("work/hepta-process-resources.json")),attestation=JSON.parse(readText("work/hepta-input-attestation.json"));
need(I.pinText(request.args[3]).git_blob==="549c027c658ea7c0b947ec5f4174fa52e3a7c6f2"&&request.args[4]===I.pinText(request.stdin).sha256&&same(request.args.slice(0,3),["-I","-B","-c"]),"reviewed same J2 outer and exact whole envelope");
need(cfg.schema==="hepta.J2.rog-forward-envelope.v1"&&cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-restoration-snapshot-v1-"+String(routeIndex).padStart(2,"0")&&cfg.owning_task==="ndu-j2-"+route.replace(/_/g,"-")+"-v1","separate fixed restoration route identity");
need(q.schema==="hepta.j2.forward-request.v1"&&q.family_id==="J2_selected_restore_snapshot_v1"&&q.task_kind==="restoration_completed4"&&q.split==="train"&&q.route===route&&same(q.price_grid,E.SCALES),"same actual fixed scientific study");
need(I.pinText(cfg.registration.content).git_blob==="7f6c06fb22a9cdd59512bfd9ca1bdd982059109e"&&q.registration_sha256===I.pinText(cfg.registration.content).sha256&&same(reg.route_parameters,J.ROUTES),"whole immutable J2 registration");
need(I.pinText(cfg.caller.content).git_blob==="b84f782af6667c5a352fd30288e1f5057972b38b"&&I.pinText(cfg.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a"&&I.pinText(cfg.backend_receipt.content).git_blob==="6bafb11743d2216576a93b53a6736a0044066cc8","same reviewed caller/bootstrap and actual qualified backend");
const fixed={"neural_media_codecs.py":"1e6ede5207f0a41ab642e5d551460e025e1b5f97","neural_media_model.py":"281650ab9c84f747bf87d44b771c5837e12ae51b","actual_ndu_assessment.py":"496220f29ebef58f818ae9a0331ce38c8f664295","joint_core.py":"7df2baa1e8daac7fb930845b40462c78b96fcb2e","ENCODER_ACTUAL.json":"d43d32b08b4043cf9b0917f7a477cf4fc61aa946","J1_LOADER.py":"ca73850f68c5376e256ae06c2db56c0aa76d4ce4","selected_restore_core.py":"2be8759629d71968068dab975ae034ed01e9678c","J1_BASELINE_RECEIPT.json":"21a9d09d1f2aaba69d69ff245a34545504996bae","J2_REGISTRATION.json":"7f6c06fb22a9cdd59512bfd9ca1bdd982059109e"};
for(const [name,p] of Object.entries(fixed)){const row=cfg.files.find(x=>x.name===name);need(row&&I.pinText(row.content).git_blob===p&&row.bytes===I.pinText(row.content).bytes&&row.sha256===I.pinText(row.content).sha256,"whole original source/data "+name);}
need(cfg.files.length===14&&new Set(cfg.files.map(x=>x.name)).size===14&&cfg.files.reduce((n,x)=>n+x.bytes,0)<=8388608,"same bounded complete private input set");
need(request.host==="rog"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===120&&request.idempotency_key==="ndu-j2-rog-forward-v1-"+I.pinText(request.stdin).sha256.slice(0,24),"same outer limits and original unique key");
need(s.state==="succeeded"&&s.exit_code===0&&s.output_complete&&s.output_durable&&s.terminal_publication_confirmed&&!s.timed_out&&!s.cancelled&&!s.automatic_retry&&ho.job_id===s.job_id,"actual complete native terminal");
for(const name of ["stdout","stderr"]){
 const v=ho[name],bytes=I.utf8(v.text);
 need(v.offset===0&&v.eof&&v.next_offset===v.size&&v.size===bytes.length&&v.bytes_hex===Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join(""),"whole H channel");
 need(s.log_synced[name]&&!s.log_truncated[name]&&s.log_errors[name]===null&&s.log_bytes[name].seen===s.log_bytes[name].stored&&s.log_bytes[name].stored===bytes.length,"complete synchronized H log");
}
need(ho.stdout.text.trim().split("\n").length===1,"one complete final outer publication");
const hf=JSON.parse(ho.stdout.text);
need(hf.schema==="hepta-j2-rog-route-run-v1"&&hf.status==="J2_ROUTE_COMPLETE"&&hf.exit_code===0&&hf.science_completed&&hf.transport_complete&&hf.whole_output_readback&&same(p3(hf.result),I.pinText(input.outer))&&same(p3(hf.manifest),I.pinText(input.manifest)),"actual outer completion and whole original pins");
need(manifest.schema==="hepta-j2-rog-output-manifest-v1"&&same(p3(manifest.result),I.pinText(input.outer))&&manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.transport_complete&&manifest.route===route&&manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce,"same immutable complete route output manifest");
need(outer.schema==="hepta-j2-rog-route-run-v1"&&outer.route===route&&outer.science_completed&&outer.transport_complete&&outer.status==="J2_ROUTE_COMPLETE"&&outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&outer.retained_output_errors.length===0&&outer.science_entry_attempts===1&&outer.commands.length===1,"one complete original J2 child and full input postimages");
need(same(outer.retained_output_files,manifest.files)&&outer.retry_performed===false&&outer.local_only&&outer.provider==="local_heptaruntime"&&outer.host==="rog","complete actual local provenance without retry");
const command=outer.commands[0];
need(command.returncode===0&&command.reaped&&!command.timed_out&&!command.output_limit_exceeded&&command.issue===null&&command.timeout_seconds===60&&command.label==="J2_CHILD"&&command.cwd===cfg.root+"/work","one owned bounded child completion");
need(same(command.argv,[cfg.python.requested,"-I","-B",cfg.root+"/source/ROG_CHILD.py",cfg.root+"/source/J1_CALLER.py"]),"exact original interpreter/bootstrap/caller chain");
need(same(p3(command.stdout),artifactPins["J2_CHILD.stdout"])&&same(p3(command.stderr),artifactPins["J2_CHILD.stderr"]),"whole actual child channels");
const childFinal=JSON.parse(readText("J2_CHILD.stdout").trim());
need(readText("J2_CHILD.stdout").trim().split("\n").length===1&&childFinal.schema==="hepta.j2.private-forward.v1"&&childFinal.exit_code===0&&childFinal.science_completed&&childFinal.status==="ROUTE_COMPLETE"&&childFinal.all_whole_readback&&same(childFinal,outer.final_caller_message),"nested actual whole completion");
need(childFinal.artifacts.length===3&&same(childFinal.artifacts.map(x=>x.name).sort(),["J2_COHORT.json.gz","J2_AUDIT.json.gz","J2_RESULT.json"].sort()),"exact full child science artifact inventory");
need(childFinal.artifacts.every(x=>x.whole_readback&&same({bytes:x.bytes,sha256:x.sha256},{bytes:artifactPins["work/"+x.name].bytes,sha256:artifactPins["work/"+x.name].sha256})),"whole actual inner artifact pins");
need(same(childFinal.result,childFinal.artifacts.find(x=>x.name==="J2_RESULT.json"))&&same(inner.artifacts,childFinal.artifacts.filter(x=>x.name!=="J2_RESULT.json")),"final result and nested artifact announcements agree");
need(inner.schema==="hepta.j2.private-forward.v1"&&inner.exit_code===0&&inner.science_completed&&inner.status==="ROUTE_COMPLETE"&&inner.route===route&&inner.family_id===q.family_id&&inner.task_kind===q.task_kind&&inner.registration_sha256===q.registration_sha256&&same(inner.context_ids,E.IDS)&&same(inner.price_grid,E.SCALES),"actual requested route scientific output");
need(inner.input_postimages_whole_equal&&inner.protocol_attestation_and_resources_untouched&&inner.all_listed_artifacts_whole_readback&&inner.model_parameters_whole_unchanged&&inner.full_media_cold_verification_pending&&inner.restoration_only&&!inner.missing_or_first_generation_supported&&!inner.CPU_calibrated_price_claimed&&!inner.free_STOP_global_optimum_claimed&&!inner.EVAL_used_for_proposal_or_selection,"actual complete input and scientific claim boundaries");
need(inner.actual_cpu_seconds>=0&&inner.actual_cpu_seconds<=38&&inner.actual_wall_seconds>=0&&inner.actual_wall_seconds<=48,"original complete scientific publication budgets");
const profile={wall_seconds:60,CPU:[45,46],AS:[1073741824,1073741824],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0],affinity_count:1,nice_minimum:15};
need(same(resources.profile_requested,profile)&&same(resources.limits_observed,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>[k,profile[k]])))&&same(resources.identity,outer.identity)&&same(attestation.identity,outer.identity)&&same(resources,outer.observed_resources),"actual unchanged limits and shared whole provenance");
need(same(inner.actual_process_limits,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>["RLIMIT_"+k,profile[k]]))),"actual inner scientific RLIMIT values");
need(resources.pid===command.pid&&resources.pgid===command.pid&&resources.ppid===outer.observed_resources.ppid&&same(resources.affinity_cpus,[0])&&resources.nice>=15,"actual owned single leader and affinity");
need(inner.runtime.python===cfg.runtime.python&&inner.runtime.torch===cfg.runtime.torch&&inner.runtime.device==="cpu"&&inner.runtime.single_thread===true&&same(inner.runtime.actual_affinity_cpus,[0])&&inner.runtime.torch_config_sha256==="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc","same actual qualified single-thread CPU backend");
need(same(outer.interpreter_before,outer.interpreter_after)&&Object.entries(cfg.python).every(([k,v])=>outer.interpreter_before[k]===v)&&resources.python_executable_requested===cfg.python.requested&&resources.python_executable_resolved===cfg.python.resolved&&resources.python_executable_sha256===cfg.python.sha256&&resources.python===cfg.runtime.python,"actual unchanged complete interpreter");
const threads=["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"];
need(same(resources.thread_environment,Object.fromEntries(threads.map(k=>[k,"1"])))&&resources.schema==="hepta-rog-private-process-resource-v1"&&resources.provider==="local_heptaruntime"&&resources.host==="rog"&&!resources.cloud_session_claimed&&same(resources.outer_cgroup_additional,outer.outer_limits_before),"actual local inherited resource provenance");
for(const host of [outer.outer_limits_before,outer.outer_limits_after]){
 need(host.read_only&&host.requested_memory_bytes===536870912&&host.requested_cpu_quota_percent===100&&host.values["memory.max"]==="536870912"&&host.values["cpu.max"]==="100000 100000"&&host.directory.endsWith("hepta-runtime-job-"+s.job_id+".service"),"actual native additional aggregate cgroup limits");
}
need(same(outer.outer_limits_before.directory,outer.outer_limits_after.directory)&&["cpu.max","memory.max","memory.swap.max"].every(k=>outer.outer_limits_before.values[k]===outer.outer_limits_after.values[k]),"same unchanged host limits");
need(launch.audit_recorded&&launch.reused===false&&launch.job.id===s.job_id&&launch.job.idempotency_key===request.idempotency_key&&launch.job.executable===request.executable&&launch.job.cwd===request.cwd&&same(launch.job.args,request.args)&&same(launch.job.env_keys.slice().sort(),Object.keys(request.env).sort()),"original actual launch bound to exact full request");
need(same(outer.envelope,I.pinText(request.stdin))&&outer.identity.outer_source_sha256===I.pinText(request.args[3]).sha256&&outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce&&outer.identity.registration_sha256===q.registration_sha256,"whole immutable original envelope identity");
const current=binary64(input.currentBase64,3308492),origin=binary64(input.originBase64,3308492),currentPin=pinBytes(current),originPin=pinBytes(origin),oldGzipPin=pinBytes(oldDecoded.compressed);
need(current.length===3308492&&origin.length===3308492&&currentPin.git_blob==="6e23126d078e4eadb22154bd8598bcd25d83f877"&&originPin.git_blob==="3ba32e181dc7d8d4b6dbe7e37dc0087fbc3532f4","both complete original 827123-word F32 checkpoints");
need(currentPin.sha256===q.current_sha256&&inner.current_checkpoint_sha256===q.current_sha256&&oldGzipPin.git_blob==="26ac4dad3c31a5800ac2729d33006f8036ced692","actual unchanged current and complete original all-four baseline");
for(const [name,p] of [["CURRENT.f32",currentPin],["THETA0.f32",originPin],["J1_BASELINE.json.gz",oldGzipPin]]){const row=cfg.files.find(x=>x.name===name);need(row.bytes===p.bytes&&row.sha256===p.sha256,"whole actual scientific binary "+name);}
const beforeText=ascii(oldDecoded.raw),before=JSON.parse(beforeText);
need(I.pinText(beforeText).git_blob==="b317eb4ad496f9fd1fcdb9172af3bda6e6f9369b"&&before.schema==="hepta.j1.baseline.v1"&&before.checkpoint_sha256===currentPin.sha256&&same(before.context_ids,E.IDS)&&same(before.price_scale,["1","1"]),"whole actual cached all-four reference");
need(same(inner.reference_baseline,oldGzipPin)&&same(inner.reference_receipt,I.pinText(cfg.files.find(x=>x.name==="J1_BASELINE_RECEIPT.json").content))&&inner.reference_new_model_calls===0,"complete original reference reception and zero new reference calls");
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
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),expectedInputs)&&same(attestation.files,declared.files)&&attestation.whole_files_verified===14&&attestation.whole_bytes_verified===declared.total_bytes&&attestation.before_science&&attestation.is_private&&!attestation.cloud_session_claimed&&attestation.provider==="local_heptaruntime"&&attestation.host==="rog","whole actual14-file input attestation");
need(same(attestation.manifest,I.pinText(cfg.declaration.content))&&attestation.identity.manifest_sha256===I.pinText(cfg.declaration.content).sha256&&resources.identity.code_sha256===I.pinText(cfg.caller.content).sha256&&same(inner.caller_source,I.pinText(cfg.caller.content)),"whole input manifest and native executed caller provenance");
const saved=new Map(outer.staged_whole_preimages.map(x=>[x.path,x]));
need(saved.size===24&&outer.staged_postimage_count===24,"full source and private-input postimage inventory");
for(const row of cfg.files){
 const p=saved.get("inputs/"+row.name);need(p&&p.bytes===row.bytes&&p.sha256===row.sha256,"full actual staged input postimage "+row.name);
 if("content" in row)need(same(p3(p),I.pinText(row.content)),"whole actual inline file Git identity");
}
const sourceBodies={"source/J1_CALLER.py":cfg.caller.content,"source/ROG_CHILD.py":cfg.bootstrap.content,"source/ROG_OUTER.py":request.args[3],"source/FAMILY_REGISTRATION.json":cfg.registration.content,"source/PRIVATE_INPUTS.json":cfg.declaration.content,"source/BACKEND_RECEIPT.json":cfg.backend_receipt.content,"source/ENVELOPE.json":request.stdin};
for(const [path,text] of Object.entries(sourceBodies))need(saved.has(path)&&same(p3(saved.get(path)),I.pinText(text)),"complete executed source postimage "+path);
need(saved.get("source/BASE_TRANSPORT.py")?.git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027"&&same(p3(saved.get("work/hepta-input-attestation.json")),artifactPins["work/hepta-input-attestation.json"])&&saved.get("source/CHILD_LAUNCH.json")?.sha256===resources.launch_contract_sha256,"whole accepted base library, attestation and private launch contract");
const nativeInputs=cfg.files.filter(x=>"source_path" in x);
need(outer.original_source_inputs.length===5&&outer.original_source_inputs[0].git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027","actual source library plus four original native inputs");
for(const row of nativeInputs){const actualSource=outer.original_source_inputs.find(x=>x.path===row.source_path);need(actualSource&&actualSource.bytes===row.bytes&&actualSource.sha256===row.sha256,"complete native original postimage");}
need(outer.input_count===14&&outer.input_bytes===declared.total_bytes&&outer.J2_scientific_registration_sha256===q.registration_sha256&&outer.original_J1_scientific_registration_changed===false,"same independent study, original J1 remains unchanged");
const per=J.counts(route),total=Object.fromEntries(Object.entries(per).map(([k,v])=>[k,8*v])),attempts=inner.actual_method_attempt_counters;
need(same(inner.complete_per_context_counts,per)&&same(inner.completed_actual_calls_with_zero_keys,total)&&same(Object.keys(attempts).sort(),["actual","proxy"])&&same(attempts.proxy,{})&&Object.keys(attempts.actual).every(k=>k in total)&&Object.entries(total).every(([k,v])=>(attempts.actual[k]??0)===v),"complete actual route calls with absent-zero normalization");
const methods=["initial","policy","pre_flow","post_flow","head"].reduce((n,k)=>n+total[k],0);
need(inner.completed_model_methods===methods&&outer.completed_model_methods===methods&&same(outer.actual_method_attempt_counters,attempts)&&same(outer.completed_actual_calls_with_zero_keys,total)&&inner.input_validation_codec_decodes===64,"same observed complete call counters");
need(["new_encoder_calls","new_encoder_VJP_calls","new_gradient_calls","new_optimization_proposals","new_parameter_words"].every(k=>inner[k]===0)&&inner.reference_fees_preserved===true,"zero new encoder, optimization or parameter changes and same registered fee family");
need(typeof input.outputs["work/J2_COHORT.json.gz"].base64==="string"&&typeof input.outputs["work/J2_AUDIT.json.gz"].base64==="string","both entire original scientific gzip artifacts");
const cohortDecoded=decode(input.outputs["work/J2_COHORT.json.gz"].base64,4194304,I),auditDecoded=decode(input.outputs["work/J2_AUDIT.json.gz"].base64,16777216,I);
need(same(pinBytes(cohortDecoded.compressed),artifactPins["work/J2_COHORT.json.gz"])&&same(pinBytes(auditDecoded.compressed),artifactPins["work/J2_AUDIT.json.gz"]),"whole actual one-stream gzip CRC32/ISIZE originals");
const cohortText=ascii(cohortDecoded.raw),auditText=ascii(auditDecoded.raw),cohort=JSON.parse(cohortText),audit=JSON.parse(auditText);
need(cohort.schema==="hepta.j2.restoration-cohort.v1"&&cohort.route===route&&same(cohort.route_parameters,J.ROUTES[route])&&cohort.checkpoint_sha256===currentPin.sha256&&same(cohort.context_ids,E.IDS)&&same(cohort.price_scale,["1","1"])&&cohort.reference_fees_not_CPU_calibrated&&cohort.new_encoder_calls===0,"whole actual same-model J2 cohort");
need(audit.all_new_media_bytes_retained===false&&audit.full_media_cold_verification_pending===true&&outer.full_media_cold_verification_pending===true,"no invented independent full-media/cold result");
const oldTrees=E.compact(before.items),reference=[];
for(let n=0;n<3;n++){
 const assessment=E.assess(oldTrees,E.SCALES[n]);
 if(n===0)need(digest(assessment)===before.assessment_sha256&&same(assessment.fee_profile,before.fee_profile),"independent entire original reference assessment");
 reference.push({scale:E.SCALES[n],assessment});
}
const trees=J.compact(cohort.items,route),auditValidation=J.verifyAudit(trees,audit,rawRoots,route);
need(same(cohort.public_grouping,auditValidation.grouping)&&same(inner.public_grouping,auditValidation.grouping)&&same(outer.public_grouping,auditValidation.grouping),"complete actual remerged public partition agrees");
need(same(inner.raw_input_quality,cohort.items.map(x=>x.leaf_quality[0]))&&same(inner.route_reuse,cohort.items.map(x=>({video_id:x.video_id,...x.reuse}))),"same full original root qualities and observed reuse counts");
const family=[],prices=[];
need(audit.reference_price_family.length===3&&inner.price_family.length===3&&inner.reference_price_family.length===3,"complete actual three-price new/reference family");
for(let n=0;n<3;n++){
 const assessment=J.assess(trees,E.SCALES[n]),entry={scale:E.SCALES[n],assessment};
 need(same(entry,audit.price_family[n]),"whole independent new route assessment at every price");
 need(same(reference[n],audit.reference_price_family[n]),"whole independent original all-four reference at every price");
 need(same(inner.price_family[n],{scale:E.SCALES[n],assessment:J.summary(assessment)})&&same(inner.reference_price_family[n],{scale:E.SCALES[n],assessment:J.summary(reference[n].assessment)}),"full independently recomputed result summaries");
 const gate={scale:E.SCALES[n],eligible:assessment.eligible,domain_failure_count:assessment.domain_failures.length,all96_quality:assessment.all96_raw_restoration_floors_pass,controls_distinct:assessment.all_control_states_distinct_at_every_node};
 need(same(gate,outer.price_family_eligibility[n]),"outer complete scientific gate independently checked");
 family.push(entry);
 prices.push({scale:E.SCALES[n],assessment_sha256:digest(assessment),eligible:assessment.eligible,domain_failure_count:assessment.domain_failures.length,quality_passed:Object.values(assessment.laws).reduce((n,v)=>n+v.quality.filter(x=>x.passed).length,0),laws:Object.fromEntries(E.L.map(law=>[law,{mean:assessment.laws[law].profiles.mean.interval??null,NDU:assessment.laws[law].profiles.implicit_cubic_q8over9.interval??null}])),exact_work:assessment.exact_work});
}
need(same(cohort.fee_profile,family[0].assessment.fee_profile)&&cohort.assessment_sha256===digest(family[0].assessment)&&same(inner.assessment,J.summary(family[0].assessment)),"whole price1 cohort assessment binding");
need(same(inner.quality_deficits,J.deficits(family[0].assessment)),"independent complete exact diagnostic deficits");
const paired=J.paired(family,reference);
need(same(paired,audit.paired_comparison),"all96 quality differences and both full global objective intervals at every price");
need(inner.logical_eligible===family[0].assessment.eligible&&outer.logical_eligible===family[0].assessment.eligible&&hf.logical_eligible===family[0].assessment.eligible,"operational completion distinct from actual scientific eligibility");
const failures=[];
if(family[0].assessment.domain_failures.length)failures.push("ACTUAL_PAYOFF_DOMAIN");
if(!family[0].assessment.all96_raw_restoration_floors_pass)failures.push("ACTUAL_96_QUALITY");
if(!family[0].assessment.all_control_states_distinct_at_every_node)failures.push("ACTUAL_CONTROL_DISTINCT");
return{schema:"hepta.j2.completed-route-independent.v1",passed:true,route,native_job:s.job_id,scientific_status:"ROUTE_COMPLETE",logical_eligible:family[0].assessment.eligible,scientific_rejection_reasons:failures,
 all_output_bytes_received_and_verified:true,artifact_count:manifest.files.length,artifact_total_bytes:manifest.files.reduce((n,x)=>n+x.bytes,0),artifact_pins:artifactPins,
 request:I.pinText(input.request),outer:I.pinText(input.outer),manifest:I.pinText(input.manifest),inner:artifactPins["work/J2_RESULT.json"],current:currentPin,origin:originPin,whole_original_sphere:originalSphere,
 original_reference_gzip:oldGzipPin,cohort_gzip:artifactPins["work/J2_COHORT.json.gz"],audit_gzip:artifactPins["work/J2_AUDIT.json.gz"],cohort_decoded:I.pinText(cohortText),audit_decoded:I.pinText(auditText),
 gzip:{reference:{crc32:oldDecoded.crc32,blocks:oldDecoded.blocks,bytes:oldDecoded.raw.length},cohort:{crc32:cohortDecoded.crc32,blocks:cohortDecoded.blocks,bytes:cohortDecoded.raw.length},audit:{crc32:auditDecoded.crc32,blocks:auditDecoded.blocks,bytes:auditDecoded.raw.length}},
 prices,paired_comparison_sha256:digest(paired),paired_global_objectives:paired.map(x=>({scale:x.scale,new_eligible:x.new_eligible,reference_eligible:x.reference_eligible,global_objectives:x.global_objectives})),
 public_history:auditValidation,full_exact_checks:E.counters(),actual_counts:attempts,completed_model_methods:methods,
 actual_resources:{caller_cpu_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,caller_peak_rss_bytes:inner.peak_process_rss_bytes,outer_wall_seconds:outer.whole_outer_wall_seconds,outer_peak_rss_bytes:outer.outer_peak_process_rss_bytes,no_sum_of_individual_RSS_peaks:true},
 source_scope:{math:I.pinText(mathSource),gzip:I.pinText(gzipSource),route_adapter:I.pinText(adapterSource),primitive_bodies_byte_identical:true,math_export_adapter_only:J.only_change,core:"2be8759629d71968068dab975ae034ed01e9678c",caller:"b84f782af6667c5a352fd30288e1f5057972b38b",transport:"549c027c658ea7c0b947ec5f4174fa52e3a7c6f2"},
 native_executions:0,model_calls:0,H_calls:0,refs_changed:0,full_media_cold_reexecution:false,
 scope:"Complete actual forward outcomes only, including scientific ineligibility. Exact F32 laws, selected-only referenced portfolios, actual public grouping, quality/fees/Q32, entire recursive mean/NDU assessments and full paired comparisons are independently replayed. Saved output qualities and descriptors are native evidence, not an independent decode of unretained generated-media bytes. Definite failures need separate actual closure; UNKNOWN is never closed. H inputs are whole original serialized tool-result records, not a new claim about unsafe integer fidelity in provider metadata."};
}
