// Append-only continuation of the frozen Variable24 qualification, explicitly admitted by Root.
// Defining this function performs no tool call. The first artifact registration is reconciled
// once externally using its EXACT original key/arguments; only its completed response is reused.
// Old failed state/source is unchanged. No context/build/VM/native existed in that failed prefix.
// Remaining original seven frozen mutations are each attempted once, with the original recovery contract.
async function runQ16Variable24ContinuationV1(rt) {
  "use strict";
  const KEY = "q16_variable24_v2_continuation_v1_actual_state";
  const PINS = {"Q16_CELL_INDEX_BOUNDED_V2.core.json":{"bytes":33359,"sha256":"85f21fd7b72cf0617585d5d551ef32c2bf2026b4c56027f8e7b7c84c932785aa"},"WORKLOAD_VARIABLE24_V2.json":{"bytes":55423,"sha256":"003585eee1ea904518e0f55e9e598981b0383675793cdf012a41255dd52d4bfd"},"LITERAL_ORACLE_VARIABLE24_V2.json":{"bytes":21358,"sha256":"2c0a4d2e29a8df90a378a5a8ed668387c8cbe9a60f7575c5aa5457f4262024b1"},"OBJECTIVE_FINITE_OBSERVATION_V1.json":{"bytes":237,"sha256":"31de18d82632788475553ea727f286f133269826792dd9be2ddd80faf4639028"},"COST_POLICY_V1.json":{"bytes":226,"sha256":"4474e2662c0a873af8fd1c96906f8695add6b6fe3f68fcd03d69ffad1b5dc753"},"REQUEST_SEQUENCE_VARIABLE24_V2.json":{"bytes":16196,"sha256":"427a8b13ed804f69877ee23c402b86fd0b883d3bf7d7a5a681e658204d26e4a8"}};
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
  const state = {schema:"pft.q16.variable24.actual.v2",status:"PREFLIGHT",steps:[],calls:[],
    artifacts:[],checks:[],pending_references:[],first_context_call_ms:null,
    client_deadline_ms:null,creation_attempted:0,unique_mutation_attempted:0,
    tool_calls_attempted:0,tool_calls_returned:0,read_pages:0,read_payload_bytes:0,
    adopted:0,model_calls:0,reference_calls:null,native_calls:null,
    cpu_seconds:null,peak_rss_bytes:null,server_cost:null,fully_verified_success:false};
  const save = () => rt.store(KEY, state);
  const note = text => { if (typeof rt.notify === "function") rt.notify(text); };
  const stop = (kind,message) => { const e=new Error(message); e.name=kind; throw e; };
  const response = raw => {
    require(raw && raw.isError !== true, "TRANSPORT_ERROR_RETAINED_NO_JSON_PARSE");
    let n = raw.structuredContent;
    if (!n) {
      const texts = raw && Array.isArray(raw.content) ? raw.content.filter(x=>x.type==="text") : [];
      require(texts.length===1 && typeof texts[0].text==="string","TRANSPORT_JSON");
      require(texts[0].text.trimStart().startsWith("{"),"TRANSPORT_NOT_JSON_OBJECT");
      try { n=JSON.parse(texts[0].text); } catch (_) { stop("TransportJSONRejected","Malformed JSON response retained; no next operation."); }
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
    plan=JSON.parse(rt.files["REQUEST_SEQUENCE_VARIABLE24_V2.json"]);
    require(rt.originalFailure && rt.originalFailure.status==="STOPPED_SyntaxError"
      &&rt.originalFailure.creation_attempted===0&&rt.originalFailure.steps.length===1
      &&rt.originalFailure.calls.length===1
      &&rt.originalFailure.calls[0].arguments.request_key===plan.sequence[0].arguments.request_key,
      "ORIGINAL_FIRST_REQUEST_ONLY");
    require(rt.discovery && same(rt.discovery.installation,plan.installation)
      &&Object.keys(plan.profiles).every(k=>same(rt.discovery.profiles[k],plan.profiles[k])),
      "CURRENT_INSTALLATION_AND_PROFILES_UNCHANGED");
    require(rt.reconciliation && same(rt.reconciliation.arguments,rt.originalRequest)
      &&rt.reconciliation.completed===true&&rt.reconciliation.attempts===1,
      "ONE_EXACT_REGISTRATION_RECONCILIATION");
    state.original_first_failure={status:rt.originalFailure.status,
      state_sha256:"fa0e4524facde3118e1210d9d9f2728b048b13ec2ed8426f1e9cb9c83ac77f35",
      request_key:rt.originalRequest.request_key,context_creation_attempted:0};
    state.registration_reconciliation=clone(rt.reconciliation);
    workload=JSON.parse(rt.files["WORKLOAD_VARIABLE24_V2.json"]);
    literal=JSON.parse(rt.files["LITERAL_ORACLE_VARIABLE24_V2.json"]);
    require(plan.mutation_requests===8&&plan.sequence.length===8&&same(plan.sequence.map(x=>x.step),
      ["core_artifact","workload_artifact","context","candidate","verify_core","emit","verify_encoding","evaluate"]),"PLAN");
    require(plan.budget.max_total_wall_ms===300000&&plan.budget.max_native_wall_ms===10000
      &&plan.budget.max_memory_bytes==="268435456"&&plan.budget.max_candidates===1&&plan.budget.max_model_tokens===0,"BUDGET");
    const raw=rt.files["Q16_CELL_INDEX_BOUNDED_V2.core.json"],canonicalCore=raw.slice(0,-1);
    require(raw.endsWith("\n")&&sha256Utf8(raw)===plan.raw_core_sha256
      &&sha256Utf8(canonicalCore)===plan.canonical_sha256
      &&same(JSON.parse(raw),JSON.parse(canonicalCore)),"RAW_CANONICAL_PRECOMPUTED");
    require(workload.schema==="hepta.hia.agent.workload.v2"&&workload.cases.length===24&&literal.cases.length===24
      &&workload.warmup_iterations===0&&workload.repetitions===1
      &&byteLength(rt.files["WORKLOAD_VARIABLE24_V2.json"])<65536
      &&same(workload.foreign_buffer_exports,[{function:"q16_cell_index_bounded_v2",max_buffer_bytes:33312}])
      &&same(plan.foreign_buffer_exports,[["q16_cell_index_bounded_v2",33312]]),"WORKLOAD");
    const fixtures=makeVariable24Fixtures(),descriptors=fixtures.cases.map(x=>x[1]),values=fixtures.cases.map(x=>x[2]);
    const allocated=fixtures.allocated,loans=fixtures.loans;
    const extent=d=>"bytes_hex" in d?d.bytes_hex.length/2:d.byte_length;
    require(literal.schema==="pft.q16-variable24.literal-oracle.v1"
      &&literal.source_core_sha256===plan.raw_core_sha256&&literal.entry==="q16_cell_index_bounded_v2"
      &&literal.dimension===128&&same(literal.valid_tested_counts,[1,2,12])
      &&literal.valid_N64_executed===false&&same(literal.expected_values,values),"HAND_LITERAL_CONTRACT");
    for(let i=0;i<24;i++) {
      const c=workload.cases[i],o=literal.cases[i],a=allocated[i],v=o.vm_expected;
      require(c.function==="q16_cell_index_bounded_v2"&&same(c.arguments,descriptors[i])
        &&c.arguments.slice(2).every(x=>Number.isInteger(x)&&x>=0&&x<=0xffffffff)
        &&o.index===i&&o.label===fixtures.cases[i][0]&&o.route===values[i]
        &&o.expected_generation_lo===descriptors[i][2]&&o.expected_generation_hi===descriptors[i][3]
        &&o.query_bytes===extent(descriptors[i][0])&&o.body_bytes===extent(descriptors[i][1])
        &&same(c.expected,{status:"returned",values:[values[i]],buffers:[
          {argument:0,kind:"readbuf",byte_length:o.query_bytes,sha256:o.query_sha256},
          {argument:1,kind:"readbuf",byte_length:o.body_bytes,sha256:o.body_sha256}]})
        &&v.allocation_attempts===a&&v.allocations===a&&v.frees===a
        &&v.owners_created===a&&v.owners_dropped===a&&v.peak_bytes===1024*a
        &&v.loans_started===loans[i]&&v.loans_ended===loans[i]
        &&v.live_owners===0&&v.live_bytes===0&&v.live_local_loans===0
        &&v.live_chains===0&&v.live_chain_nodes===0
        &&o.hand_quantizer_calls===fixtures.quantizer[i]
        &&o.hand_distance_coordinates===fixtures.distance[i],"LITERAL_EXPECTED_"+i);
    }
    for(const ref of Object.values(plan.reused_artifacts))reference(ref);
    state.preflight_passed=true;state.plan_sha256=PINS["REQUEST_SEQUENCE_VARIABLE24_V2.json"].sha256;save();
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
      let n;
      if(item.step==="core_artifact") {
        require(same(args,rt.originalRequest),"RECOVERY_EXACT_ORIGINAL_ARGUMENTS");
        n=clone(rt.reconciliation.completed_response);
        require(n.contract_version===CONTRACT&&n.status==="completed","RECOVERY_TYPED_COMPLETED");
        rec.reused_completed_reconciliation=true;rec.new_dispatch=false;
      } else n=await operation(item.tool,args,item.step);
      rec.response=clone(n);save();
      const r=n.result;require(n.status==="completed"&&r&&typeof r==="object","COMPLETED_RESULT");
      if(item.step==="core_artifact"||item.step==="workload_artifact") {
        reference(r.artifact);
        const name=item.step==="core_artifact"?"Q16_CELL_INDEX_BOUNDED_V2.core.json":"WORKLOAD_VARIABLE24_V2.json";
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
      note("Q16 variable24："+item.step+" 原身份阶段已完成。");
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
// Byte-only literal builder. No Core, VM, native, model or array inference.
function makeVariable24Fixtures() {
  const fill=(byte_length,fill_byte=0)=>({byte_length,fill_byte});
  const hex=bytes_hex=>({bytes_hex});
  function u32le(n) {
    if(!Number.isInteger(n)||n<0||n>0xffffffff)throw Error("U32_LITERAL");
    return [n&255,(n>>>8)&255,(n>>>16)&255,(n>>>24)&255].map(x=>x.toString(16).padStart(2,"0")).join("");
  }
  const header=(n,lo=0,hi=0)=>"5046544749563200"+u32le(2)+u32le(n)+u32le(lo)+u32le(hi)+u32le(128)+u32le(0);
  const rec=(center,radius="0000000000000000")=>u32le(center).repeat(128)+radius;
  const body=(records,lo=0,hi=0)=>header(records.length,lo,hi)+records.join("");
  const patch=(s,offset,replacement)=>s.slice(0,2*offset)+replacement+s.slice(2*offset+replacement.length);
  const b1=body([rec(0x01000000)]), b2=body([rec(0x01000000),rec(0x01000000)]);
  const q0=fill(512), qMinus128=hex("000000c3".repeat(128));
  const qLastNaN=hex("00000000".repeat(127)+"0000c07f");
  const b2BadCenter=patch(b2,32+520+127*4,u32le(0x02000001));
  const b2BadRadius=patch(b2,32+520+512,"0100000000008000");
  const cases=[
    ["n1_max_generation_hit",[q0,hex(body([rec(0x01000000)],0xffffffff,0xffffffff)),0xffffffff,0xffffffff],1],
    ["n2_high_generation_last_hit",[q0,hex(body([rec(0),rec(0x01000000)],1,0x80000001)),1,0x80000001],2],
    ["n12_last_hit",[q0,hex(body([...Array(11).fill(rec(0)),rec(0x01000000)],1,0x10000000)),1,0x10000000],12],
    ["n2_first_hit_order",[q0,hex(b2),0,0],1],
    ["n1_miss",[q0,hex(body([rec(0)])),0,0],0],
    ["n1_closed_radius_cap",[qMinus128,hex(body([rec(0x01800000,"0000000000008000")])),0,0],1],
    ["n1_radius_cap_minus_one",[qMinus128,hex(body([rec(0x01800000,"ffffffffffff7f00")])),0,0],0],
    ["generation_high_mismatch",[q0,hex(body([rec(0x01000000)],1,1)),1,2],0x80000003],
    ["generation_low_mismatch_at_max",[q0,hex(body([rec(0x01000000)],0xffffffff,0xffffffff)),0xfffffffe,0xffffffff],0x80000003],
    ["last_center_invalid_before_first_hit",[q0,hex(b2BadCenter),0,0],0x80000001],
    ["last_radius_invalid_before_first_hit",[q0,hex(b2BadRadius),0,0],0x80000001],
    ["last_query_nan_before_first_hit",[qLastNaN,hex(b1),0,0],0x80000000],
    ["finite_query_out_of_domain",[hex("010080c3"+"00000000".repeat(127)),hex(b1),0,0],0x80000000],
    ["query_length_precedes_empty_body",[fill(0),fill(0),0,0],0x80000000],
    ["body_short_header",[q0,fill(31),0,0],0x80000001],
    ["bad_magic",[q0,hex(patch(b1,0,"00")),0,0],0x80000001],
    ["bad_version",[q0,hex(patch(b1,8,u32le(1))),0,0],0x80000001],
    ["zero_count",[q0,hex(header(0)),0,0],0x80000001],
    ["count_65",[q0,hex(header(65)),0,0],0x80000001],
    ["bad_dimension",[q0,hex(patch(b1,24,u32le(127))),0,0],0x80000001],
    ["bad_reserved",[q0,hex(patch(b1,28,u32le(1))),0,0],0x80000001],
    ["wrong_extent",[q0,hex(b1+"00"),0,0],0x80000001],
    ["body_error_precedes_query_value_error",[qLastNaN,hex(b2BadRadius),0,0],0x80000001],
    ["generation_error_precedes_record_error",[q0,hex(b2BadCenter),0,1],0x80000003]
  ];
  const allocated=[1,1,1,1,1,1,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0];
  const loans=[256,257,267,256,129,256,256,0,0,0,0,127,0,0,0,0,0,0,0,0,0,0,0,0];
  const quantizer=[128,128,128,128,128,128,128,0,0,0,0,128,1,0,0,0,0,0,0,0,0,0,0,0];
  const distance=[128,129,139,128,1,128,128,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0];
  return {cases,allocated,loans,quantizer,distance};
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
