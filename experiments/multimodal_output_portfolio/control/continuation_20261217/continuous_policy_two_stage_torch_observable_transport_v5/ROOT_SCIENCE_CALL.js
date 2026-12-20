// ROOT only, after normal v5 stage exit0 and full STAGING/environment/input/wire-postimage review.
// The upload and stage callers never invoke this file. Author did not execute it.
const STATE_KEY = "ndu_index3_observable_transport_v5_science_original_start";
if (load(STATE_KEY) !== undefined) throw new Error("Original v5 science attempt already retained; no automatic replay.");
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name:"TrillionniumFoundation/hepta-private-ci",
  blob_sha:"452448cc81e5cb083c6ab8e8bbbc7f7280b21aef"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen transport-v5 science request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop" || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-science-v5"
    || request.timeout_seconds !== 120 || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15
    || request.cwd !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5"
    || request.args[6] !== "0bb0e8746577ceddbe07e59bd285f94f7ef153b0abab4f0133675d251ac47481") {
  throw new Error("Frozen science identity or carrier budget mismatch");
}
store(STATE_KEY,{phase:"dispatch_pending",request_blob:"452448cc81e5cb083c6ab8e8bbbc7f7280b21aef"});
try {
  const result = await tools.mcp__codex_apps__h_process_start(request);
  store(STATE_KEY,{phase:"original_response",result});
  text(result);
} catch (error) {
  store(STATE_KEY,{phase:"dispatch_error_outcome_not_inferred",error:String(error)});
  throw error;
}
