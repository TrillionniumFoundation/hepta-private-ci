// One authorized remote scientific job; no retry or alternative request.
const invocation = __INVOCATION_JSON__;
const authorizationSha256 = "__ROOT_AUTHORIZATION_SHA256__";
const repository = "TrillionniumFoundation/hepta-private-ci";
const prefix = "runtime_unsmoothed32_actual_v1";
const request = "ndu-unsmoothed32-pocket4-ca8ebade3ce1-v1";
const launchRoot = "/home/alex/.local/share/ndu-unsmoothed32-pocket4-launch-ca8ebade3ce1-v1";
const archivePath = launchRoot + "/UNSMOOTHED32_COMPLETE_ORIGINALS_V1.zip";
const receiptPath = launchRoot + "/ARCHIVE_RECEIPT_V1.json";
const byteCap = 113246208;
if (load(prefix + "_submission")) throw Error("ALREADY_SUBMITTED_DO_NOT_REPLAY");
if (!/^[0-9a-f]{64}$/.test(authorizationSha256) || invocation.maximum_invocations !== 1)
  throw Error("EXACT_AUTHORIZATION_REQUIRED");
const args = JSON.parse(JSON.stringify(invocation.typed_args));
if (args.host !== "pocket4" || args.timeout_seconds !== 300
    || args.idempotency_key !== "ndu-unsmoothed32-pocket4-actual-ca8ebade3ce1-v1")
  throw Error("EXACT_REMOTE_INVOCATION");
if (args.args.filter(x => x === "ROOT_AUTHORIZATION_SHA256_REQUIRED").length !== 1)
  throw Error("ONE_AUTHORIZATION_PLACEHOLDER");
args.args = args.args.map(x => x === "ROOT_AUTHORIZATION_SHA256_REQUIRED" ? authorizationSha256 : x);

function parse(result) {
  if (result.isError) throw Error("NATIVE_TOOL_ERROR");
  const value = result.structuredContent || JSON.parse(
    result.content.find(item => item.type === "text").text);
  if (!value || typeof value !== "object") throw Error("TOOL_OBJECT_REQUIRED");
  return value;
}
function decodedLength(value) {
  if (typeof value !== "string" || value.length % 4
      || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(value))
    throw Error("STRICT_BASE64");
  return value.length / 4 * 3 - (value.endsWith("==") ? 2 : value.endsWith("=") ? 1 : 0);
}
async function persistExact(textValue) {
  const created = parse(await tools.mcp__codex_apps__github_create_blob({
    repository_full_name: repository, encoding: "utf-8", content: textValue}));
  if (!/^[0-9a-f]{40}$/.test(created.sha)) throw Error("IMMUTABLE_BLOB_ID");
  const read = parse(await tools.mcp__codex_apps__github_fetch_blob({
    repository_full_name: repository, blob_sha: created.sha}));
  if (read.content !== textValue) throw Error("IMMUTABLE_COMPLETE_TEXT_READBACK");
  return created.sha;
}
function safeStatus(s) {
  if (!s) return null;
  const names = ["job_id", "state", "exit_code", "timed_out", "cancelled", "automatic_retry",
    "output_complete", "output_durable", "terminal_publication_confirmed", "log_bytes",
    "log_errors", "log_truncated", "log_synced"];
  return Object.fromEntries(names.filter(key => key in s).map(key => [key, s[key]]));
}
store(prefix + "_submission", {request, invocation, authorization_sha256: authorizationSha256,
  state: "SUBMITTED_ONCE", maximum_scientific_executions_all_routes: 1});
let jobId = null, status = null, stdout = "", stderr = "", receipt = null;
let carrierError = null, archiveTransfer = null, receiptTransfer = null;
const safeObservations = [];
try {
  const startedRaw = await tools.mcp__codex_apps__h_process_start(args);
  store(prefix + "_private_start_raw", startedRaw);
  const started = parse(startedRaw);
  jobId = started.job?.id;
  if (typeof jobId !== "string" || started.job.host !== "pocket4") throw Error("START_ID_UNKNOWN");
  store(prefix + "_job_id", jobId);
  for (let observation = 0; observation < 40; observation++) {
    const raw = await tools.mcp__codex_apps__h_process_status({host: "pocket4", job_id: jobId});
    store(prefix + "_private_last_status_raw", raw);
    status = parse(raw);
    if (status.job_id !== jobId) throw Error("SAME_JOB_ID");
    safeObservations.push(safeStatus(status));
    store(prefix + "_safe_observations", safeObservations);
    if (["succeeded", "failed", "cancelled", "timed_out"].includes(status.state)) break;
    notify({request_id: request, job_id: jobId, observing_original_job: true, scientific_submissions: 1});
    await new Promise(resolve => setTimeout(resolve, 15000));
  }
  if (!status || !["succeeded", "failed", "cancelled", "timed_out"].includes(status.state)
      || !Number.isInteger(status.exit_code) || status.output_complete !== true
      || status.output_durable !== true || status.terminal_publication_confirmed !== true
      || status.log_errors.stdout !== null || status.log_errors.stderr !== null
      || status.log_truncated.stdout !== false || status.log_truncated.stderr !== false)
    throw Error("AUTHORITATIVE_COMPLETE_TERMINAL_REQUIRED");
  let outOffset = 0, errOffset = 0, outDone = false, errDone = false;
  for (let page = 0; page < 8 && (!outDone || !errDone); page++) {
    const raw = await tools.mcp__codex_apps__h_process_read({
      host: "pocket4", job_id: jobId, stdout_offset: outOffset, stderr_offset: errOffset, limit: 16384});
    const read = parse(raw);
    if (read.job_id !== jobId || read.stdout.offset !== outOffset || read.stderr.offset !== errOffset)
      throw Error("LOSSLESS_STREAM_OFFSETS");
    stdout += read.stdout.text; stderr += read.stderr.text;
    outOffset = read.stdout.next_offset; errOffset = read.stderr.next_offset;
    if (outOffset > 65536 || errOffset > 65536) throw Error("OUTER_STREAM_BOUND");
    outDone = read.stdout.eof; errDone = read.stderr.eof;
    store(prefix + "_original_streams", {stdout, stderr, outOffset, errOffset, outDone, errDone});
  }
  if (!outDone || !errDone || outOffset !== status.log_bytes.stdout.stored
      || errOffset !== status.log_bytes.stderr.stored) throw Error("COMPLETE_ORIGINAL_STREAMS");
  const frames = stdout.split("\n").filter(line => line.startsWith('{"event":"UNSMOOTHED32_ARCHIVE_READY"'));
  if (frames.length !== 1) throw Error("ONE_ARCHIVE_RECEIPT_FRAME");
  const proposed = JSON.parse(frames[0]).receipt;
  if (!proposed || proposed.request_id !== request || proposed.complete_tree_quiescent !== true
      || proposed.all_member_crc_and_bytes_verified !== true
      || proposed.absolute_archive_path !== archivePath
      || proposed.archive.path !== "UNSMOOTHED32_COMPLETE_ORIGINALS_V1.zip"
      || !Number.isSafeInteger(proposed.archive.bytes) || proposed.archive.bytes <= 0
      || proposed.archive.bytes > byteCap || !/^[0-9a-f]{64}$/.test(proposed.archive.sha256)
      || !Number.isSafeInteger(proposed.members) || proposed.members <= 0 || proposed.members > 448
      || proposed.member_bytes > 104857600 || proposed.whole_worker_bytes_before_receipt > 218103808)
    throw Error("TRUSTED_ARCHIVE_RECEIPT_GATE");
  receipt = proposed;
  store(prefix + "_trusted_archive_receipt", receipt);
  async function retainFile(path, expected, maximum, label) {
    const infoRaw = await tools.mcp__codex_apps__h_file_info({host: "pocket4", path});
    store(prefix + "_private_" + label + "_file_info", infoRaw);
    const info = parse(infoRaw);
    if (info.path !== path || !Number.isSafeInteger(info.size) || info.size <= 0 || info.size > maximum
        || typeof info.version !== "string" || !/^[0-9a-f]{64}$/.test(info.sha256)
        || expected && (info.size !== expected.bytes || info.sha256 !== expected.sha256))
      throw Error("NATIVE_FILE_IDENTITY");
    const chunks = [];
    for (let offset = 0; offset < info.size;) {
      const result = parse(await tools.mcp__codex_apps__h_binary_read({
        host: "pocket4", path, expected_version: info.version, offset, limit: 65536}));
      const size = decodedLength(result.data_base64);
      if (result.path !== path || result.version !== info.version || result.size !== info.size
          || result.offset !== offset || size !== Math.min(65536, info.size - offset)
          || result.next_offset !== offset + size || result.eof !== (offset + size === info.size)
          || !/^[0-9a-f]{64}$/.test(result.chunk_sha256))
        throw Error("VERSIONED_EXACT_CHUNK");
      const chunk = {schema: "hepta.unsmoothed32.exact-byte-chunk.v1",
        request_id: request, original_job_id: jobId, file: label,
        original_bytes: info.size, original_sha256: info.sha256, offset, bytes: size,
        native_chunk_sha256: result.chunk_sha256, data_base64: result.data_base64,
        native_version_checked: true, candidate_evaluations: 0};
      const textValue = JSON.stringify(chunk, null, 2) + "\n";
      const blob = await persistExact(textValue);
      chunks.push({offset, bytes: size, native_chunk_sha256: result.chunk_sha256, blob});
      offset += size;
      store(prefix + "_" + label + "_chunks", chunks);
      notify({request_id: request, retaining_original_archive: true, file: label,
        retained_bytes: offset, total_bytes: info.size, scientific_submissions: 1});
    }
    const after = parse(await tools.mcp__codex_apps__h_file_info({host: "pocket4", path}));
    if (after.size !== info.size || after.sha256 !== info.sha256 || after.version !== info.version)
      throw Error("ORIGINAL_FILE_CHANGED_DURING_TRANSFER");
    return {path, bytes: info.size, sha256: info.sha256, chunks,
      all_chunks_complete_and_git_text_exact: true, native_version_before_after_exact: true,
      full_sha256_observed_by_native_file_info: true,
      full_sha256_recomputed_in_this_js_orchestration: false};
  }
  archiveTransfer = await retainFile(archivePath, receipt.archive, byteCap, "archive");
  receiptTransfer = await retainFile(receiptPath, null, 65536, "receipt");
} catch (error) {
  store(prefix + "_private_observation_error", String(error));
  carrierError = {type: error?.name || "Error", code: /^[A-Z0-9_]+$/.test(error?.message || "")
    ? error.message : "TOOL_OR_TRANSPORT_OBSERVATION_ERROR", scientific_retry: false};
}
const carrier = {schema: "hepta.unsmoothed32.pocket4-delivery-carrier.v1",
  request_id: request, host: "pocket4", job_id: jobId, invocation,
  authorization_sha256: authorizationSha256, authoritative_terminal: safeStatus(status),
  status_observations: safeObservations, original_stdout: stdout, original_stderr: stderr,
  archive_receipt: receipt, archive_transfer: archiveTransfer, receipt_transfer: receiptTransfer,
  scientific_submissions: 1, maximum_scientific_executions_all_routes: 1, scientific_retry: false,
  process_deadline_seconds: 300, data_transfer_is_post_terminal_only: true,
  scientific_status: status?.exit_code === 0 && status?.state === "succeeded"
    ? "ZERO_EXIT_OBSERVED" : "FAILED_OR_UNKNOWN",
  delivery_status: "TRANSFER_GAP",
  immutable_git_bytes_status: !carrierError && archiveTransfer && receiptTransfer
    ? "COMPLETE_DURABLE_ARCHIVE_AND_IMMUTABLE_GIT_BYTES" : "TRANSFER_GAP",
  library_status: "PENDING_LOCAL_MATERIALIZATION_NO_UPLOAD_CLAIM",
  error: carrierError, all_original_scientific_files_require_independent_archive_readback: true};
const textValue = JSON.stringify(carrier, null, 2) + "\n";
store(prefix + "_carrier_text", textValue);
try {
  const blob = await persistExact(textValue);
  store(prefix + "_carrier_blob", blob);
  text({request_id: request, job_id: jobId, exit_code: status?.exit_code,
    scientific_status: carrier.scientific_status, delivery_status: carrier.delivery_status,
    git_bytes_status: carrier.immutable_git_bytes_status,
    carrier_blob: blob, archive: receipt?.archive, scientific_submissions: 1});
} catch (error) {
  store(prefix + "_private_carrier_persistence_error", String(error));
  text({request_id: request, job_id: jobId, scientific_status: carrier.scientific_status,
    delivery_status: "CARRIER_PERSISTENCE_GAP", scientific_retry: false});
}
