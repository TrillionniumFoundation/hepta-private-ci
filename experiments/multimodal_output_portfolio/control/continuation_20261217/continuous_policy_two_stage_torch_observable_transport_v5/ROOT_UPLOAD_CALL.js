// ROOT-only one upload; never starts staging or science. Author did not execute this file.
const REPOSITORY = "TrillionniumFoundation/hepta-private-ci";
const PLAN_BLOB = "d2b2b5fab9e0db80b152e7446012d9a4b93b56ab";
const STATE_KEY = "ndu_index3_observable_transport_v5_upload";
const WIRE_PATH = "/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-observable-20261218-v5.STAGE_INPUT.json";
const WIRE_SHA = "65ef760a300a9faf3f4f4583f7d5b12847f33a657e7532428e07a483e6fc2988";
const WIRE_SIZE = 1046422;
const UPLOAD_ID = "ndu-two-stage-index3-torch-observable-wire-v5";
if (load(STATE_KEY) !== undefined) {
  throw new Error("Existing upload attempt retained; inspect original state, do not automatically restart.");
}
async function frozenJson(blob) {
  const raw = await tools.mcp__codex_apps__github_fetch_blob({repository_full_name: REPOSITORY, blob_sha: blob});
  if (raw.isError || typeof raw.structuredContent?.content !== "string") {
    throw new Error("Frozen upload object unavailable: " + blob);
  }
  return JSON.parse(raw.structuredContent.content);
}
function common(request) {
  if (request.host !== "desktop" || request.path !== WIRE_PATH || request.upload_id !== UPLOAD_ID
      || request.size !== WIRE_SIZE || request.sha256 !== WIRE_SHA || request.expected_version !== "absent") {
    throw new Error("Fixed upload identity mismatch");
  }
}
function normal(result) {
  if (!result || typeof result !== "object" || result.isError) {
    throw new Error("Upload/read returned an abnormal tool result; original response retained.");
  }
}
const plan = await frozenJson(PLAN_BLOB);
if (plan.schema !== "hepta.index3.observable-transport-v5.binary-upload-plan.v1"
    || plan.remote_path !== WIRE_PATH || plan.upload_id !== UPLOAD_ID
    || plan.wire.bytes !== WIRE_SIZE || plan.wire.sha256 !== WIRE_SHA
    || plan.expected_version !== "absent" || plan.chunk_cap_bytes !== 65536
    || plan.chunk_request_count !== 16 || plan.chunks.length !== 16) {
  throw new Error("Frozen upload plan mismatch");
}
const all = await Promise.allSettled([
  ...plan.chunks.map(row => frozenJson(row.request.git_blob)),
  frozenJson(plan.commit_request.git_blob),
  frozenJson(plan.file_info_request.git_blob)
]);
for (const item of all) {
  if (item.status !== "fulfilled") throw item.reason;
}
const requests = all.map(item => item.value);
for (let index = 0; index < 16; index++) {
  const row = plan.chunks[index], request = requests[index];
  const bytes = Math.min(65536, WIRE_SIZE - index * 65536);
  common(request);
  if (row.index !== index || row.offset !== index * 65536 || row.decoded.bytes !== bytes
      || request.action !== "chunk" || request.offset !== row.offset
      || typeof request.data_base64 !== "string"
      || request.data_base64.length !== 4 * Math.ceil(bytes / 3)
      || Object.keys(request).sort().join(",") !== "action,data_base64,expected_version,host,offset,path,sha256,size,upload_id") {
    throw new Error("Fixed chunk request mismatch: " + index);
  }
}
const commit = requests[16], fileInfo = requests[17];
common(commit);
if (commit.action !== "commit"
    || Object.keys(commit).sort().join(",") !== "action,expected_version,host,path,sha256,size,upload_id"
    || fileInfo.host !== "desktop" || fileInfo.path !== WIRE_PATH
    || Object.keys(fileInfo).sort().join(",") !== "host,path") {
  throw new Error("Fixed commit/file-info request mismatch");
}
const state = {schema:"hepta.root.observable-transport-v5.upload-attempt.v1", plan_blob:PLAN_BLOB,
  wire_path:WIRE_PATH, wire_size:WIRE_SIZE, wire_sha256:WIRE_SHA, upload_id:UPLOAD_ID,
  phase:"prepared", verified:false, responses:[], automatic_retry:false, automatic_abort:false};
store(STATE_KEY, state);
try {
  for (let index = 0; index < 16; index++) {
    state.phase = "chunk_pending";
    state.pending = {index, offset:requests[index].offset, request_blob:plan.chunks[index].request.git_blob};
    store(STATE_KEY, state);
    const result = await tools.mcp__codex_apps__h_binary_upload(requests[index]);
    state.responses.push({action:"chunk", index, offset:requests[index].offset, result});
    state.phase = "chunk_response";
    store(STATE_KEY, state);
    normal(result);
  }
  state.phase = "commit_pending";
  state.pending = {request_blob:plan.commit_request.git_blob};
  store(STATE_KEY, state);
  const committed = await tools.mcp__codex_apps__h_binary_upload(commit);
  state.responses.push({action:"commit", result:committed});
  state.phase = "commit_response";
  store(STATE_KEY, state);
  normal(committed);
  state.phase = "file_info_pending";
  state.pending = {request_blob:plan.file_info_request.git_blob};
  store(STATE_KEY, state);
  const observed = await tools.mcp__codex_apps__h_file_info(fileInfo);
  state.responses.push({action:"file_info", result:observed});
  store(STATE_KEY, state);
  normal(observed);
  const body = observed.structuredContent ?? JSON.parse(
    observed.content.filter(item => item.type === "text").map(item => item.text).join("\n"));
  if (body.path !== WIRE_PATH || body.size !== WIRE_SIZE || body.sha256 !== WIRE_SHA
      || body.metadata?.link_count !== 1 || typeof body.version !== "string" || !body.version) {
    throw new Error("Committed wire complete-file observation does not match the frozen pin");
  }
  state.phase = "uploaded_file_verified";
  state.verified = true;
  state.file_info = body;
  delete state.pending;
  store(STATE_KEY, state);
  text({upload_verified:true, path:WIRE_PATH, size:WIRE_SIZE, sha256:WIRE_SHA,
    version:body.version, stage_started:false, science_started:false, raw_state_key:STATE_KEY});
} catch (error) {
  state.phase = "stopped_after_error";
  state.error = String(error);
  store(STATE_KEY, state);
  throw error;
}
