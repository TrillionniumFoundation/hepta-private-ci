/* Deterministic source-only fresh-cohort closure assembly. No I/O or model execution. */
function utf8Bytes(s){const a=[];for(const ch of s){const c=ch.codePointAt(0);if(c<128)a.push(c);else if(c<2048)a.push(192|(c>>6),128|(c&63));else if(c<65536)a.push(224|(c>>12),128|((c>>6)&63),128|(c&63));else a.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));}return a;}
function base64Text(s){const a=utf8Bytes(s),t="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";let out="";for(let i=0;i<a.length;i+=3){const b=a[i+1],c=a[i+2],v=(a[i]<<16)|((b??0)<<8)|(c??0);out+=t[(v>>>18)&63]+t[(v>>>12)&63]+(i+1<a.length?t[(v>>>6)&63]:"=")+(i+2<a.length?t[v&63]:"=");}return out;}
function sha256Bytes(bytes) {
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],a=Array.from(bytes),bits=BigInt(a.length)*8n;
 a.push(128);while(a.length%64!==56)a.push(0);for(let i=7;i>=0;i--)a.push(Number((bits>>BigInt(i*8))&255n));
 const ro=(v,n)=>(v>>>n)|(v<<(32-n)),w=new Array(64);
 for(let off=0;off<a.length;off+=64){
  for(let t=0;t<16;t++)w[t]=((a[off+4*t]<<24)|(a[off+4*t+1]<<16)|(a[off+4*t+2]<<8)|a[off+4*t+3])>>>0;
  for(let t=16;t<64;t++){const x=w[t-15],y=w[t-2],s0=ro(x,7)^ro(x,18)^(x>>>3),s1=ro(y,17)^ro(y,19)^(y>>>10);w[t]=(w[t-16]+s0+w[t-7]+s1)>>>0;}
  let [aa,b,c,d,e,f,g,hh]=h;
  for(let t=0;t<64;t++){const s1=ro(e,6)^ro(e,11)^ro(e,25),ch=(e&f)^(~e&g),t1=(hh+s1+ch+K[t]+w[t])>>>0,s0=ro(aa,2)^ro(aa,13)^ro(aa,22),maj=(aa&b)^(aa&c)^(b&c),t2=(s0+maj)>>>0;hh=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=aa;aa=(t1+t2)>>>0;}
  const v=[aa,b,c,d,e,f,g,hh];for(let i=0;i<8;i++)h[i]=(h[i]+v[i])>>>0;
 }
 return h.map(x=>x.toString(16).padStart(8,"0")).join("");
}
function exactIntegerJSON(s) {
 // The original raw JSON is archived separately; only metadata comparison uses this view.
 let out="",i=0;
 while(i<s.length){
  const c=s[i];
  if(c==='"'){const begin=i++;while(i<s.length){if(s[i]==="\\"){i+=2;continue;}if(s[i++]==='"')break;}out+=s.slice(begin,i);continue;}
  if(c==="-"||(c>="0"&&c<="9")){const begin=i++;while(i<s.length&&/[0-9eE+.\-]/.test(s[i]))i++;const token=s.slice(begin,i);
   out+=(/^-?[0-9]+$/.test(token)&& (BigInt(token)>9007199254740991n||BigInt(token)<-9007199254740991n))?JSON.stringify(token):token;continue;
  }
  out+=c;i++;
 }
 return JSON.parse(out);
}

function buildFreshCohortClosure(input, sourcePin, inputPin) {
 function must(value, why) { if (!value) throw Error(why); }
 const bytePin=raw=>({bytes:utf8Bytes(raw).length,sha256:sha256Bytes(utf8Bytes(raw))});
 const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const j=JSON.parse, old=j(input.old_authorized_closure_raw), oldFamily=j(input.old_family_raw);
 must(bytePin(input.old_authorized_closure_raw).sha256==="5a7ecc069e33224578545efd7824250d7eb663461db0825d68cb91a492d0efd2","original authorized closure");
 must(bytePin(input.old_family_raw).sha256==="298feec3dd3237b7c5b059f13a059ee4038809156890df8a24535563f903996d","original complete comparison family");
 must(old.execution_authorized===true&&old.backend==="H_CPU_FIXED","unchanged qualified backend provenance");
 const family=j(input.family_raw), protocol=j(input.protocol_raw), freeze=j(input.source_freeze_raw);
 must(bytePin(input.family_raw).sha256==="322a9adb26e3ecc5ec7edcccd2d22bfdc3c5c4439ee074553aa4e468fe4333de","new full family source");
 must(bytePin(input.protocol_raw).sha256==="620375049a036ba55222bcd61972976a3dbfa452a3633b1be883ed8b71d90a6c","reviewed single-job design");
 for(const field of ["original9","original20_quality_pairs","endpoint_count","endpoints","quality_family","retention_family","joint_error_control","finite_failure_policy","backend_seal","statistical_assumptions"])must(equal(family[field],oldFamily[field]),"changed scientific/hypothesis field "+field);
 must(equal(j(input.seeds_raw),Array.from({length:1024},(_,i)=>4300000+i)),"exact1024 fresh seeds");
 must(bytePin(input.seeds_raw).sha256===family.seed_contract.seed_file_sha256&&equal(family.seed_contract.final_interval_inclusive,[4300000,4301023]),"new seed file/family join");
 must(protocol.execution_authorized===false&&protocol.science.new_worlds_executed_under_this_design===0&&protocol.science.all_weights_and_six_training_selections_unchanged===true,"design state and frozen candidates");
 must(equal(protocol.science.exact_endpoint_order,family.endpoints.map(e=>e.id)),"all15 labels in exact order");
 const prefix=j(input.old_prefix_raw), retirement=j(input.retirement_raw);
 must(prefix.status==="UNPROVEN_UNRESOLVED_ORIGINAL_LAUNCH"&&prefix.all16_terminal===false&&prefix.formal_statistics_computed===false&&prefix.model_quality_outputs_inspected_by_controller===false,"old incomplete study kept unproven and unseen for selection");
 must(equal(prefix.complete_chunk_indices,[0,1,2,3,4,5,7])&&equal(prefix.undispatched_chunk_indices,[8,9,10,11,12,13,14,15]),"full original prefix/undispatched accounting");
 must(retirement.old_inference_permanently_retired===true&&retirement.no_original_request_reissued===true&&retirement.old_partial_quality_not_used_for_selection===true&&equal(retirement.permanently_undispatched_chunk_indices,[8,9,10,11,12,13,14,15]),"retired original inference and dispatch");
 const prep=j(input.preparation_result_raw), fixtures=j(input.fixture_result_raw), native=j(input.preparation_native_raw);
 must(prep.status==="SOURCE_PREPARATION_PASS"&&prep.AST_parse_pass===true&&prep.original_just_fmt.returncode===0&&prep.synthetic_checks===24,"actual bounded source preparation");
 must(fixtures.status==="SYNTHETIC_SOURCE_CHECKS_PASS"&&fixtures.case_count===24&&fixtures.cases.length===24,"all24 actual new synthetic checks");
 for(const field of ["new_model_forwards","new_worlds","new_activations","new_optimizer_steps","actual_cgroup_capture_calls"])must(fixtures[field]===0,"fixture no-work scope "+field);
 must(fixtures.metadata_is_explicitly_synthetic===true&&fixtures.not_an_actual_runtime_qualification===true,"synthetic checks not overstated as model qualification");
 must(prep.synthetic_check_result_pin.sha256===bytePin(input.fixture_result_raw).sha256&&native.actual_result_pin.sha256===bytePin(input.preparation_result_raw).sha256&&native.synthetic_result_pin.sha256===bytePin(input.fixture_result_raw).sha256,"actual source result chain");
 const start=exactIntegerJSON(native.raw_start_text), status=exactIntegerJSON(native.raw_authoritative_status_text);
 must(start.reused===false&&start.job.id===native.job_id&&status.job_id===native.job_id&&start.job.host==="rog"&&start.launch.ok===true&&start.launch.backend==="systemd","original one-time metadata job identity");
 must(equal(start.job.args,native.request.args)&&start.job.executable===native.request.executable,"exact original metadata request arguments");
 must(status.state==="succeeded"&&status.exit_code===0&&status.output_complete===true&&status.output_durable===true&&status.terminal_publication_confirmed===true&&!status.timed_out&&!status.cancelled,"source preparation durable success");
 must(freeze.execution_authorized===false&&freeze.new430_worlds===0&&freeze.actual5_H_science_source_full_readback_equal===true&&freeze.source_AST_pass===true,"actual fresh source freeze");
 must(input.actual_5_science_source_full_H_readback===true&&input.actual_driver_full_H_readback_sha256===prep.source_pins["final_driver.py"].sha256,"actual relocated driver bytes");
 must(input.science_git.commit==="9f0cc1549bf182377026641be83b0c15b2c247fa"&&input.science_git.full13_file_readback_verified===true&&equal(input.science_git,freeze.science_source_git),"complete final source Git readback");
 const pins=j(JSON.stringify(input.pinned_files));
 for(const [name,p]of Object.entries(pins)){must(!name.startsWith("/")&&!name.split("/").includes("..")&&!name.includes("\\")&&typeof p.path==="string"&&!p.path.startsWith("/")&&!p.path.split("/").includes("..")&&!p.path.includes("\\"),"relative immutable input path");
 must(Number.isInteger(p.bytes)&&p.bytes>0&&/^[0-9a-f]{64}$/.test(p.sha256),"canonical input pin");}
 for(const name of ["final_driver.py","collector.py","kernel_binding.py","final_worker.py","authenticated_records.py"])must(equal({bytes:pins[name].bytes,sha256:pins[name].sha256},prep.source_pins[name]),"actual prepared source "+name);
 for(const [name,raw]of [["FINAL_DESIGN.json",input.family_raw],["SINGLE_JOB_PROTOCOL.json",input.protocol_raw],["SEEDS.json",input.seeds_raw],["SOURCE_FREEZE.private.json",input.source_freeze_raw],["SOURCE_PREPARATION_RESULT.json",input.preparation_result_raw],["SOURCE_PREPARATION_FIXTURES_RESULT.json",input.fixture_result_raw],["SOURCE_PREPARATION_NATIVE.private.json",input.preparation_native_raw],["ORIGINAL420_PREFIX_LEDGER.json",input.old_prefix_raw],["ORIGINAL420_RETIREMENT.json",input.retirement_raw],["PARENT_ORIGINAL_AUTHORIZED_CLOSURE.json",input.old_authorized_closure_raw]])must(equal({bytes:pins[name].bytes,sha256:pins[name].sha256},bytePin(raw)),"captured immutable metadata "+name);
 for(const name of Object.keys(old.pinned_files).filter(n=>!["final_driver.py","collector.py","kernel_binding.py","final_worker.py","authenticated_records.py","FINAL_DESIGN.json"].includes(n)))must(equal(pins[name],old.pinned_files[name]),"old qualified asset changed "+name);
 const relative=path=>{must(path.startsWith(input.root+"/"),"existing study root");return path.slice(input.root.length+1);};
 const sourceRoot=input.actual_driver_path.slice(0,input.actual_driver_path.lastIndexOf("/"));
 must(sourceRoot===input.root+"/final_single_job_cohort430_v1","unchanged source ROOT resolution");
 pins["closure_assembly.js"]={path:relative(sourceRoot+"/closure_assembly.js"),...sourcePin};
 pins["CLOSURE_ASSEMBLY_INPUT.private.json"]={path:relative(sourceRoot+"/CLOSURE_ASSEMBLY_INPUT.private.json"),...inputPin};
 const nativeExecution={host:"rog",executable:old.native_execution.executable,
  argv_prefix:["-I","-B","-X","pycache_prefix=/dev/null",input.actual_driver_path],
  idempotency_key:"wsp3fa-babyai-fresh-cohort430-singlejob-20261202-v1",
  native_task_count:1,cohort_index:2,cpu_quota_percent:100,memory_max_bytes:8589934592,timeout_seconds:1200,
  env:old.native_execution.env,execution_mode:"operator",platform:"linux",
  ack_loss_recovery:"original_unknown_plus_kernel_launch_and_durable_terminal_v1"};
 const closure={
  schema:"hepta.babyai.fresh_cohort.execution_closure.v1",execution_authorized:false,root_final_unlock_still_required:true,
  backend:"H_CPU_FIXED",cohort_index:2,source_git:input.science_git,git_readback_all_sources_equal:true,
  final_design_sha256:bytePin(input.family_raw).sha256,authenticated_records_source_sha256:pins["authenticated_records.py"].sha256,
  input_manifest_sha256:old.input_manifest_sha256,qualification_result_sha256:old.qualification_result_sha256,
  qualification_native_job_id:old.qualification_native_job_id,pinned_files:pins,archived_source_names:Object.keys(pins).sort(),
  fixed_profile:old.fixed_profile,native_execution:nativeExecution,
  driver_limits:{whole:1160,setup_science:1080,archive:67108864,uncompressed:100663296,rss:8589934592,file:134217728},
  artifact_limits:{archive_bytes:67108864,uncompressed_bytes:100663296,members:2048},
  activation:{original_inference_retired:true,new_cohort_only_formal_inference:true,
   old_remaining_waves_permanently_undispatched:[8,9,10,11,12,13,14,15],
   original_retirement_sha256:bytePin(input.retirement_raw).sha256,
   original_prefix_ledger_sha256:bytePin(input.old_prefix_raw).sha256,
   old_actual_unresolved_cost:"Unknown; retained explicitly. Requested resources are not claimed as observed cgroups.",
   late_original_evidence:"Forensic/descriptive only. No pooling, substitution, selecting the better trial or resumed old dispatch."},
  whole_job_contract:{native_tasks:1,scientific_child_order:Array.from({length:16},(_,i)=>i),concurrent_scientific_children:1,
   full_cohort_seeds:[4300000,4301023],source_capture_count:1,input_archive_extraction_count:1,whole_archive_count:1,
   actual_cgroup_snapshots:34,new_model_constructors:96,actual_episode_instances:22528,
   label_episode_slots:30720,max_episode_steps:64,structural_policy_forward_request_ceiling:1441792,
   first_failed_child_stops_later_segments:true,no_partial_formal_statistics:true,no_automatic_repeat_request:true,
   ancestry_and_order_proof:"One actual original unit/nonce/digest/boot plus direct-child PIDs and ordered same-boot monotonic snapshots; no cross-clock concurrency inference."},
  completed_preflight_gate_summary:{original_all15_qualification_sha256:old.qualification_result_sha256,
   independent_all15_artifact_audit_sha256:old.independent_qualification_audit_sha256,
   same_qualified_engine_and_checkpoints:true,all_source_AST_pass:true,original_default_formatter_exit_code:0,
   original_formatter_scope:prep.original_just_fmt.scope_note,
   actual_new_synthetic_checks:24,new_synthetic_result_sha256:bytePin(input.fixture_result_raw).sha256,
   source_preparation_result_sha256:bytePin(input.preparation_result_raw).sha256,
   source_preparation_native_job:native.job_id,
   runtime_qualification_repeated:false,new_cohort_worlds_before_review:0},
  no_backend_switch_after_first_world:true,new_training_steps:0,new_parameter_search:0,
  old_study_retained_sha256:bytePin(input.old_authorized_closure_raw).sha256,
  known_limits:{...old.known_limits,
   original_trial:"Seven completed segments and one unresolved original launch remain a separate incomplete trial. No completed16-job claim.",
   single_job_cost:"Observed old CPU projection is not a completion guarantee; all new setup, failed work, child work and packaging count.",
   model_identity:"The qualified numerical engine and all15 policy identities are unchanged. Source-only synthetic checks do not establish global floating-point equivalence."},
  metadata_assembly:{source_sha256:sourcePin.sha256,input_sha256:inputPin.sha256,
   no_process_or_model_execution:true,full_original_family_comparison:true,new_family_only_fixed_seed_scope_and_study_accounting_changes:true}
 };
 return {closure,verification:{status:"ALL_FRESH_METADATA_GATES_PASS_EXECUTION_STILL_LOCKED",pinned_file_count:Object.keys(pins).length,
  full_unchanged_old_asset_count:Object.keys(old.pinned_files).length-6,new_source_file_count:5,
  actual_new_synthetic_checks:24,all15_policy_identities_unchanged:true,comparison_family_31_and10_unchanged:true,
  new_models:0,new_worlds:0,new_training_steps:0,original_UNKNOWN_retained:true}};
}
