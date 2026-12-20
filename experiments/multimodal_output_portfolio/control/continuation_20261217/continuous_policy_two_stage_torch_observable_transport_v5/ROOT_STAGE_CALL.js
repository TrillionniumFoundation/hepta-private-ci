// ROOT only, after reviewing the complete frozen package and normal upload/file_info.
const STATE_KEY = "ndu_index3_observable_transport_v5_stage_original_start";
const upload = load("ndu_index3_observable_transport_v5_upload");
if (upload?.verified !== true || upload.phase !== "uploaded_file_verified"
    || upload.wire_path !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5.STAGE_INPUT.json"
    || upload.wire_size !== 1046422
    || upload.wire_sha256 !== "65ef760a300a9faf3f4f4583f7d5b12847f33a657e7532428e07a483e6fc2988") {
  throw new Error("Normal complete-file upload observation is required before staging");
}
if (load(STATE_KEY) !== undefined) throw new Error("Original v5 stage attempt already retained; no automatic replay.");
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name:"TrillionniumFoundation/hepta-private-ci",
  blob_sha:"4ae7335fb7e731ebd7ff97b9ef5b422bc3f5e3c3"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen transport-v5 stage request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop" || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-stage-v5"
    || request.timeout_seconds !== 110 || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15 || request.stdin !== ""
    || request.args[7] !== "502546694a4296caafd05583e8a1f1e5d83457eb3a1f32b90b0a413fd137ca00"
    || request.args[9] !== "65ef760a300a9faf3f4f4583f7d5b12847f33a657e7532428e07a483e6fc2988") {
  throw new Error("Frozen stage identity or carrier budget mismatch");
}
store(STATE_KEY,{phase:"dispatch_pending",request_blob:"4ae7335fb7e731ebd7ff97b9ef5b422bc3f5e3c3"});
try {
  const result = await tools.mcp__codex_apps__h_process_start(request);
  store(STATE_KEY,{phase:"original_response",result});
  text(result);
} catch (error) {
  store(STATE_KEY,{phase:"dispatch_error_outcome_not_inferred",error:String(error)});
  throw error;
}
