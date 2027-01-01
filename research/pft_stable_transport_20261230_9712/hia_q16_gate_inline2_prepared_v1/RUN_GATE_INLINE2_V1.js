// Source-only inline-two-case coordinator. Defining this function performs no tool call.
// Root must verify the immutable source freeze and explicitly invoke it once.
// No old V1 context, candidate, mutation key, or UNKNOWN job is resumed.
async function runQ16GateInline2V1(rt) {
  "use strict";
  const KEY = "q16_gate_inline2_v1_actual_state";
  const PINS = {"Q16_DISTANCE_GATE12X128.core.json":{"bytes":22277,"sha256":"66a7f83192865b82df680ba29b99af0e3f1356e008eb1ab938cda8ca279a7291"},"WORKLOAD_INLINE2_V1.json":{"bytes":52562,"sha256":"ea01d9652495fda0342b2aad82ac799e95573f79aaf61997e29ee9429ac744dc"},"LITERAL_ORACLE_INLINE2_V1.json":{"bytes":1835,"sha256":"cb3374dbd38855b4decbdd2bd62956ea8771ee67f99e1c84973ed97cc41dc1d8"},"OBJECTIVE_FINITE_OBSERVATION_V1.json":{"bytes":237,"sha256":"31de18d82632788475553ea727f286f133269826792dd9be2ddd80faf4639028"},"COST_POLICY_V1.json":{"bytes":226,"sha256":"4474e2662c0a873af8fd1c96906f8695add6b6fe3f68fcd03d69ffad1b5dc753"},"REQUEST_SEQUENCE_INLINE2_V1.json":{"bytes":14436,"sha256":"fe777da31d6d57ca5f4048d67a4829ae7e3ece83b9d9dcdc97035c4ce1181ef2"}};
  const CONTRACT = "hepta.hia.agent-native.v1";
  const TOOLS = new Set(["hia_artifact","hia_context","hia_candidate","hia_verify","hia_emit","hia_evaluate","hia_read","process_wait"]);
  const now = () => Date.now();
  const byteLength = s => unescape(encodeURIComponent(s)).length;
  const clone = x => JSON.parse(JSON.stringify(x));
  const canonical = v => v && typeof v === "object" ? (Array.isArray(v) ? v.map(canonical) :
    Object.fromEntries(Object.keys(v).sort().map(k => [k,canonical(v[k])]))) : v;
  const same = (a,b) => JSON.stringify(canonical(a)) === JSON.stringify(canonical(b));
  const require = (ok, code) => { if (!ok) { const e = new Error(code); e.name = "ClientGateRejected"; throw e; } };
  require(rt && rt.tools && typeof rt.load === "function" && typeof rt.store === "function", "RUNTIME_INTERFACE");
  require(rt.load(KEY) === undefined, "ALREADY_ENTERED_NO_AUTOMATIC_RESTART");
  const state = {schema:"pft.q16.gate-inline2.actual.v1",status:"PREFLIGHT",steps:[],calls:[],
    artifacts:[],checks:[],pending_references:[],first_context_call_ms:null,
    client_deadline_ms:null,creation_attempted:0,unique_mutation_attempted:0,
    tool_calls_attempted:0,tool_calls_returned:0,read_pages:0,read_payload_bytes:0,
    adopted:0,model_calls:0,reference_calls:null,native_calls:null,
    cpu_seconds:null,peak_rss_bytes:null,server_cost:null,fully_verified_success:false};
  const save = () => rt.store(KEY, state);
  const note = text => { if (typeof rt.notify === "function") rt.notify(text); };
  const stop = (kind,message) => { const e=new Error(message); e.name=kind; throw e; };
  const response = raw => {
    let n = raw && raw.structuredContent;
    if (!n) {
      const texts = raw && Array.isArray(raw.content) ? raw.content.filter(x=>x.type==="text") : [];
      require(texts.length===1 && typeof texts[0].text==="string","TRANSPORT_JSON");
      n=JSON.parse(texts[0].text);
    }
    require(n && typeof n === "object","RESPONSE_OBJECT"); return n;
  };
  const reference = x => {
    require(x && typeof x.id==="string" && /^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,191}$/.test(x.id)
      && /^[0-9a-f]{64}$/.test(x.sha256)
      && /^hia:\/\/artifacts\/[A-Za-z0-9][A-Za-z0-9._~-]{0,191}$/.test(x.uri),"ARTIFACT_REFERENCE");
    return x;
  };
  const contextReference = x => {
    require(x && typeof x.id==="string" && /^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,191}$/.test(x.id)
      && /^[0-9a-f]{64}$/.test(x.sha256),"CONTEXT_REFERENCE"); return x;
  };
  const sameOperation = (a,b) => a && b && a.host===b.host && a.job_id===b.job_id && a.request_sha256===b.request_sha256;
  const newCallWindow = () => {
    const t=now();
    if (state.client_deadline_ms!==null && t>=state.client_deadline_ms)
      stop("ClientDeadlineStopped","No new operation after conservative 300-second client window; original binding preserved.");
    if(state.first_context_call_ms!==null && t<state.first_context_call_ms)
      stop("ClientClockRejected","Client clock moved backwards; no further new operation.");
  };
  async function rpc(tool,args,purpose) {
    require(TOOLS.has(tool),"TOOL_ALLOWLIST");
    require(state.tool_calls_attempted<80,"BOUNDED_TOOL_CALL_CAP");
    const rec={index:state.calls.length,tool,arguments:clone(args),purpose,
      dispatch_attempted:true,returned:false,response:null,error:null,start_ms:now(),elapsed_ms:null,
      state:"IN_FLIGHT_UNKNOWN_UNTIL_RESPONSE"};
    state.calls.push(rec);state.tool_calls_attempted++;
    const stepOwner=state.steps.find(x=>purpose===x.step+":initial");
    if(stepOwner) {
      require(stepOwner.attempted===false,"SINGLE_INITIAL_DISPATCH");
      stepOwner.attempted=true;state.unique_mutation_attempted++;
      if(stepOwner.step==="context")state.creation_attempted++;
    }
    save();
    try {
      const raw=await rt.tools["mcp__codex_apps__h_"+tool](args);
      rec.returned=true;state.tool_calls_returned++;rec.response=raw;
      rec.elapsed_ms=now()-rec.start_ms;rec.state="RETURNED_RAW";save();
      return raw;
    } catch(e) {
      rec.error={name:String(e?.name||"Error"),message:String(e?.message||e).slice(0,4096)};
      rec.elapsed_ms=now()-rec.start_ms;rec.state="TRANSPORT_UNKNOWN";save();throw e;
    }
  }
  // Exact-key reconciliation is the published terminal-result contract.
  // At most: initial call, immediate reconciliation, original wait, final reconciliation.
  async function operation(tool,args,label) {
    const remember=n=>{
      state.last_typed_response={label,response:clone(n)};
      const owner=state.steps.find(x=>x.step===label);
      if(owner)owner.last_typed_response=clone(n);
      save();return n;
    };
    newCallWindow();
    let n=remember(response(await rpc(tool,args,label+":initial")));
    require(n.contract_version===CONTRACT,"CONTRACT_VERSION");
    if(n.status==="rejected")stop("ServiceRejected",label+":"+n.error?.code);
    if(n.status==="completed")return n;
    require(n.status==="accepted"||n.status==="unknown","SEMANTIC_STATUS");
    const original=clone(n.operation);
    require(original && typeof original.host==="string" && typeof original.job_id==="string"
      && /^[0-9a-f]{64}$/.test(original.request_sha256),"ORIGINAL_OPERATION_IDENTITY");
    if(n.status==="accepted") {
      n=remember(response(await rpc(tool,args,label+":same-key-reconciliation")));
      require(n.contract_version===CONTRACT,"CONTRACT_VERSION");
      if(n.status==="completed")return n;
      if(n.status==="rejected")stop("ServiceRejected",label+":"+n.error?.code);
      require(sameOperation(original,n.operation),"RECONCILIATION_IDENTITY");
    }
    require(n.status==="accepted"||n.status==="unknown","SEMANTIC_STATUS");
    const terminal=response(await rpc("process_wait",
      {host:original.host,job_id:original.job_id,timeout_seconds:30},label+":original-wait"));
    if(terminal.state!=="succeeded"||terminal.exit_code!==0||terminal.output_complete!==true||terminal.output_durable!==true)
      stop("OriginalOperationUnresolved",label+": original terminal not established; do not resubmit a fresh key.");
    n=remember(response(await rpc(tool,args,label+":terminal-reconciliation")));
    require(n.contract_version===CONTRACT,"CONTRACT_VERSION");
    if(n.status==="rejected")stop("ServiceRejected",label+":"+n.error?.code);
    if(n.status!=="completed") {
      require(sameOperation(original,n.operation),"RECONCILIATION_IDENTITY");
      stop("OriginalOperationUnresolved",label+": typed original terminal still unavailable.");
    }
    return n;
  }
  async function readCritical(ref,label) {
    reference(ref);
    const rec={label,artifact:clone(ref),pages:[],text:"",complete:false,sha256:null};
    state.artifacts.push(rec);save();
    let cursor;
    for(let page=0;page<4;page++) {
      const args={artifact:ref,catalog_sha256:plan.installation.catalog_sha256,max_bytes:65536};
      if(cursor)args.cursor=cursor;
      const n=await operation("hia_read",args,"read:"+label+":"+page);
      require(n.status==="completed"&&same(n.result.artifact,ref)&&n.result.encoding==="utf8","READ_IDENTITY_ENCODING");
      const part=n.result.content;require(typeof part==="string"&&byteLength(part)<=65536,"PAGE_SIZE");
      state.read_pages++;state.read_payload_bytes+=byteLength(part);
      require(state.read_pages<=12&&state.read_payload_bytes<=786432,"CRITICAL_READ_CAP");
      rec.pages.push({arguments:clone(args),response:clone(n)});rec.text+=part;cursor=n.result.next_cursor;save();
      if(cursor===null) {
        rec.sha256=sha256Utf8(rec.text);require(rec.sha256===ref.sha256,"READ_COMPLETE_SHA");
        rec.complete=true;save();return JSON.parse(rec.text);
      }
      require(typeof cursor==="string"&&cursor.length>0,"ISSUED_CURSOR");
    }
    state.pending_references.push({artifact:clone(ref),cursor:cursor||null,reason:"critical JSON exceeds four pages"});
    save();stop("CriticalReadIncomplete",label);
  }
  const check = (label,ok) => { state.checks.push({label,passed:!!ok});save();require(ok,label); };
  const rejectAlternate = x => check("no_alternate_execution_profile",
    !["scalar_call_execution_profile","selfhost_execution_profile","selfhost_delivery_profile",
      "hosted_scalar_object_profile","typed_scalar_workspace_profile","complete_pipeline_source_profile"].some(k=>k in x));
  let plan,workload,literal;
  const results={};
  function resolve(v) {
    if(v&&typeof v==="object"&&!Array.isArray(v)&&v.$file_utf8) {
      const name=v.$file_utf8,pin=PINS[name];
      require(pin&&v.bytes===pin.bytes&&v.sha256===pin.sha256&&typeof rt.files[name]==="string","FROZEN_FILE_PLACEHOLDER");
      return rt.files[name];
    }
    if(v&&typeof v==="object"&&!Array.isArray(v)&&v.$completed_result) {
      const r=results[v.$completed_result];require(r && v.field in r,"COMPLETED_ISSUED_REFERENCE");
      return clone(r[v.field]);
    }
    if(Array.isArray(v))return v.map(resolve);
    if(v&&typeof v==="object")return Object.fromEntries(Object.entries(v).map(([k,x])=>[k,resolve(x)]));
    return v;
  }
  function verifyCheck(r,args,claim) {
    check(claim+":result",same(r.candidate,args.candidate)&&same(r.subject,args.subject)&&r.adopted===false);
    reference(r.verification_receipt);
    check(claim+":one_claim",Array.isArray(r.checks)&&r.checks.length===1);
    const c=r.checks[0],subject={...args.subject,context:args.context,target_profile:plan.profiles.target,
      candidate:args.candidate,candidate_core_sha256:plan.canonical_sha256,base_program:null,base_core_sha256:null};
    check(claim+":binding",c.schema==="hepta.hia.agent.proof-result.v1"&&c.claim===claim&&c.status==="proved"
      &&same(c.subject,subject)&&same(c.profile,plan.profiles.validation)&&same(c.validator,plan.profiles.validation)
      &&c.property?.id===claim&&same(c.checker?.installation,plan.installation)
      &&c.checker?.native_selection_sha256===plan.expected_native_selection_sha256
      &&c.execution_authority_granted===false&&c.global_safety_proved===false);
    reference(c.assumptions_artifact);reference(c.evidence_artifact);rejectAlternate(r);
  }
  save();
  try {
    for(const [name,pin]of Object.entries(PINS)) {
      const content=rt.files?.[name];
      require(typeof content==="string"&&byteLength(content)===pin.bytes&&sha256Utf8(content)===pin.sha256,"PRE_CONTEXT_FILE_"+name);
    }
    plan=JSON.parse(rt.files["REQUEST_SEQUENCE_INLINE2_V1.json"]);
    workload=JSON.parse(rt.files["WORKLOAD_INLINE2_V1.json"]);
    literal=JSON.parse(rt.files["LITERAL_ORACLE_INLINE2_V1.json"]);
    require(plan.mutation_requests===8&&plan.sequence.length===8&&same(plan.sequence.map(x=>x.step),
      ["core_artifact","workload_artifact","context","candidate","verify_core","emit","verify_encoding","evaluate"]),"PLAN");
    require(plan.budget.max_total_wall_ms===300000&&plan.budget.max_native_wall_ms===10000
      &&plan.budget.max_memory_bytes==="268435456"&&plan.budget.max_candidates===1&&plan.budget.max_model_tokens===0,"BUDGET");
    const raw=rt.files["Q16_DISTANCE_GATE12X128.core.json"],canonicalCore=raw.slice(0,-1);
    require(raw.endsWith("\n")&&sha256Utf8(raw)===plan.raw_core_sha256
      &&sha256Utf8(canonicalCore)===plan.canonical_sha256
      &&same(JSON.parse(raw),JSON.parse(canonicalCore)),"RAW_CANONICAL_PRECOMPUTED");
    require(workload.schema==="hepta.hia.agent.workload.v2"&&workload.cases.length===2&&literal.cases.length===2
      &&workload.warmup_iterations===0&&workload.repetitions===1
      &&same(workload.foreign_buffer_exports,[{function:"q16_distance_gate12x128",max_buffer_bytes:12384}])
      &&same(plan.foreign_buffer_exports,[["q16_distance_gate12x128",12384]]),"WORKLOAD");
    require(literal.query_raw_f32_hex==="c3000000"&&literal.query_little_endian_pattern_hex==="000000c3"
      &&literal.center_little_endian_pattern_hex==="0000800100000000"
      &&literal.dimension===128&&literal.centers===12
      &&literal.cases[0].radius_hex_le==="0000000000008000"
      &&literal.cases[1].radius_hex_le==="ffffffffffff7f00"
      &&same(literal.cases.map(x=>x.route),[1,0]),"HAND_LITERAL_CONTRACT");
    for(let i=0;i<2;i++) {
      const c=workload.cases[i],o=literal.cases[i];
      require(c.function==="q16_distance_gate12x128"
        &&same(c.arguments,[{bytes_hex:literal.query_little_endian_pattern_hex.repeat(128)},
          {bytes_hex:literal.center_little_endian_pattern_hex.repeat(1536)+o.radius_hex_le.repeat(12)}])
        &&same(c.expected,{status:"returned",values:[o.route],buffers:[
          {argument:0,kind:"readbuf",byte_length:512,sha256:literal.query_sha256},
          {argument:1,kind:"readbuf",byte_length:12384,sha256:o.body_sha256}]}),"LITERAL_EXPECTED_"+i);
    }
    for(const ref of Object.values(plan.reused_artifacts))reference(ref);
    state.preflight_passed=true;state.plan_sha256=PINS["REQUEST_SEQUENCE_INLINE2_V1.json"].sha256;save();
    for(const item of plan.sequence) {
      newCallWindow();
      const args=resolve(item.arguments);
      const rec={step:item.step,tool:item.tool,arguments:clone(args),attempted:false,response:null,validated:false};
      state.steps.push(rec);state.status=item.step+":PREPARED";save();
      if(item.step==="context") {
        require(state.creation_attempted===0,"SINGLE_CONTEXT");
        state.first_context_call_ms=now();state.client_deadline_ms=state.first_context_call_ms+300000;
      }
      save();
      const n=await operation(item.tool,args,item.step);rec.response=clone(n);save();
      const r=n.result;require(n.status==="completed"&&r&&typeof r==="object","COMPLETED_RESULT");
      if(item.step==="core_artifact"||item.step==="workload_artifact") {
        reference(r.artifact);
        const name=item.step==="core_artifact"?"Q16_DISTANCE_GATE12X128.core.json":"WORKLOAD_INLINE2_V1.json";
        check(item.step+":retained_identity",r.artifact.sha256===PINS[name].sha256
          &&r.byte_length===String(PINS[name].bytes)&&r.content_admitted_as_program===false
          &&r.execution_authority_granted===false);
      } else if(item.step==="context") {
        contextReference(r.context);reference(r.manifest);
        check("context:issued",r.context.sha256===r.manifest.sha256&&same(r.compiler_profile,plan.profiles.compiler)
          &&same(r.target_profile,plan.profiles.target)&&r.context_is_execution_authority===false&&r.resource_reservation_held===false);
        const m=await readCritical(r.manifest,"context_manifest");state.context_manifest=m;save();
        for(const k of ["baseline_program","budget","catalog_sha256","compiler_profile","target_profile","objective","workload"])
          check("context:"+k,same(m[k],args[k]));
        check("context:installation",same(m.installation,plan.installation)&&m.baseline_core_sha256===plan.canonical_sha256
          &&m.context_is_execution_authority===false&&m.resource_reservation_held===false
          &&same(m.foreign_buffer_exports,plan.foreign_buffer_exports)&&m.target_observation?.system==="Linux"
          &&m.target_observation?.machine==="x86_64"&&m.target_observation?.observation_only===true);
        rejectAlternate(m);
      } else if(item.step==="candidate") {
        reference(r.candidate);reference(r.diagnostics);
        check("candidate:admission",r.candidate.sha256===plan.canonical_sha256&&r.core_admitted===true
          &&r.base_program===null&&r.behavior_equivalence_proved===false&&r.adopted===false);
        const d=await readCritical(r.diagnostics,"candidate_diagnostics");
        check("candidate:canonical_diagnostics",d.schema==="hepta.hia.agent.candidate-diagnostics.v1"
          &&d.whole_program_checked===true&&d.input_sha256===plan.canonical_sha256&&d.core_sha256===plan.canonical_sha256);
      } else if(item.step==="verify_core") {
        verifyCheck(r,args,"core_admission");
      } else if(item.step==="emit") {
        reference(r.native_artifact);reference(r.build_receipt);
        check("emit:direct",same(r.candidate,args.candidate)&&same(r.backend_profile,plan.profiles.backend)
          &&same(r.target_profile,plan.profiles.target)&&r.codegen_backend==="hia-direct"&&r.llvm_codegen_used===false
          &&r.external_assembler_used===false&&r.linker_used===true&&r.native_execution_observed===false&&r.adopted===false);
        rejectAlternate(r);
        const b=await readCritical(r.build_receipt,"build_receipt"),nb=b.native_build;
        check("build:bindings",b.schema==="hepta.hia.agent.build.v1"&&same(b.context,args.context)
          &&same(b.candidate,args.candidate)&&same(b.native_artifact,r.native_artifact)
          &&same(b.installation,plan.installation)&&same(b.backend_profile,plan.profiles.backend)
          &&same(b.target_profile,plan.profiles.target)&&same(b.verification_receipts,args.verification_receipts)
          &&same(b.codegen,args.codegen)&&b.output_kind==="shared"&&b.core_sha256===plan.canonical_sha256
          &&b.machine_plan===null&&same(b.foreign_buffer_exports,plan.foreign_buffer_exports)
          &&same(b.signatures,plan.expected_signatures));
        reference(b.object_artifact);
        check("build:physical_bytes",nb?.schema==="hepta.hia.program.direct-native.v1"&&nb.ok===true
          &&nb.status==="native_emitted_not_executed"&&nb.kind==="shared"&&nb.core_sha256===plan.canonical_sha256
          &&nb.input_sha256===plan.canonical_sha256&&nb.artifact_sha256===r.native_artifact.sha256
          &&nb.object_sha256===b.object_sha256&&b.object_sha256===b.object_artifact.sha256
          &&same(nb.object_artifact,b.object_artifact)&&Array.isArray(nb.exports)
          &&same([...nb.exports].sort(),plan.expected_exports));
        check("build:no_fallback",nb.claims?.direct_machine_code===true&&nb.claims.llvm_codegen_used===false
          &&nb.claims.assembler_used===false&&nb.claims.fallback_used===false
          &&nb.claims.native_execution_qualified===false&&nb.claims.backend_refinement_proved===false);
      } else if(item.step==="verify_encoding") {
        verifyCheck(r,args,"encoding_check");
      } else if(item.step==="evaluate") {
        reference(r.evaluation_receipt);reference(r.measurements);reference(r.full_cost_ledger);
        check("evaluate:terminal",same(r.baseline_artifact,args.baseline_artifact)
          &&same(r.candidate_artifact,args.candidate_artifact)&&same(args.baseline_artifact,args.candidate_artifact)
          &&r.report_complete===true&&r.planned_workload_complete===true&&r.termination_confirmed===true
          &&r.outcome==="unchanged"&&r.adopted===false);
        rejectAlternate(r);
      } else stop("ClientGateRejected","UNKNOWN_PLAN_STEP");
      rec.validated=true;results[item.step]=clone(r);state.status=item.step+":VALIDATED";save();
      note("Q16 inline2："+item.step+" 原身份阶段已完成。");
    }
    state.status="CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT";
    state.fully_verified_success=false;state.results=results;save();
  } catch(e) {
    state.error={name:String(e?.name||"Error"),message:String(e?.message||e).slice(0,4096)};
    state.status="STOPPED_"+state.error.name;state.results=results;state.fully_verified_success=false;save();
  } finally {
    state.finished_client_ms=now();state.client_elapsed_ms=state.first_context_call_ms===null?null:
      state.finished_client_ms-state.first_context_call_ms;
    state.cost_scope="Client round-trip wall only; no whole server CPU/RSS. Preserve every raw call and failed attempt.";
    state.recovery="No automatic reinvocation. Observe only original issued host/job or exact original key/arguments.";
    save();
  }
  return clone(state);
}
function sha256Utf8(s) {
 const u=unescape(encodeURIComponent(s)), a=Array.from(u,c=>c.charCodeAt(0)), bits=a.length*8;
 a.push(128); while(a.length%64!==56)a.push(0);
 for(let i=7;i>=0;i--)a.push(Math.floor(bits/2**(8*i))&255);
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],rr=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let off=0;off<a.length;off+=64){
  const w=new Array(64);for(let i=0;i<16;i++)w[i]=((a[off+i*4]<<24)|(a[off+i*4+1]<<16)|(a[off+i*4+2]<<8)|a[off+i*4+3])>>>0;
  for(let i=16;i<64;i++){const s0=rr(w[i-15],7)^rr(w[i-15],18)^(w[i-15]>>>3),s1=rr(w[i-2],17)^rr(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;}
  let [aa,b,c,d,e,f,g,hh]=h;
  for(let i=0;i<64;i++){const S1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=(hh+S1+ch+K[i]+w[i])>>>0,S0=rr(aa,2)^rr(aa,13)^rr(aa,22),maj=(aa&b)^(aa&c)^(b&c),t2=(S0+maj)>>>0;hh=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=aa;aa=(t1+t2)>>>0;}
  [aa,b,c,d,e,f,g,hh].forEach((v,i)=>h[i]=(h[i]+v)>>>0);
 }
 return h.map(x=>x.toString(16).padStart(8,'0')).join('');
}
