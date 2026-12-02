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

function stableJSON(x) {
 if(x===null||typeof x!=="object")return JSON.stringify(x);
 if(Array.isArray(x))return "["+x.map(stableJSON).join(",")+"]";
 return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stableJSON(x[k])).join(",")+"}";
}
function pythonIdentityJSON(x) {
 if(x===null)return "null";
 if(typeof x==="boolean")return String(x);
 if(typeof x==="number"){
  if(Number.isSafeInteger(x))return String(x);
  if(x===0.00001)return "1e-05";
  throw Error("unexpected noninteger in frozen identity");
 }
 if(typeof x==="string"){if(/[^\x00-\x7f]/.test(x))throw Error("nonascii identity");return JSON.stringify(x);}
 if(Array.isArray(x))return "["+x.map(pythonIdentityJSON).join(",")+"]";
 return "{"+Object.keys(x).sort().map(k=>pythonIdentityJSON(k)+":"+pythonIdentityJSON(x[k])).join(",")+"}";
}
function assembleRecoveryClosure(inputRaw, sourceRaw, sourcePin) {
 const started=Date.now();
 const req=(ok,message)=>{if(!ok)throw Error(message);};
 const hash=s=>sha256Bytes(utf8Bytes(s));
 const pin=s=>({bytes:utf8Bytes(s).length,sha256:hash(s)});
 const equal=(a,b)=>stableJSON(a)===stableJSON(b);
 const input=JSON.parse(inputRaw);
 req(input.schema==="hepta.babyai.final.metadata_closure_recovery_input.v1","input schema");
 req(equal(pin(sourceRaw),sourcePin),"exact executing assembler source");
 req(hash(input.original_bindings_raw)==="5d7fb07af971f84375084fb36ca85f31eede1847c1041a41072ece4850124ba0","original reviewed55 binding manifest");
 const original=JSON.parse(input.original_bindings_raw),root=input.root;
 req(root==="/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-methods-recovery-20261202-v1","fixed existing study root");
 req(original.execution_authorized===false&&original.schema==="hepta.babyai.final.private_input_bindings.v1","original assembly is not final authority");
 req(original.source_git.commit==="d893481bc03cfd4c67f72fc288d836cae4ca7fdd"
     &&original.source_git.tree==="940996a70a34ef7f52f540c9caf0f3c150055b82"
     &&original.source_git.full_readback_verified===true,"unchanged frozen scientific source");
 const originalUnknown=exactIntegerJSON(input.original_assembler_start_raw);
 req(originalUnknown.job.id==="1a2365c4fb0-50d7-3028"&&originalUnknown.job.host==="rog"
     &&originalUnknown.job.launch_state==="launch_unknown"&&originalUnknown.launch.state==="launch_unknown"
     &&originalUnknown.launch.automatic_retry===false,"original assembler uncertainty retained");
 req(input.original_assembler_replayed===false&&input.original_assembler_success_claimed===false
     &&input.new_model_forwards===0&&input.new_worlds===0&&input.new_optimizer_steps===0,"metadata-only independent recovery");
 const labels=["base","published_recompiled_native","external_wrapper_v2_goto","original101_bc_emb_head",
 "original101_f1_full","original101_ft_full_lwf","same_rule_bc_emb_head","same_rule_f1_full","same_rule_ft_full_lwf",
 "fc_only_torch_f32","fc_only_torch_f16","published_torch_f32","published_torch_f16","gauge_only_torch_f32","gauge_only_torch_f16"];
 const aliases={"original101_f1_full":"base","original101_ft_full_lwf":"base","same_rule_f1_full":"base","same_rule_ft_full_lwf":"base"};
 const constants={
 DESIGN:"298feec3dd3237b7c5b059f13a059ee4038809156890df8a24535563f903996d",
 ENDPOINTS:"a2518b8ba9a22d388eaca32dfd0f6d452855bca2abe4d7c0447b3b87aa499f7d",
 POLICY:"599385fa07fb1b323be7c35fa45495d6b1ce8ab3bbb4ebc8dcaf910ec94e39ce",
 ENGINE:"a64321f94486794e11d43603598ba2072411152a070537662d8c3f1b69408f29",
 STATS:"8c2becf57b5905b3cb156747cc4ffdfe18eab9766b1f3bb24ac38ca06832add5",
 SELECTION:"502e8e46e9ea95e33ddb23d35c38375bebc9bd639102c749837c0d98731dc423",
 SIX:"17091da10250c6ce04029b3bb108330703a21a15677ddad6c2f37cec1b3686a2"};
 const files=input.text_files,pins={},evidence=[];
 req(Object.keys(original.files).length===55,"complete original55 inputs");
 const relocated="final_h_cpu_evaluation_v1/final_driver_recovery_exact.py";
 for(const [name,expected] of Object.entries(original.files)){
  req(expected.origin.startsWith(root+"/"),"all original bytes remain in study root");
  const location=name==="final_driver.py"?relocated:expected.origin.slice(root.length+1);
  req(location&&!location.startsWith("/")&&!location.split("/").includes("..")&&!location.includes("\\"),"root-contained relative path");
  const expectedPin={bytes:expected.bytes,sha256:expected.sha256};
  if(Object.hasOwn(files,name)){
   req(equal(pin(files[name]),expectedPin),"exact captured UTF8 source or evidence: "+name);
   if(name==="PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json"){
    const info=JSON.parse(input.private_recovery_input_info_raw);
    req(info.path===expected.origin&&info.sha256===expected.sha256&&info.size===expected.bytes
       &&info.metadata.link_count===1,"large private input official full file pin");
   }else{
    const info=input.current_text_file_metadata[name];
    req(info&&info.path===expected.origin&&info.sha256===expected.sha256&&info.size===expected.bytes
       &&typeof info.version==="string"&&info.version,"current complete official text read: "+name);
   }
   evidence.push({name,mode:"full_UTF8_bytes_SHA_and_original_official_read_metadata"});
  }else{
   req(Object.hasOwn(input.binary_file_info_raw,name),"binary full file receipt: "+name);
   const info=JSON.parse(input.binary_file_info_raw[name]);
   req(info.path===expected.origin&&info.sha256===expected.sha256&&info.size===expected.bytes
       &&info.metadata.link_count===1&&typeof info.version==="string"&&info.version,"official descriptor file full hash: "+name);
   evidence.push({name,mode:"official_H_file_info_full_file_SHA_no_binary_copy",version:info.version});
  }
  pins[name]={path:location,...expectedPin};
 }
 const relocation=JSON.parse(input.relocated_driver_write_raw);
 req(relocation.sha256===pins["final_driver.py"].sha256&&relocation.size===pins["final_driver.py"].bytes
     &&relocation.written===pins["final_driver.py"].bytes,"byte-identical driver published create-only");
 req(input.relocated_driver_path===root+"/"+relocated,"actual driver path");
 req(files["final_driver.py"].includes("SOURCE_ROOT = Path(__file__).resolve().parent\nROOT = SOURCE_ROOT.parent"),
     "unchanged driver's existing root resolution");
 const parsed=name=>JSON.parse(files[name]);
 for(const [name,digest] of [["FINAL_DESIGN.json",constants.DESIGN],["ENDPOINTS.json",constants.ENDPOINTS],
 ["SIX_SELECTION_LINEAGE.json",constants.SELECTION],["SIX_FAMILY_COMPLETE.json",constants.SIX],
 ["rowwise_engine.py",constants.ENGINE],["exact_statistics.py",constants.STATS]])
  req(hash(files[name])===digest,"immutable scientific meaning: "+name);
 const design=parsed("FINAL_DESIGN.json"),endpoints=parsed("ENDPOINTS.json"),
       selection=parsed("SIX_SELECTION_LINEAGE.json"),six=parsed("SIX_FAMILY_COMPLETE.json");
 req(equal(design.endpoints.map(e=>e.id),labels)&&equal(endpoints.endpoints.map(e=>e.label),labels),"fixed15 labels/order");
 req(equal(endpoints.expected_identity_aliases,aliases)&&selection.status==="complete","aliases and complete selections");
 req(equal(endpoints.endpoints.map(e=>e.role),["baseline",...Array(10).fill("candidate"),...Array(4).fill("causal_control")]),"fixed promotion/control roles");
 const by=Object.fromEntries(endpoints.endpoints.map(e=>[e.label,e]));
 for(const item of design.endpoints){
  const binding=item.binding,actual=endpoints.weights[by[item.id].weight];
  if(Object.hasOwn(binding,"npz_sha256"))req(actual.sha256===binding.npz_sha256&&actual.canonical_sha256===binding.canonical_sha256,"exact design checkpoint");
  if(Object.hasOwn(binding,"same_checkpoint_as"))req(equal(actual,endpoints.weights[by[binding.same_checkpoint_as].weight]),"same checkpoint declaration");
 }
 for(const label of labels.slice(3,9)){
  const actual=endpoints.weights[by[label].weight],selected=selection.selected_bindings[label];
  for(const key of ["bytes","sha256","canonical_sha256"])req(actual[key]===selected[key],"complete selected training checkpoint");
 }
 req(by.external_wrapper_v2_goto.rule==="wrapper_v2_goto"&&by.external_wrapper_v2_goto.weight==="base","wrapper binding");
 for(const [alias,owner]of Object.entries(aliases)){
  const a=by[alias],b=by[owner];
  req(equal([a.weight,a.backend,a.rule??null],[b.weight,b.backend,b.rule??null]),"exact numerical alias");
 }
 req(design.quality_family.family_size===31&&design.quality_family.comparisons.length===31
     &&design.retention_family.K===10&&equal(design.retention_family.per_candidate_alpha_fraction,[1,400])
     &&equal(design.quality_family.alpha_fraction,[1,40]),"fixed complete31/K10 family");
 const manifest=parsed("INPUT_MANIFEST.json");
 req(manifest.files["official/weightcode/models/e14_policy.py"].sha256===constants.POLICY,"pinned module order source");
 for(const weight of Object.values(endpoints.weights))req(pins[weight.path].bytes===weight.bytes&&pins[weight.path].sha256===weight.sha256,"all six checkpoint full hashes");
 function terminal(status){
  req(status.state==="succeeded"&&typeof status.exit_code==="number"&&status.exit_code===0,"original terminal");
  req(["output_complete","output_durable","terminal_publication_confirmed"].every(k=>status[k]===true)
      &&status.timed_out===false&&status.cancelled===false
      &&Object.values(status.log_truncated).every(x=>x===false),"complete original durable terminal");
 }
 const qualification=parsed("QUALIFICATION_RESULT.json"),pre=parsed("QUALIFICATION_PRE_MODEL_SEAL.json"),qstatus=parsed("QUALIFICATION_NATIVE_STATUS.json");
 terminal(qstatus);
 req(qstatus.job_id==="1a235c5356b-50d7-2892"&&qualification.status==="complete"
     &&qualification.all_15_labels_qualified===true&&qualification.training_steps===0&&qualification.final_test_worlds===0,"original15 qualification");
 req(pre.runtime_identity_sha256===qualification.runtime_identity_sha256&&equal(pre.identity_aliases,aliases),"qualified identity anchors");
 const independent=parsed("ALL15_INDEPENDENT_AUDIT.json");
 req(independent.schema==="hepta.babyai.rowwise.independent-artifact-audit.v1"
     &&independent.status==="ARTIFACT_COHERENCE_PASS","independent audit");
 const needed={labels:15,unique_identities:11,probe_rows_checked:1111,episode_rows_checked:2816,
 final_validate_counts_unique_calls:11,final_validate_episode_existing_record_calls:2816,
 new_model_forward_calls:0,new_activation_calculations:0,new_worlds:0,new_fit_calls:0};
 for(const [key,value]of Object.entries(needed))req(typeof independent[key]==="number"&&independent[key]===value,"original audit actual counter");
 req(independent.final1024_accessed===false&&independent.final1024_unlocked===false
     &&independent.pinned_model_call_order_verified===true&&independent.all_episode_lifecycles_verified===true
     &&independent.final_counts_bridge.sha256===hash(files["authenticated_records.py"]),"actual final validator bridge");
 req(independent.source_seal_sha256===hash(files["ALL15_INDEPENDENT_SOURCE_SEAL.json"]),"audit source seal");
 const auditNative=parsed("ALL15_INDEPENDENT_NATIVE_CLOSURE.json");terminal(auditNative.status);
 req(auditNative.status.job_id===auditNative.job_id&&auditNative.source_seal_sha256===independent.source_seal_sha256,"original audit native chain");
 for(const [name,count] of [["COLLECTOR_FIXTURES_RESULT.json",24],["RESOURCE_FIXTURES_RESULT.json",10]]){
  const x=parsed(name);req(x.status==="passed"&&x.check_count===count&&x.new_model_forwards===0
      &&x.new_optimizer_steps===0&&x.new_worlds===0,"original zero-model fixture count");
 }
 const probe=parsed("KERNEL_PROBE_RESULT.json");
 req(probe.status==="passed"&&probe.actual_memory_max_bytes===8589934592
     &&equal(probe.actual_CPU_quota,{quota_microseconds:100000,period_microseconds:100000})
     &&probe.new_model_forwards===0&&probe.new_optimizer_steps===0&&probe.new_worlds===0,"original actual kernel probe");
 const pnative=parsed("PREFLIGHT_NATIVE_CLOSURE.json");
 req(pnative.status==="PREFLIGHT_NATIVE_CHAINS_VERIFIED"&&pnative.actual_kernel_original_file_info_versions_verified===true
     &&pnative.original_jobs.length===3,"original preflight authorities");
 req(hash(files["preflight_recovery.js"])==="7d23fb322d88e92bcb185633fb9530c829bc3e565cd60368962886b9f9c9e130","reviewed pure preflight verifier");
 const recover=new Function(files["preflight_recovery.js"]+";return verifyPreflightRecovery;")();
 const recomputed=recover(JSON.parse(files["PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json"]),pin(files["PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json"]));
 req(equal(recomputed.original_jobs,pnative.original_jobs)&&equal(recomputed.kernel_before_after,pnative.kernel_before_after)
     &&recomputed.actual_kernel_original_file_info_versions_verified===true,"independent original metadata recomputation");
 const runtimeSHA=hash(files["EXPECTED_RUNTIME.json"]),forwardSHA=hash(files["forward.py"]),identities={};
 for(const endpoint of endpoints.endpoints){
  const prior=pre.endpoint_identities[endpoint.label];
  req(hash(pythonIdentityJSON(prior.identity))===prior.sha256,"actual15 Python-canonical identity crosscheck");
  const identity={canonical_weights:endpoints.weights[endpoint.weight].canonical_sha256,backend:endpoint.backend,
   rule:endpoint.rule??null,epsilon:endpoint.backend.startsWith("torch")?0.00001:null,
   engine_sha256:constants.ENGINE,forward_sha256:forwardSHA,runtime_contract_sha256:runtimeSHA,batch_size:1};
  identities[endpoint.label]={identity,sha256:hash(pythonIdentityJSON(identity))};
 }
 for(const [alias,owner]of Object.entries(aliases))req(equal(identities[alias],identities[owner]),"full identity alias");
 const profile={runtime_contract_sha256:runtimeSHA,engine_sha256:constants.ENGINE,forward_sha256:forwardSHA,
  endpoint_declarations_sha256:constants.ENDPOINTS,endpoint_identities:identities,qualification_endpoint_identities:pre.endpoint_identities};
 const protocol=parsed("EXECUTION_PROTOCOL.design.json");
 req(protocol.native_evidence.request_keys.length===16&&new Set(protocol.native_evidence.request_keys).size===16,"fixed16 original requests");
 const env={OPENBLAS_NUM_THREADS:"1",OMP_NUM_THREADS:"1",MKL_NUM_THREADS:"1",NUMEXPR_NUM_THREADS:"1",
  VECLIB_MAXIMUM_THREADS:"1",PYGAME_HIDE_SUPPORT_PROMPT:"1",SDL_VIDEODRIVER:"dummy"};
 const native={host:"rog",executable:protocol.backend.interpreter,
  argv_prefix:["-I","-B","-X","pycache_prefix=/dev/null",root+"/"+pins["final_driver.py"].path],
  idempotency_keys:protocol.native_evidence.request_keys,cpu_quota_percent:100,memory_max_bytes:8589934592,
  timeout_seconds:600,env,execution_mode:"operator",platform:"linux",
  ack_loss_recovery:"original_unknown_plus_kernel_launch_and_durable_terminal_v1"};
 pins["closure_recovery_assembler.js"]={path:"final_h_cpu_evaluation_v1/closure_recovery_assembler.js",...sourcePin};
 pins["CLOSURE_RECOVERY_INPUT.private.json"]={path:"final_h_cpu_evaluation_v1/CLOSURE_RECOVERY_INPUT.private.json",...pin(inputRaw)};
 const closure={
  schema:"hepta.babyai.final.execution_closure.v1",execution_authorized:false,backend:"H_CPU_FIXED",
  source_git:original.source_git,git_readback_all_sources_equal:true,final_design_sha256:constants.DESIGN,
  authenticated_records_source_sha256:hash(files["authenticated_records.py"]),input_manifest_sha256:hash(files["INPUT_MANIFEST.json"]),
  qualification_result_sha256:hash(files["QUALIFICATION_RESULT.json"]),qualification_native_job_id:qstatus.job_id,
  pinned_files:pins,archived_source_names:Object.keys(pins).sort(),fixed_profile:profile,native_execution:native,
  driver_limits:{whole:560,setup_science:480,archive:67108864,uncompressed:100663296,rss:8589934592,file:134217728},
  artifact_limits:{archive_bytes:67108864,uncompressed_bytes:100663296},new_training_steps:0,no_backend_switch_after_first_world:true,
  completed_preflight_gate_summary:{qualification_all15:true,independent_audit:true,actual_final_record_validator_unique_calls:11,
   existing_episode_rows_validated:2816,synthetic_record_fixtures:24,synthetic_resource_fixtures:10,actual_kernel_probe:true,original_preflight_native_authorities:3},
  dispatch_causal_order_contract:{max_concurrent_tasks:2,waves:Array.from({length:8},(_,i)=>[2*i,2*i+1]),
   rule:"Before starting a new wave, obtain and persist both prior original jobs' official complete durable terminal receipts; persist the next-wave intent with the exact original job IDs/status SHA dependencies. No outcome-driven ordering or replacement.",
   proof_scope:"Causal observed-terminal barriers enforce max2. The collector wall-clock interval sweep is an additional consistency check that assumes comparable controller and remote clocks; it is not an independent cross-clock hardware proof. No clock offsets are adjusted.",
   journal_directory:"dispatch",on_failure_or_unrecovered_UNKNOWN:"Stop new dispatch; retain already running originals and complete prefixes. No retries."},
  preflight_native_closure_sha256:hash(files["PREFLIGHT_NATIVE_CLOSURE.json"]),
  independent_qualification_audit_sha256:hash(files["ALL15_INDEPENDENT_AUDIT.json"]),
  private_binding_manifest_sha256:hash(input.original_bindings_raw),
  known_limits:{
   original_bridge:"Seven original-rollout equality fields have no second raw copy; fixed source gate plus independent action/operation checks retained.",
   statistical_population:"Fixed-suite scores deterministic; future-task CP/McNemar interpretation assumes approximately IID pseudorandom seeded tasks.",
   training_comparison:"Original101 versus explicit-rule families have different information and historical runtime/compute budgets; no matched-information claim.",
   legacy_native_numeric_fingerprint:"Not authoritative. Full request_digest strings and original request/status nonce determine binding."},
  metadata_recovery:{
   implementation:"Separate pure-JavaScript SHA-bound metadata assembly; original Python assembler is not claimed to have executed.",
   original_python_assembler_job:"1a2365c4fb0-50d7-3028",original_python_assembler_ACK:"UNKNOWN_RETAINED",
   original_python_assembler_replayed:false,original_python_assembler_success_claimed:false,
   original_preflight_aggregator_job:"1a2362741f2-50d7-2e87",original_preflight_aggregator_ACK:"UNKNOWN_RETAINED",
   root,driver_relocation:"Identical21991-byte d893 driver is stored one level below the existing study root; its unchanged ROOT resolution selects this root.",
   no_weight_or_science_source_or_backend_changes:true,no_source_or_asset_copies_over_unknown_assembler_paths:true,
   complete_original_input_count:55,additional_metadata_sources:2,actual_H_current_text_readbacks:46,
   large_private_recovery_input_full_SHA_reconfirmed:true,current_binary_full_file_SHA_receipts:8,
   existing_qualification_identity_python_canonical_SHA_checks:15,
   evidence_scope:"Complete captured UTF8 strings and their original/current official readback metadata; native H descriptor-based full SHA for large immutable inputs. No new model, environment, fitting or final seed is read.",
   assembler_source_sha256:sourcePin.sha256,assembler_input_sha256:hash(inputRaw),
   assembly_cost_recorded_separately:true},
  new_final_worlds_before_closure_review:0,root_final_unlock_still_required:true};
 return {closure,verification:{status:"ALL_METADATA_GATES_PASS_FINAL_STILL_LOCKED",original_input_count:55,
  complete_pinned_files:Object.keys(pins).length,input_evidence:evidence,
  no_original_native_process_replayed:true,new_model_forwards:0,new_optimizer_steps:0,new_worlds:0,
  final1024_accessed:false,original_assembler_ACK_retained:"UNKNOWN",
  metadata_verification_wall_ms:Date.now()-started,CPU_seconds:null}};
}
