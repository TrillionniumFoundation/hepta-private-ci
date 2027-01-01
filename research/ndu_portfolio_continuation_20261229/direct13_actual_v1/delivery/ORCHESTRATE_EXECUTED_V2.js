// Fill only the exact admitted invocation JSON and ROOT authorization SHA.
const invocation = {
  "args": [
    "-B",
    "-I",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v2/transport/CAPTURE_ONCE.py",
    "--run",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v2/RUN_V1.json",
    "--run-sha256",
    "c2b00c41ef52dbfa77466ea2006365437432b03f4bc6d05d01b3a21dcf1e8c14",
    "--authorization",
    "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v2/EXECUTION_AUTHORIZATION_V1.json",
    "--authorization-sha256",
    "ROOT_AUTHORIZATION_SHA256_REQUIRED"
  ],
  "cwd": "/tmp/ndu-direct13-local-transport-ca8ebade3ce1-v2",
  "executable": "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12",
  "maximum_invocations": 1,
  "outer_seconds": 120,
  "post_terminal": "Save archive and receipt to Library within the same orchestration invocation.",
  "schema": "hepta.direct13.local-invocation.v1"
};
const authorizationSha256 = "275b94a7dbe72ac876303f9b51f251e70663261dd1a4761cb469269d0dbe8d43";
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
  const parsed = JSON.parse(framed[0]).receipt;
  if (!parsed || parsed.request_id !== "ndu-direct13-local-ca8ebade3ce1-v1"
      || parsed.complete_tree_quiescent !== true
      || parsed.all_member_crc_and_bytes_verified !== true
      || !Number.isSafeInteger(parsed.archive?.bytes) || parsed.archive.bytes <= 0
      || parsed.archive.bytes > 41943040
      || !/^[0-9a-f]{64}$/.test(parsed.archive.sha256)
      || parsed.absolute_archive_path !==
         "/tmp/ndu-direct13-local-launch-ca8ebade3ce1-v1/DIRECT13_COMPLETE_ORIGINALS_V1.zip")
    throw new Error("EXACT_ARCHIVE_RECEIPT");
  archiveReceipt = parsed;
} catch (error) {
  archiveReceipt = null;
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
// Retain partial saves, but admit complete delivery only after both exact objects
// and both local size/identity rows have passed. Never reupload a saved object.
const expectedPaths = archiveReceipt ? [archiveReceipt.absolute_archive_path,
  "/tmp/ndu-direct13-local-launch-ca8ebade3ce1-v1/ARCHIVE_RECEIPT_V1.json"] : [];
const identityRows = library.flatMap((row, index) => {
  const item = row.result?.structuredContent;
  return row.path === expectedPaths[index] && !row.result?.isError
    && item?.status === "succeeded" && typeof item.library_file_id === "string"
    && item.library_file_id.length > 0 && Number.isSafeInteger(item.file_size_bytes)
    && item.file_size_bytes > 0 && Array.isArray(item.xattrs)
    && (index !== 0 || item.file_size_bytes === archiveReceipt.archive.bytes)
    && (index !== 1 || item.file_size_bytes <= 32768)
    ? [{path: row.path, library_file_id: item.library_file_id,
        library_bytes: item.file_size_bytes, xattrs: item.xattrs}] : [];
});
let libraryLocalIdentity = null;
let identityReadback = null;
let identityReadbackError = null;
if (identityRows.length) {
  const code = "import json,os,stat,sys; rows=json.loads(sys.argv[1])\nfor r in rows:\n st=os.lstat(r['path']); assert stat.S_ISREG(st.st_mode) and st.st_size==r['library_bytes']\n a={}\n for x in r['xattrs']:\n  assert isinstance(x,dict) and isinstance(x.get('name'),str) and 'value' in x\n  assert x['name'] not in a; a[x['name']]=x['value']\n if 'user.library-file-id' in a: assert a['user.library-file-id']==r['library_file_id']\n a['user.library-file-id']=r['library_file_id']\n for k,v in a.items():\n  b=(v if isinstance(v,str) else json.dumps(v,separators=(',',':'))).encode(); old=None\n  try: old=os.getxattr(r['path'],k)\n  except OSError: pass\n  if old is not None and old!=b: raise ValueError('LIBRARY_IDENTITY_CONFLICT')\n  os.setxattr(r['path'],k,b); assert os.getxattr(r['path'],k)==b\n after=os.lstat(r['path']); assert stat.S_ISREG(after.st_mode) and after.st_size==st.st_size\n print(json.dumps({'path':r['path'],'library_file_id':r['library_file_id'],'bytes':after.st_size,'verified':True},sort_keys=True),flush=True)";
  try {
    libraryLocalIdentity = await tools.exec_command({cmd: quote(invocation.executable)
      + " -B -I -c " + quote(code) + " " + quote(JSON.stringify(identityRows)),
      shell: "bash", workdir: "/", max_output_tokens: 2048});
    if (libraryLocalIdentity.exit_code !== 0 || libraryLocalIdentity.session_id)
      throw new Error("LIBRARY_IDENTITY_HELPER_TERMINAL");
    const raw = libraryLocalIdentity.output;
    if (typeof raw !== "string" || !raw.endsWith("\n") || raw.includes("\r"))
      throw new Error("LIBRARY_IDENTITY_COMPLETE_LINES");
    const parsedRows = raw.slice(0, -1).split("\n").map(line => JSON.parse(line));
    if (parsedRows.length !== identityRows.length)
      throw new Error("LIBRARY_IDENTITY_ROW_COUNT");
    for (let i = 0; i < parsedRows.length; i++) {
      const item = parsedRows[i], wanted = identityRows[i];
      if (item.path !== wanted.path || item.library_file_id !== wanted.library_file_id
          || item.bytes !== wanted.library_bytes || item.verified !== true)
        throw new Error("LIBRARY_IDENTITY_ROW_MISMATCH");
    }
    identityReadback = parsedRows;
  } catch (error) {
    identityReadbackError = String(error);
    if (libraryLocalIdentity === null)
      libraryLocalIdentity = {error: identityReadbackError,
        saved_Library_objects_are_not_reuploaded: true};
  }
  store(prefix + "_library_local_identity", libraryLocalIdentity);
  store(prefix + "_library_identity_readback", {rows: identityReadback, error: identityReadbackError});
}
const completeLibraryDelivery = archiveReceipt !== null && library.length === 2
  && identityRows.length === 2 && identityReadbackError === null
  && libraryLocalIdentity?.exit_code === 0 && identityReadback?.length === 2
  && identityReadback[0].path === expectedPaths[0]
  && identityReadback[1].path === expectedPaths[1];
const carrier = {
  schema: "hepta.direct13.same-invocation-delivery-carrier.v1",
  invocation, authorization_sha256: authorizationSha256,
  authoritative_terminal: terminal, all_tool_responses: responses,
  archive_receipt: archiveReceipt, library, library_local_identity: libraryLocalIdentity,
  library_identity_readback: identityReadback, library_identity_error: identityReadbackError,
  scientific_dispatches_in_this_cohort: 1,
  maximum_scientific_executions_all_routes: 1,
  scientific_retry_after_delivery_failure: false,
  process_exit_scope: "The producer deadline is 120 seconds; Library transfer is subsequent data-only work.",
  scientific_status: terminal.exit_code === 0 ? "ZERO_EXIT_OBSERVED" : "FAILED_OR_UNKNOWN",
  delivery_status: completeLibraryDelivery
    ? "COMPLETE_ZIP_AND_RECEIPT_SAVED_WITH_IDENTITIES" : "TRANSFER_GAP"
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
