function verifyJ1CompletedSlot(input,I,mathSource,gzipSource){
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"||I.pinText(gzipSource).git_blob!=="12e222b5b90ed8907c64b1f09ef0d65212f96904")throw Error("fixed independently qualified math/decode source");
const E=eval("("+mathSource+")")(I),{need,same,R,F,P,sub,cmp,eq,digest}=E,decode=eval("("+gzipSource+")");
const cfg=JSON.parse(JSON.parse(input.request).stdin),request=JSON.parse(input.request),s=JSON.parse(input.status),ho=JSON.parse(input.houtput),outer=JSON.parse(input.outer),manifest=JSON.parse(input.manifest),rawRoots=JSON.parse(input.rawRoots);
const q=JSON.parse(cfg.files.find(x=>x.name==="J1_REQUEST.json").content);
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
need(same(Object.keys(actual).sort(),manifest.files.map(x=>x.path).sort()),"complete original output inventory");
const artifactPins={};
for(const row of manifest.files){const p=pinBytes(actual[row.path]);need(same(p,p3(row)),"whole original artifact "+row.path);artifactPins[row.path]=p;}
const readText=path=>ascii(actual[path]),inner=JSON.parse(readText("work/J1_RESULT.json")),resources=JSON.parse(readText("work/hepta-process-resources.json")),attestation=JSON.parse(readText("work/hepta-input-attestation.json"));
need(I.pinText(request.args[3]).git_blob==="d4ecfb94942a71c2bb8bd4244da810ddcd1ff299"&&request.args[4]===I.pinText(request.stdin).sha256&&same(request.args.slice(0,3),["-I","-B","-c"]),"reviewed same transport and exact request");
need(cfg.schema==="hepta.J1.rog-step-envelope.v1"&&Number.isInteger(cfg.slot_index)&&cfg.slot_index>=0&&cfg.slot_index<24&&cfg.history.length===cfg.slot_index,"fixed chronological slot");
const within=cfg.slot_index%8,price=Math.floor(cfg.slot_index/8),step=within%4,arm=within<4?"mean":"implicit_cubic_q8over9",scale=E.SCALES[price];
need(q.phase==="step_train"&&q.split==="train"&&q.arm===arm&&q.step===step&&same(q.scale,scale)&&same(q.price_grid,E.SCALES)&&q.evaluation_lock===null&&q.context_index===null&&q.prior_steps.length===step,"unchanged fixed scientific slot");
need(I.pinText(cfg.registration.content).git_blob==="83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd"&&q.registration_sha256===I.pinText(cfg.registration.content).sha256,"whole immutable registration");
need(I.pinText(cfg.caller.content).git_blob==="ca73850f68c5376e256ae06c2db56c0aa76d4ce4"&&I.pinText(cfg.bootstrap.content).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a","unchanged science entry and bootstrap");
const fixed={neural_media_codecs_py:"1e6ede5207f0a41ab642e5d551460e025e1b5f97",neural_media_model_py:"281650ab9c84f747bf87d44b771c5837e12ae51b",actual_ndu_assessment_py:"496220f29ebef58f818ae9a0331ce38c8f664295",joint_core_py:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",ENCODER_ACTUAL_json:"d43d32b08b4043cf9b0917f7a477cf4fc61aa946"};
for(const [k,p] of Object.entries(fixed)){const name=k.replace(/_(py|json)$/,".$1"),row=cfg.files.find(x=>x.name===name);need(I.pinText(row.content).git_blob===p&&row.bytes===I.pinText(row.content).bytes&&row.sha256===I.pinText(row.content).sha256,"original source/data "+name);}
need(cfg.files.length===10&&new Set(cfg.files.map(x=>x.name)).size===10&&cfg.files.reduce((n,x)=>n+x.bytes,0)<=8388608,"same bounded input set");
need(request.host==="rog"&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15&&request.timeout_seconds===120&&request.idempotency_key==="ndu-j1-rog-step-v1-"+I.pinText(request.stdin).sha256.slice(0,24),"same outer envelope limits");

need(s.state==="succeeded"&&s.exit_code===0&&s.output_complete&&s.output_durable&&s.terminal_publication_confirmed&&!s.timed_out&&!s.cancelled&&!s.automatic_retry&&ho.job_id===s.job_id,"actual complete native terminal");
for(const name of ["stdout","stderr"]){
 const v=ho[name],bytes=I.utf8(v.text);
 need(v.offset===0&&v.eof&&v.next_offset===v.size&&v.size===bytes.length&&v.bytes_hex===Array.from(bytes,x=>x.toString(16).padStart(2,"0")).join(""),"whole H channel");
 need(s.log_synced[name]&&!s.log_truncated[name]&&s.log_errors[name]===null&&s.log_bytes[name].seen===s.log_bytes[name].stored&&s.log_bytes[name].stored===bytes.length,"complete synchronized H log");
}
need(ho.stdout.text.trim().split("\n").length===1,"one final outer publication");
const hf=JSON.parse(ho.stdout.text);
need(hf.exit_code===0&&hf.science_completed&&hf.transport_complete&&hf.whole_output_readback&&same(p3(hf.result),I.pinText(input.outer))&&same(p3(hf.manifest),I.pinText(input.manifest)),"actual outer output pins and full readback");
need(same(p3(manifest.result),I.pinText(input.outer))&&manifest.all_retained_whole_readback&&manifest.science_completed&&manifest.transport_complete&&manifest.slot_index===cfg.slot_index&&manifest.owning_task===cfg.owning_task&&manifest.run_nonce===cfg.run_nonce,"same immutable output manifest");
need(outer.science_completed&&outer.transport_complete&&outer.status==="TRAIN_SLOT_COMPLETE"&&outer.staged_postimages_whole_equal&&outer.original_source_postimages_whole_equal&&outer.retained_output_errors.length===0&&outer.training_science_entry_attempts===1&&outer.commands.length===1,"one complete child and postimages");
const command=outer.commands[0];
need(command.returncode===0&&command.reaped&&!command.timed_out&&!command.output_limit_exceeded&&command.issue===null&&command.timeout_seconds===60,"owned bounded child completion");
need(same(p3(command.stdout),artifactPins["J1_TRAIN_CHILD.stdout"])&&same(p3(command.stderr),artifactPins["J1_TRAIN_CHILD.stderr"]),"whole actual child channels");
const childFinal=JSON.parse(readText("J1_TRAIN_CHILD.stdout").trim());
need(readText("J1_TRAIN_CHILD.stdout").trim().split("\n").length===1&&childFinal.exit_code===0&&childFinal.science_completed&&childFinal.all_whole_readback,"nested actual completion");
need(childFinal.artifacts.every(x=>x.whole_readback&&same({bytes:x.bytes,sha256:x.sha256},{bytes:artifactPins["work/"+x.name].bytes,sha256:artifactPins["work/"+x.name].sha256})),"all full child artifact pins");
need(inner.exit_code===0&&inner.science_completed&&inner.phase==="step_train"&&inner.status===childFinal.status&&inner.registration_sha256===q.registration_sha256&&same(inner.context_ids,E.IDS)&&same(inner.price_grid,E.SCALES)&&same(inner.scale,scale),"actual requested science");
need(inner.input_postimages_whole_equal&&inner.protocol_attestation_and_resources_untouched&&inner.all_listed_artifacts_whole_readback&&!inner.encoder_trained&&inner.native_full_media_cold_verification_pending,"unchanged input and claim boundary");
need(inner.actual_cpu_seconds>=0&&inner.actual_cpu_seconds<=38&&inner.actual_wall_seconds>=0&&inner.actual_wall_seconds<=48,"original caller complete budgets");
const profile={wall_seconds:60,CPU:[45,46],AS:[1073741824,1073741824],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0],affinity_count:1,nice_minimum:15};
need(same(resources.profile_requested,profile)&&same(resources.limits_observed,Object.fromEntries(["CPU","AS","FSIZE","NOFILE","CORE"].map(k=>[k,profile[k]])))&&same(resources.identity,outer.identity)&&same(attestation.identity,outer.identity),"actual limits and shared identity");
need(resources.pid===command.pid&&resources.pgid===command.pid&&resources.ppid===outer.observed_resources.ppid&&same(resources.affinity_cpus,[0])&&resources.nice>=15,"actual single leader and affinity");
need(same(inner.runtime.python,cfg.runtime.python)&&same(inner.runtime.torch,cfg.runtime.torch)&&inner.runtime.single_thread===true&&same(inner.runtime.actual_affinity_cpus,[0]),"same actual single-thread backend");
const current=binary64(input.currentBase64,3308492),origin=binary64(input.originBase64,3308492),candidate=actual["work/J1_CANDIDATE.f32"],currentPin=pinBytes(current),originPin=pinBytes(origin),oldGzipPin=pinBytes(oldDecoded.compressed),candidatePin=artifactPins["work/J1_CANDIDATE.f32"];
need(current.length===3308492&&origin.length===3308492&&candidate.length===3308492,"three complete full parameter binaries");
need(currentPin.sha256===q.current_sha256&&inner.current_checkpoint_sha256===q.current_sha256&&originPin.sha256==="677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8","actual current and original sphere source");
for(const [name,p] of [["CURRENT.f32",currentPin],["THETA0.f32",originPin],["J1_BASELINE.json.gz",oldGzipPin]]){const row=cfg.files.find(x=>x.name===name);need(row.bytes===p.bytes&&row.sha256===p.sha256,"whole original scientific binary "+name);}
const before=JSON.parse(ascii(oldDecoded.raw)),anchor=input.expectedAnchor;
need(anchor&&anchor.current_sha256===q.current_sha256&&anchor.baseline_bytes===q.baseline.bytes&&anchor.baseline_sha256===q.baseline.sha256&&anchor.producer_receipt_sha256===q.baseline.actual_receipt_sha256,"same previously closed current-plus-baseline anchor");
need(before.checkpoint_sha256===q.current_sha256&&same(before.context_ids,E.IDS)&&oldGzipPin.bytes===q.baseline.bytes&&oldGzipPin.sha256===q.baseline.sha256&&same(outer.current_anchor.current.sha256,q.current_sha256)&&outer.current_anchor.baseline.sha256===oldGzipPin.sha256&&outer.current_anchor.producer_receipt_sha256===q.baseline.actual_receipt_sha256,"whole correct old baseline, not candidate bundle");

need(I.pinText(input.rawRoots).git_blob==="4946c4e75e1610fa5ba10e2afbb22fcb1a36cced","original independent raw-quality source");
const launch=JSON.parse(input.launch);
need(launch.audit_recorded===true&&(launch.reused===false||(launch.reused===true&&input.expectedNativeJob===s.job_id))&&launch.job.id===s.job_id&&launch.job.host===request.host&&launch.job.idempotency_key===request.idempotency_key&&launch.job.executable===request.executable&&launch.job.cwd===request.cwd&&same(launch.job.args,request.args)&&same(launch.job.env_keys.slice().sort(),Object.keys(request.env).sort()),"original dispatch or explicitly expected same-job reconciliation bound to this exact request");
need(same(outer.envelope,I.pinText(request.stdin))&&outer.identity.outer_source_sha256===I.pinText(request.args[3]).sha256&&outer.identity.owning_task===cfg.owning_task&&outer.identity.run_nonce===cfg.run_nonce,"whole original stdin and phase identity");
function sphere(raw,reference,claimed){
 need(raw.length===3308492&&reference.length===raw.length,"all827123 F32 words");
 const a=new DataView(raw.buffer,raw.byteOffset,raw.byteLength),b=new DataView(reference.buffer,reference.byteOffset,reference.byteLength);
 function units(u){const e=(u>>>23)&255,m=u&0x7fffff;if(e===255)throw Error("nonfinite whole checkpoint");const z=e?BigInt(m+0x800000)<<BigInt(e-1):BigInt(m);return u>>>31?-z:z;}
 let squared=0n,changed=0;for(let j=0;j<827123;j++){const u=a.getUint32(j*4,true),v=b.getUint32(j*4,true),d=units(u)-units(v);squared+=d*d;changed+=u!==v;}
 const got={squared_distance:P(R(squared,1n<<298n)),radius_squared:["1","64"],inside:squared<=(1n<<292n),changed_from_origin_words:changed,all827123_shared_words_included:true};
 need(same(got,claimed),"independent exact whole original F32 sphere");return got;
}
const beforeSphere=sphere(current,origin,inner.ball_before),st=inner.step_result,afterSphere=sphere(candidate,origin,st.proposal.ball);
need(beforeSphere.inside&&st.schema==="hepta.j1.training-step.v1"&&st.arm===arm&&st.step===step&&candidatePin.sha256===st.candidate_checkpoint_sha256,"original valid current and actual candidate");
const proxy={initial:8,policy:72,pre_flow:288,post_flow:64,head:2304,backward:8};
need(same(st.gradient.calls,proxy)&&st.gradient.proxy_only===true&&st.gradient.encoder_VJP_calls===0,"full eight backward proxy proposal");
const oldTrees=E.compact(before.items),oldStored=E.assess(oldTrees,before.price_scale);
need(digest(oldStored)===before.assessment_sha256,"whole actual old baseline independently reconstructed");
const old=same(before.price_scale,scale)?oldStored:E.assess(oldTrees,scale);
need(old.domain_failures.length===0,"actual incumbent domain, quality eligibility not assumed");
const auditRow=input.outputs["work/J1_AUDIT.json.gz"];need(typeof auditRow.base64==="string","whole actual audit gzip");
const audDecoded=decode(auditRow.base64,16777216,I),audit=JSON.parse(ascii(audDecoded.raw));
need(audit.assessment===null,"step audit stores complete price family separately");
let accepted=false,after=null,prices=[],candidateBundlePin=null,classValidation=null,differences=null;
if(st.status==="PROJECTED_F32_BALL_REJECT"){
 need(!afterSphere.inside&&!st.accepted&&st.next_checkpoint_sha256===currentPin.sha256&&!("work/J1_BASELINE.json.gz" in actual)&&audit.contexts.length===0&&audit.price_family===null&&same(inner.method_attempt_counters,{actual:{},proxy}),"complete actual original sphere rejection");
}else{
 need(["ACCEPT","HOLD"].includes(st.status)&&afterSphere.inside&&same(inner.method_attempt_counters,{actual:Object.fromEntries(Object.entries(E.PER).map(([k,v])=>[k,8*v])),proxy}),"one full proxy and actual cohort");
 const bRow=input.outputs["work/J1_BASELINE.json.gz"];need(bRow&&typeof bRow.base64==="string","whole candidate baseline gzip");
 const bDecoded=decode(bRow.base64,4194304,I),b=JSON.parse(ascii(bDecoded.raw));candidateBundlePin=pinBytes(bDecoded.compressed);
 need(b.schema==="hepta.j1.baseline.v1"&&b.checkpoint_sha256===candidatePin.sha256&&same(b.context_ids,E.IDS)&&same(b.price_scale,scale),"candidate owns its own complete baseline");
 const trees=E.compact(b.items);classValidation=E.verifyAudit(trees,audit,rawRoots.rows,scale);
 for(let pi=0;pi<3;pi++){const a=E.assess(trees,E.SCALES[pi]);need(same(a,audit.price_family[pi].assessment),"whole independent candidate assessment at every price");prices.push({scale:E.SCALES[pi],assessment_sha256:digest(a),eligible:a.eligible,domain_failures:a.domain_failures.length,quality_passed:Object.values(a.laws).reduce((n,v)=>n+v.quality.filter(x=>x.passed).length,0),fine64:{mean:a.laws.fine64_q.profiles.mean.interval??null,ndu:a.laws.fine64_q.profiles.implicit_cubic_q8over9.interval??null}});if(pi===price)after=a;}
 need(b.assessment_sha256===digest(after)&&same(b.fee_profile,after.fee_profile)&&st.candidate_eligible===after.eligible,"whole selected-price candidate assessment");
 need(same(st.baseline_objectives,Object.fromEntries(E.ARMS.map(a=>[a,old.laws.fine64_q.profiles[a]])))&&same(st.candidate_objectives,Object.fromEntries(E.ARMS.map(a=>[a,after.laws.fine64_q.profiles[a]]))),"both old and new exact objective profiles");
 differences=Object.fromEntries(E.ARMS.map(a=>[a,after.domain_failures.length?null:P(sub(F(after.laws.fine64_q.profiles[a].interval[0]),F(old.laws.fine64_q.profiles[a].interval[1])))]));
 need(same(st.strict_margin,["1","4294967296"])&&same(st.objective_improvement_lower,differences[arm]),"exact objective lower-minus-upper and unchanged margin");
 const strict=differences[arm]!==null&&cmp(F(differences[arm]),R(1,1n<<32n))>0;
 accepted=after.eligible&&strict&&candidatePin.sha256!==currentPin.sha256;
 need(st.accepted===accepted&&st.status===(accepted?"ACCEPT":"HOLD")&&st.next_checkpoint_sha256===(accepted?candidatePin.sha256:currentPin.sha256),"actual exact scientific acceptance");
}
need(inner.status===st.status&&inner.accepted_for_training_only===accepted&&inner.logical_eligible===(after?.eligible??false)&&outer.training_accepted===accepted&&hf.training_accepted===accepted&&outer.next_checkpoint_sha256===st.next_checkpoint_sha256,"consistent nested result and next state");

const decl=JSON.parse(cfg.declaration.content),expectedInputs=cfg.files.map(x=>({name:x.name,bytes:x.bytes,sha256:x.sha256})).sort((a,b)=>a.name.localeCompare(b.name));
need(same(inner.request_and_source_inputs.slice().sort((a,b)=>a.name.localeCompare(b.name)),expectedInputs)&&same(attestation.files,decl.files)&&attestation.whole_files_verified===10&&attestation.whole_bytes_verified===decl.total_bytes&&attestation.before_science&&attestation.is_private&&!attestation.cloud_session_claimed,"complete actual ten-file input attestation");
need(same(attestation.manifest,I.pinText(cfg.declaration.content))&&attestation.identity.manifest_sha256===I.pinText(cfg.declaration.content).sha256&&resources.identity.code_sha256===I.pinText(cfg.caller.content).sha256&&same(resources,outer.observed_resources),"original input/resource provenance");
need(inner.runtime.torch_config_sha256==="cd818ce1023b8ac3851c5dfc430f9b0c42fcf72d1d3fe1caba197aae9e73e0cc"&&same(resources.thread_environment,Object.fromEntries(["OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"].map(k=>[k,"1"]))),"same qualified runtime");
need(same(outer.step_validation.candidate,candidatePin)&&same(outer.step_validation.baseline,candidateBundlePin)&&outer.step_validation.accepted===accepted&&outer.step_validation.status===st.status,"outer validation binds actual candidate");
if(after)need(outer.step_validation.assessment.sha256===digest(after)&&outer.step_validation.assessment.eligible===after.eligible,"outer assessment independently recomputed");
const nextAnchor=accepted?{current_sha256:candidatePin.sha256,baseline_bytes:candidateBundlePin.bytes,baseline_sha256:candidateBundlePin.sha256,producer_receipt_sha256:null,producer_native_job:s.job_id,requires_actual_closed_slot_receipt_before_next_request:true}:anchor;
if(!accepted)need(same(outer.next_baseline_identity,outer.current_anchor),"HOLD/ball reject retains old baseline and producer");
const failures=[];
if(after){if(after.domain_failures.length)failures.push("ACTUAL_PAYOFF_DOMAIN");if(!after.all96_raw_restoration_floors_pass)failures.push("ACTUAL_96_QUALITY");if(!after.all_control_states_distinct_at_every_node)failures.push("ACTUAL_CONTROL_DISTINCT");if(differences[arm]===null||cmp(F(differences[arm]),R(1,1n<<32n))<=0)failures.push("NO_STRICT_OBJECTIVE_GAIN");if(candidatePin.sha256===currentPin.sha256)failures.push("UNCHANGED_CHECKPOINT");}else failures.push("PROJECTED_F32_BALL");

return {schema:"hepta.j1.completed-slot-independent.v2",passed:true,slot_index:cfg.slot_index,slot:outer.registered_slot.slot,native_job:s.job_id,launch_evidence:{kind:launch.reused?"SAME_JOB_IDEMPOTENCY_RECONCILIATION":"ORIGINAL_DISPATCH",reused:launch.reused,record:I.pinText(input.launch),expected_native_job:launch.reused?input.expectedNativeJob:null},scientific_status:st.status,accepted,all_output_bytes_received_and_verified:true,artifact_count:manifest.files.length,artifact_total_bytes:manifest.files.reduce((n,x)=>n+x.bytes,0),artifact_pins:artifactPins,request:I.pinText(input.request),outer:I.pinText(input.outer),manifest:I.pinText(input.manifest),inner:artifactPins["work/J1_RESULT.json"],old_current:currentPin,origin:originPin,candidate:candidatePin,old_baseline:oldGzipPin,candidate_baseline:candidateBundlePin,before_sphere:beforeSphere,candidate_sphere:afterSphere,objective_improvement_lower_both_profiles:differences,scientific_rejection_reasons:failures,prices,public_history:classValidation,next_anchor:nextAnchor,full_exact_checks:E.counters(),actual_resources:{caller_cpu_seconds:inner.actual_cpu_seconds,caller_wall_seconds:inner.actual_wall_seconds,caller_peak_rss_bytes:inner.peak_process_rss_bytes,outer_wall_seconds:outer.whole_outer_wall_seconds,outer_peak_rss_bytes:outer.outer_peak_process_rss_bytes,no_sum_of_individual_RSS_peaks:true},actual_counts:inner.method_attempt_counters,raw_artifact_scope:"Warm actual emit/decode quality and descriptors; full generated-media cold reexecution pending. No fresh model execution or independent gradient recomputation.",source_scope:{math:I.pinText(mathSource),gzip:I.pinText(gzipSource),core:"7df2baa1e8daac7fb930845b40462c78b96fcb2e",caller:"ca73850f68c5376e256ae06c2db56c0aa76d4ce4",transport:"d4ecfb94942a71c2bb8bd4244da810ddcd1ff299"},native_executions:0,models:0,H_calls:0,refs_changed:0,scope:"Completed ACCEPT/HOLD/PROJECTED_F32_BALL_REJECT only. Definite native failures use separate actual failure closure; UNKNOWN is never closed."};
}
