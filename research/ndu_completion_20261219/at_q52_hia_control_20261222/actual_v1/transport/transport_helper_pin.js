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
