// ROOT-only reviewed dispatch; this file has not been executed by the author.
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name: "TrillionniumFoundation/hepta-private-ci",
  blob_sha: "2b49b3133faccf4de3e5624d69da43c28924e319"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen observable-v2 stage request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop"
    || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-stage-v2"
    || request.timeout_seconds !== 110
    || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15) {
  throw new Error("Frozen stage identity or carrier budget mismatch");
}
const result = await tools.mcp__codex_apps__h_process_start(request);
store("ndu_index3_observable_v2_stage_original_start", result);
text(result);
