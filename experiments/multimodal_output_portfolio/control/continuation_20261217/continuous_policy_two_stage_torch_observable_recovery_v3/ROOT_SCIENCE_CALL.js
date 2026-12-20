// ROOT only, after normal stage exit 0 and complete staging readback.
// ROOT has reported actual T operation 1a293377fff-774e-c30e stopped normally.
// This file has not been executed by the author and does not start a stage.
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name: "TrillionniumFoundation/hepta-private-ci",
  blob_sha: "879ee44c10a1243dc97d75b79fb4c2b03b78883f"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen observable-recovery-v3 science request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop"
    || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-science-v3"
    || request.timeout_seconds !== 120
    || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15
    || request.cwd !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v3") {
  throw new Error("Frozen science identity or carrier budget mismatch");
}
const result = await tools.mcp__codex_apps__h_process_start(request);
store("ndu_index3_observable_recovery_v3_science_original_start", result);
text(result);
