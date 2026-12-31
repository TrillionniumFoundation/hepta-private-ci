// Fill only the exact admitted invocation JSON and ROOT authorization SHA.
const invocation = __INVOCATION_JSON__;
const authorizationSha256 = "__ROOT_AUTHORIZATION_SHA256__";
const repository = "TrillionniumFoundation/hepta-private-ci";
const prefix = "runtime_fixedlaw20_actual_v1";
if (load(prefix + "_submission")) throw new Error("ALREADY_SUBMITTED_DO_NOT_REPLAY");
if (!/^[0-9a-f]{64}$/.test(authorizationSha256)) throw new Error("AUTH_SHA_REQUIRED");
if (invocation.maximum_invocations !== 1) throw new Error("ONE_INVOCATION");
const argv = [invocation.executable, ...invocation.args];
if (argv.filter(x => x === "ROOT_AUTHORIZATION_SHA256_REQUIRED").length !== 1)
  throw new Error("ONE_AUTH_PLACEHOLDER");
const quote = value => "'" + String(value).replaceAll("'", "'\\''") + "'";
const command = argv.map(x => quote(x === "ROOT_AUTHORIZATION_SHA256_REQUIRED"
  ? authorizationSha256 : x)).join(" ");
store(prefix + "_submission", {request_id: "ndu-fixedlaw20-local-ca8ebade3ce1-v1",
  invocation, authorization_sha256: authorizationSha256, state: "SUBMITTED_ONCE"});
const responses = [];
let terminal = null;
try {
  let response = await tools.exec_command({cmd: command, shell: "bash",
    workdir: invocation.cwd, yield_time_ms: 1000, max_output_tokens: 4096});
  responses.push(response);
  store(prefix + "_tool_responses", responses);
  while (response.session_id) {
    notify({request_id: "ndu-fixedlaw20-local-ca8ebade3ce1-v1",
      status: "observing_the_original_process", scientific_dispatches: 1});
    response = await tools.write_stdin({session_id: response.session_id,
      chars: "", yield_time_ms: 30000, max_output_tokens: 4096});
    responses.push(response);
    store(prefix + "_tool_responses", responses);
  }
  terminal = response;
  store(prefix + "_terminal", terminal);
} catch (error) {
  store(prefix + "_submission_observation", {state: "UNKNOWN",
    error: String(error), automatic_retry: false, responses});
  text({state: "UNKNOWN", scientific_replay: false});
  exit();
}
const output = responses.map(r => r.output || "").join("");
const framed = output.split("\n").filter(line => line.startsWith('{"event":"FIXEDLAW20_ARCHIVE_READY"'));
let archiveReceipt = null;
try {
  if (framed.length !== 1) throw new Error("ONE_COMPLETE_ARCHIVE_RECEIPT");
  archiveReceipt = JSON.parse(framed[0]).receipt;
  if (archiveReceipt.request_id !== "ndu-fixedlaw20-local-ca8ebade3ce1-v1"
      || archiveReceipt.complete_tree_quiescent !== true
      || archiveReceipt.all_member_crc_and_bytes_verified !== true
      || archiveReceipt.archive.bytes > 25165824
      || archiveReceipt.absolute_archive_path !==
         "/tmp/ndu-fixedlaw20-local-launch-ca8ebade3ce1-v1/FIXEDLAW20_COMPLETE_ORIGINALS_V1.zip")
    throw new Error("EXACT_ARCHIVE_RECEIPT");
} catch (error) {
  store(prefix + "_receipt_failure", {error: String(error), terminal, output});
}
const library = [];
if (archiveReceipt) {
  // This is the same orchestration invocation, before any return to the model.
  // No further candidate, fixture, reference or array evaluation occurs.
  for (const path of [archiveReceipt.absolute_archive_path,
      "/tmp/ndu-fixedlaw20-local-launch-ca8ebade3ce1-v1/ARCHIVE_RECEIPT_V1.json"]) {
    try {
      const saved = await tools.mcp__codex_apps__library_create_library_file({
        file: path, library_artifact_type: path.endsWith(".zip") ? "other" : "report"});
      library.push({path, result: saved});
    } catch (error) {
      library.push({path, error: String(error)});
    }
    store(prefix + "_library", library);
  }
}
const carrier = {
  schema: "hepta.fixedlaw20.same-invocation-delivery-carrier.v1",
  invocation, authorization_sha256: authorizationSha256,
  authoritative_terminal: terminal, all_tool_responses: responses,
  archive_receipt: archiveReceipt, library,
  scientific_dispatches_in_this_cohort: 1,
  maximum_scientific_executions_all_routes: 1,
  scientific_retry_after_delivery_failure: false,
  process_exit_scope: "The producer deadline is 300 seconds; Library transfer is subsequent data-only work.",
  scientific_status: terminal.exit_code === 0 ? "ZERO_EXIT_OBSERVED" : "FAILED_OR_UNKNOWN",
  delivery_status: archiveReceipt && library[0]?.result?.structuredContent?.status === "succeeded"
    && library[0]?.result?.structuredContent?.file_size_bytes === archiveReceipt.archive.bytes
    ? "COMPLETE_ZIP_SAVED_TO_LIBRARY" : "TRANSFER_GAP"
};
const carrierText = JSON.stringify(carrier, null, 2) + "\n";
store(prefix + "_carrier_text", carrierText);
try {
  const created = await tools.mcp__codex_apps__github_create_blob({
    repository_full_name: repository, encoding: "utf-8", content: carrierText});
  const sha = created.structuredContent?.sha;
  if (!/^[0-9a-f]{40}$/.test(sha)) throw new Error("CARRIER_BLOB_SHA");
  const read = await tools.mcp__codex_apps__github_fetch_blob({
    repository_full_name: repository, blob_sha: sha});
  if (read.structuredContent?.content !== carrierText) throw new Error("CARRIER_READBACK");
  store(prefix + "_carrier_blob", sha);
  text({request_id: "ndu-fixedlaw20-local-ca8ebade3ce1-v1",
    terminal_exit_code: terminal.exit_code, archive: archiveReceipt?.archive,
    scientific_status: carrier.scientific_status, delivery_status: carrier.delivery_status,
    library_file_id: library[0]?.result?.structuredContent?.library_file_id,
    carrier_blob: sha, scientific_dispatches: 1});
} catch (error) {
  store(prefix + "_carrier_persistence_error", String(error));
  text({terminal_exit_code: terminal.exit_code, delivery_status: carrier.delivery_status,
    carrier_immutable_persistence_error: String(error), scientific_replay: false});
}
