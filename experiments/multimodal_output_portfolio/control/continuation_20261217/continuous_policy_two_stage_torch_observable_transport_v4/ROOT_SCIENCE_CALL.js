// ROOT only, after normal v4 stage exit0 and full STAGING/environment/input/wire-postimage review.
// The upload and stage callers never invoke this file. Author did not execute it.
const STATE_KEY = "ndu_index3_observable_transport_v4_science_original_start";
if (load(STATE_KEY) !== undefined) throw new Error("Original v4 science attempt already retained; no automatic replay.");
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name:"TrillionniumFoundation/hepta-private-ci",
  blob_sha:"0aefc2755ba690944275fb7d46f2624fd87140d0"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen transport-v4 science request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop" || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-science-v4"
    || request.timeout_seconds !== 120 || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15
    || request.cwd !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4"
    || request.args[6] !== "0763f5e10942724b7e1256cf258a3e796016359e7821b21d369cc5ca9b8f1ada") {
  throw new Error("Frozen science identity or carrier budget mismatch");
}
store(STATE_KEY,{phase:"dispatch_pending",request_blob:"0aefc2755ba690944275fb7d46f2624fd87140d0"});
try {
  const result = await tools.mcp__codex_apps__h_process_start(request);
  store(STATE_KEY,{phase:"original_response",result});
  text(result);
} catch (error) {
  store(STATE_KEY,{phase:"dispatch_error_outcome_not_inferred",error:String(error)});
  throw error;
}
