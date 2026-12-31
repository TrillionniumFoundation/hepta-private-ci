// Fill only the exact admitted invocation JSON and ROOT authorization SHA.
const invocation = {
  "args": [
    "-B",
    "-I",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v1/transport/CAPTURE_ONCE.py",
    "--run",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v1/RUN_V1.json",
    "--run-sha256",
    "6301594cf7a1162e9acaf03ba97513b1a2d8d4eb4ee5945715ff3102fd4636db",
    "--authorization",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v1/EXECUTION_AUTHORIZATION_V1.json",
    "--authorization-sha256",
    "ROOT_AUTHORIZATION_SHA256_REQUIRED"
  ],
  "cwd": "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v1",
  "executable": "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12",
  "maximum_invocations": 1,
  "outer_seconds": 120,
  "post_terminal": "Save archive and receipt to Library within the same orchestration invocation.",
  "schema": "hepta.direct13.local-invocation.v1"
};
const authorizationSha256 = "__ROOT_AUTHORIZATION_SHA256__";
const repository = "TrillionniumFoundation/hepta-private-ci";
const prefix = "runtime_direct13_actual_v1";
if (load(prefix + "_submission")) throw new Error("ALREADY_SUBMITTED_DO_NOT_REPLAY");
if (!/^[0-9a-f]{64}$/.test(authorizationSha256)) throw new Error("AUTH_SHA_REQUIRED");
if (invocation.maximum_invocations !== 1) throw new Error("ONE_INVOCATION");
const argv = [invocation.executable, ...invocation.args];
if (argv.filter(x => x === "ROOT_AUTHORIZATION_SHA256_REQUIRED").length !== 1)
  throw new Error("ONE_AUTH_PLACEHOLDER");
const quote = value => "'" + String(value).replaceAll("'", "'\\''") + "'";
const command = argv.map(x => quote(x === "ROOT_AUTHORIZATION_SHA256_REQUIRED"
  ? authorizationSha256 : x)).join(" ");
store(prefix + "_submission", {request_id: "ndu-direct13-local-ca8ebade3ce1-v1",
  invocation, authorization_sha256: authorizationSha256, state: "SUBMITTED_ONCE"});
const responses = [];
let terminal = null;
try {
  let response = await tools.exec_command({cmd: command, shell: "bash",
    workdir: invocation.cwd, yield_time_ms: 1000, max_output_tokens: 4096});
  responses.push(response);
  store(prefix + "_tool_responses", responses);
  while (response.session_id) {
    notify({request_id: "ndu-direct13-local-ca8ebade3ce1-v1",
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
const framed = output.split("\n").filter(line => line.startsWith('{"event":"DIRECT13_ARCHIVE_READY"'));
let archiveReceipt = null;
try {
  if (framed.length !== 1) throw new Error("ONE_COMPLETE_ARCHIVE_RECEIPT");
  archiveReceipt = JSON.parse(framed[0]).receipt;
  if (archiveReceipt.request_id !== "ndu-direct13-local-ca8ebade3ce1-v1"
      || archiveReceipt.complete_tree_quiescent !== true
      || archiveReceipt.all_member_crc_and_bytes_verified !== true
      || archiveReceipt.archive.bytes > 41943040
      || archiveReceipt.absolute_archive_path !==
         "/tmp/ndu-direct13-local-launch-ca8ebade3ce1-v1/DIRECT13_COMPLETE_ORIGINALS_V1.zip")
    throw new Error("EXACT_ARCHIVE_RECEIPT");
} catch (error) {
  store(prefix + "_receipt_failure", {error: String(error), terminal, output});
}
const library = [];
if (archiveReceipt) {
  // This is the same orchestration invocation, before any return to the model.
  // No further candidate, fixture, reference or array evaluation occurs.
  for (const path of [archiveReceipt.absolute_archive_path,
      "/tmp/ndu-direct13-local-launch-ca8ebade3ce1-v1/ARCHIVE_RECEIPT_V1.json"]) {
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
// Preserve returned Library identity on each local original after a successful save.
const identityRows = library.flatMap(row => {
  const item = row.result?.structuredContent;
  return item?.status === "succeeded" && item.library_file_id
    ? [{path: row.path, library_file_id: item.library_file_id, xattrs: item.xattrs || []}] : [];
});
let libraryLocalIdentity = null;
if (identityRows.length) {
  const code = "import json,os,sys; rows=json.loads(sys.argv[1]); out=[]\nfor r in rows:\n a={x['name']:x['value'] for x in r['xattrs']}; a['user.library-file-id']=r['library_file_id']\n for k,v in a.items():\n  b=(v if isinstance(v,str) else json.dumps(v,separators=(',',':'))).encode(); old=None\n  try: old=os.getxattr(r['path'],k)\n  except OSError: pass\n  if old is not None and old!=b: raise ValueError('LIBRARY_IDENTITY_CONFLICT')\n  os.setxattr(r['path'],k,b); assert os.getxattr(r['path'],k)==b\n out.append({'path':r['path'],'library_file_id':r['library_file_id'],'verified':True})\nprint(json.dumps(out,sort_keys=True))";
  try {
    libraryLocalIdentity = await tools.exec_command({cmd: "python3 -c " + quote(code)
      + " " + quote(JSON.stringify(identityRows)), shell: "bash", workdir: "/", max_output_tokens: 2048});
  } catch (error) {
    libraryLocalIdentity = {error: String(error), saved_Library_objects_are_not_reuploaded: true};
  }
  store(prefix + "_library_local_identity", libraryLocalIdentity);
}
const carrier = {
  schema: "hepta.direct13.same-invocation-delivery-carrier.v1",
  invocation, authorization_sha256: authorizationSha256,
  authoritative_terminal: terminal, all_tool_responses: responses,
  archive_receipt: archiveReceipt, library, library_local_identity: libraryLocalIdentity,
  scientific_dispatches_in_this_cohort: 1,
  maximum_scientific_executions_all_routes: 1,
  scientific_retry_after_delivery_failure: false,
  process_exit_scope: "The producer deadline is 120 seconds; Library transfer is subsequent data-only work.",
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
  text({request_id: "ndu-direct13-local-ca8ebade3ce1-v1",
    terminal_exit_code: terminal.exit_code, archive: archiveReceipt?.archive,
    scientific_status: carrier.scientific_status, delivery_status: carrier.delivery_status,
    library_file_id: library[0]?.result?.structuredContent?.library_file_id,
    carrier_blob: sha, scientific_dispatches: 1});
} catch (error) {
  store(prefix + "_carrier_persistence_error", String(error));
  text({terminal_exit_code: terminal.exit_code, delivery_status: carrier.delivery_status,
    carrier_immutable_persistence_error: String(error), scientific_replay: false});
}
