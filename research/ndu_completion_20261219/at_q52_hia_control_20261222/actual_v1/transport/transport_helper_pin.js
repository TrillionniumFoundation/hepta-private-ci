// Root-authorized tool transport only; no compiler, native runner, Owner, host file or ref API.
async function hiaStage(stage, tool, args) {
  const reading=tool==="mcp__codex_apps__h_hia_read", ledgerKey=reading?"hia_exec:read_ledger":"hia_exec:mutation_ledger";
  const allowed = new Set(["mcp__codex_apps__h_hia_artifact", "mcp__codex_apps__h_hia_context",
    "mcp__codex_apps__h_hia_candidate", "mcp__codex_apps__h_hia_verify",
    "mcp__codex_apps__h_hia_emit", "mcp__codex_apps__h_hia_evaluate", "mcp__codex_apps__h_hia_read"]);
  if (!allowed.has(tool) || (!reading && !args.request_key.startsWith("ndu-at-q52-control-20261222-actual-v1-"))) throw Error("tool_or_key");
  let ledger = load(ledgerKey)||[];
  if (ledger.length >= (reading?256:11) || ledger.some(x => x.stage === stage)) throw Error("no_duplicate_or_extra_mutation");
  const repo = "TrillionniumFoundation/hepta-private-ci";
  const unpack = r => r.structuredContent && typeof r.structuredContent === "object" ?
    r.structuredContent : JSON.parse(r.content.filter(x => x.type === "text").map(x => x.text).join(""));
  async function keep(value) {
    const s = JSON.stringify(value) + "\n";
    const created = await tools.mcp__codex_apps__github_create_blob({repository_full_name:repo,content:s,encoding:"utf-8"});
    const sha = created.structuredContent.sha;
    const back = await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:repo,blob_sha:sha});
    if (back.structuredContent.content !== s) throw Error("immutable_readback");
    return {blob_sha:sha,...pin(s)};
  }
  const intent = await keep({schema:"hepta.ndu.at-q52.hia.intent.v1",sequence:ledger.length+1,
    stage,tool,args,plan:load("hia_exec:execution_plan_pin")});
  const index = ledger.length;
  ledger.push({sequence:index+1,stage,tool,args,intent,response:null,dispatch_state:"calling_original_key"});
  store(ledgerKey,ledger);
  const raw = await tools[tool](args);
  store("hia_exec:raw_stage:"+stage,raw);
  const responsePin = await keep({schema:"hepta.ndu.at-q52.hia.response.v1",intent,raw_response:raw});
  const first = unpack(raw);
  ledger = load(ledgerKey); ledger[index].response=responsePin;
  ledger[index].dispatch_state=first.status; store(ledgerKey,ledger);
  if (first.status === "completed" || first.status === "rejected") {
    store("hia_exec:terminal_response:"+stage,first); return first;
  }
  if (first.status !== "accepted" || !first.operation) throw Error("unknown_original_request_do_not_replay");
  const op=first.operation, observations=[];
  ledger[index].operation=op;store(ledgerKey,ledger);
  notify({stage,host:op.host,job_id:op.job_id,request_sha256:op.request_sha256});
  async function observe(kind, params) {
    if (params.host!==op.host || params.job_id!==op.job_id) throw Error("foreign_job_forbidden");
    const r=await tools["mcp__codex_apps__h_process_"+kind](params);
    observations.push({tool:"mcp__codex_apps__h_process_"+kind,args:params,raw_response:r});
    store("hia_exec:job_observations:"+stage,observations);
    return unpack(r);
  }
  let status=await observe("status",{host:op.host,job_id:op.job_id});
  for(let n=0;(status.exit_code==null || status.output_complete!==true || status.output_durable!==true || status.terminal_publication_confirmed!==true) && n<12;n++)
    status=await observe("wait",{host:op.host,job_id:op.job_id,timeout_seconds:30});
  let so=0,se=0,oh="",eh="",both=false;
  try {
  for(let n=0;n<64 && !both;n++) {
    const used=load("hia_exec:retained_content_bytes")||0;
    const pages=load("hia_exec:read_page_count")||0, limit=Math.min(16384,Math.floor((16777216-used)/2));
    if(pages>=256 || limit<=0) throw Error("retained_read_cap");
    store("hia_exec:read_page_count",pages+1);
    const rd=await observe("read",{host:op.host,job_id:op.job_id,limit,stdout_offset:so,stderr_offset:se});
    if(rd.job_id!==op.job_id)throw Error("job_read_identity");
    for(const [stream,old] of [[rd.stdout,so],[rd.stderr,se]]) {
      if(stream.offset!==old || !/^(?:[0-9a-f]{2})*$/.test(stream.bytes_hex) ||
        stream.bytes_hex.length/2>limit || stream.next_offset!==old+stream.bytes_hex.length/2)throw Error("stream_offsets");
    }
    so=rd.stdout.next_offset;se=rd.stderr.next_offset;oh+=rd.stdout.bytes_hex;eh+=rd.stderr.bytes_hex;
    store("hia_exec:retained_content_bytes",used+(rd.stdout.bytes_hex.length+rd.stderr.bytes_hex.length)/2);
    both=rd.stdout.eof && rd.stderr.eof;
    if(!both && rd.stdout.bytes_hex.length===0 && rd.stderr.bytes_hex.length===0)throw Error("incomplete_logs_no_relaunch");
  }
  } catch (error) {
    const partial=await keep({schema:"hepta.ndu.at-q52.hia.partial-observation.v1",operation:op,observations,stdout_hex:oh,stderr_hex:eh,error:String(error)});
    ledger=load(ledgerKey);ledger[index].partial=partial;store(ledgerKey,ledger);throw error;
  }
  const rawCompletion=await keep({schema:"hepta.ndu.at-q52.hia.raw-completion.v1",operation:op,observations,stdout_hex:oh,stderr_hex:eh});
  ledger=load(ledgerKey);ledger[index].raw_completion=rawCompletion;store(ledgerKey,ledger);
  const out=decodeURIComponent(oh.replace(/../g,x=>"%"+x)), err=decodeURIComponent(eh.replace(/../g,x=>"%"+x));
  const report=out.trim()===""?null:JSON.parse(out), m=load("hia_exec:current_manifest");
  const terminal=status.job_id===op.job_id && status.output_complete===true && status.output_durable===true &&
    status.terminal_publication_confirmed===true && status.exit_code!==null && both &&
    status.log_bytes.stdout.seen===so && status.log_bytes.stdout.stored===so &&
    status.log_bytes.stderr.seen===se && status.log_bytes.stderr.stored===se &&
    status.log_truncated.stdout===false && status.log_truncated.stderr===false &&
    status.log_errors.stdout===null && status.log_errors.stderr===null;
  const identity=report && report.request_sha256===op.request_sha256 &&
    report.tool===tool.replace("mcp__codex_apps__h_","") &&
    report.catalog_sha256===m.installation.catalog_sha256 &&
    report.worker_sha256===m.installation.worker_sha256 && report.backend_sha256===m.installation.backend_sha256;
  const completePin=await keep({schema:"hepta.ndu.at-q52.hia.operation-completion.v1",operation:op,
    observations,stdout_pin:pin(out),stderr_pin:pin(err),report,terminal,identity});
  ledger=load(ledgerKey);ledger[index].completion=completePin;
  ledger[index].dispatch_state=terminal?"complete_original_job":"incomplete_original_job";
  store(ledgerKey,ledger);
  if(!terminal || !identity || status.exit_code!==0 || status.cancelled || status.timed_out ||
     report.complete!==true || !report.response) throw Error("original_job_rejected_or_incomplete");
  store("hia_exec:terminal_response:"+stage,report.response);
  return report.response;
}
