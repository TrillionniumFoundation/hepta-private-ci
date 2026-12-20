// ROOT only, after normal stage exit 0 and complete staging readback.
// ROOT has reported actual T operation 1a293377fff-774e-c30e stopped normally.
// This file has not been executed by the author and does not start a stage.
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name: "TrillionniumFoundation/hepta-private-ci",
  blob_sha: "be2525e55b13f25865183440d18b27ae9793b5e7"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen observable-v2 science request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop"
    || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-science-v2"
    || request.timeout_seconds !== 120
    || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15
    || request.cwd !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v2") {
  throw new Error("Frozen science identity or carrier budget mismatch");
}
const result = await tools.mcp__codex_apps__h_process_start(request);
store("ndu_index3_observable_v2_science_original_start", result);
text(result);
