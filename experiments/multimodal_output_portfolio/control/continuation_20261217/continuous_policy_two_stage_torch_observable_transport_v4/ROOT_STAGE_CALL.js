// ROOT only, after reviewing the complete frozen package and normal upload/file_info.
const STATE_KEY = "ndu_index3_observable_transport_v4_stage_original_start";
const upload = load("ndu_index3_observable_transport_v4_upload");
if (upload?.verified !== true || upload.phase !== "uploaded_file_verified"
    || upload.wire_path !== "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v4.STAGE_INPUT.json"
    || upload.wire_size !== 1045638
    || upload.wire_sha256 !== "99d7869d5379783b64d6ca2c347d25fc00c791062bf77d2ce23c92d63ca08d2d") {
  throw new Error("Normal complete-file upload observation is required before staging");
}
if (load(STATE_KEY) !== undefined) throw new Error("Original v4 stage attempt already retained; no automatic replay.");
const fetched = await tools.mcp__codex_apps__github_fetch_blob({
  repository_full_name:"TrillionniumFoundation/hepta-private-ci",
  blob_sha:"5a9701f215196e3ff3033c3cb4e3f1e7a3bfc508"
});
if (fetched.isError || typeof fetched.structuredContent?.content !== "string") {
  throw new Error("Frozen transport-v4 stage request unavailable");
}
const request = JSON.parse(fetched.structuredContent.content);
if (request.host !== "desktop" || request.idempotency_key !== "ndu-two-stage-index3-torch-observable-stage-v4"
    || request.timeout_seconds !== 110 || request.memory_max_bytes !== 134217728
    || request.cpu_quota_percent !== 100 || request.nice !== 15 || request.stdin !== ""
    || request.args[7] !== "58378b3ece84d9f0c87945b5606d27526350cb7664d434796d8aa4be2c65e2e8"
    || request.args[9] !== "99d7869d5379783b64d6ca2c347d25fc00c791062bf77d2ce23c92d63ca08d2d") {
  throw new Error("Frozen stage identity or carrier budget mismatch");
}
store(STATE_KEY,{phase:"dispatch_pending",request_blob:"5a9701f215196e3ff3033c3cb4e3f1e7a3bfc508"});
try {
  const result = await tools.mcp__codex_apps__h_process_start(request);
  store(STATE_KEY,{phase:"original_response",result});
  text(result);
} catch (error) {
  store(STATE_KEY,{phase:"dispatch_error_outcome_not_inferred",error:String(error)});
  throw error;
}
