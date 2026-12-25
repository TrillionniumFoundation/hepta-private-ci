// Source-only gate validator. No tools, processes, imports, hashing or invocation.
// expected stream bytes/SHA are authenticated by the caller's complete binary-read
// admission. Python version/platform are reported by the immutable actual probe;
// its resolved executable bytes are independently checked using normal file_info.
function validateIoGateData(input) {
  const demand = (ok, why) => { if (!ok) throw new Error("IO gate: " + why); };
  const record = x => x !== null && typeof x === "object" && !Array.isArray(x);
  const hash = x => typeof x === "string" && /^[0-9a-f]{64}$/.test(x);
  const sha1 = x => typeof x === "string" && /^[0-9a-f]{40}$/.test(x);
  const integer = x => Number.isSafeInteger(x) && x >= 0;
  const path = x => typeof x === "string" && x.startsWith("/") &&
    !x.endsWith("/") && !x.includes("\0") &&
    !x.slice(1).split("/").some(p => p === "" || p === "." || p === "..");
  const hex = x => {
    demand(typeof x === "string" && x.length % 2 === 0 &&
      /^[0-9a-fA-F]*$/.test(x), "missing or invalid stream hex");
    return x.toLowerCase();
  };
  demand(record(input), "missing input");
  const {bindings:b, start:s, terminal:t, actual:a, expected:e,
    output_manifest:m, environment:v} = input;
  demand([b,s,t,a,e,m,v].every(record), "missing required original objects");
  demand(typeof b.host === "string" && /^[A-Za-z0-9_-]+$/.test(b.host) &&
    path(b.root) && path(b.expected_cwd) && path(b.expected_executable),
    "invalid host/path bindings");
  demand(hash(b.source_manifest_sha256) && hash(b.adapter_manifest_sha256) &&
    sha1(b.science_commit) && sha1(b.adapter_commit), "invalid published source bindings");
  demand(typeof b.expected_key === "string" && b.expected_key.length > 0 &&
    Array.isArray(b.expected_args) && b.expected_args.every(x => typeof x === "string"),
    "invalid process bindings");
  demand(integer(b.expected_source_members) && b.expected_source_members > 0 &&
    integer(b.expected_adapter_members) && b.expected_adapter_members > 0 &&
    record(b.expected_python), "missing independent runtime/source-count bindings");
  const j = s.job;
  demand(record(j) && typeof j.id === "string" && j.id.length > 0 &&
    s.audit_recorded === true && record(s.launch) && s.launch.ok === true &&
    typeof s.reused === "boolean", "unconfirmed start original");
  demand(j.host === b.host && j.execution_mode === "operator" &&
    j.idempotency_key === b.expected_key &&
    j.executable === b.expected_executable && j.cwd === b.expected_cwd &&
    JSON.stringify(j.args) === JSON.stringify(b.expected_args) &&
    j.launch_error === null && j.launch_state === "launched",
    "start identity mismatch");
  demand(t.job_id === j.id && t.audit_recorded === true &&
    t.state === "succeeded" && t.exit_code === 0 &&
    t.automatic_retry === false && t.cancelled === false && t.timed_out === false &&
    t.terminal_publication_confirmed === true &&
    t.terminal_publication_protocol === 1 &&
    t.output_complete === true && t.output_durable === true,
    "unsuccessful or incomplete terminal publication");
  demand(m.schema === "hepta-hia-remote-io-fixture-v1" &&
    m.scientific_execution === 0, "wrong output-manifest contract");
  const streams = {};
  for (const name of ["stdout","stderr"]) {
    const expected = e[name], declared = m[name], sizes = t.log_bytes?.[name];
    demand(record(expected) && record(declared) && record(sizes),
      "missing stream metadata");
    const actualHex = hex(a[name+"_hex"]), expectedHex = hex(expected.bytes_hex);
    demand(integer(expected.size) && expected.size <= 131072 &&
      hash(expected.sha256) && expectedHex.length === 2*expected.size,
      "invalid admitted expected bytes");
    demand(actualHex === expectedHex && actualHex.length === 2*expected.size,
      "actual retained stream differs byte-for-byte");
    demand(integer(sizes.seen) && integer(sizes.stored) &&
      sizes.seen === sizes.stored && sizes.stored === expected.size &&
      t.log_errors?.[name] === null && t.log_synced?.[name] === true &&
      t.log_truncated?.[name] === false, "incomplete or truncated stream");
    demand(declared.bytes === expected.size && declared.sha256 === expected.sha256,
      "fixture stream hash/size differs from admitted binary original");
    streams[name] = Object.freeze({bytes:expected.size, sha256:expected.sha256});
  }
  demand(v.scientific_source_manifest === b.source_manifest_sha256 &&
    v.scientific_commit === b.science_commit &&
    v.adapter_source_manifest === b.adapter_manifest_sha256 &&
    v.adapter_commit === b.adapter_commit &&
    v.adapter_members_checked === b.expected_adapter_members &&
    v.source_members_checked === b.expected_source_members &&
    v.source_imports === 0 && v.prepare_oracle_hia_native_vm_solver_calls === 0 &&
    v.PYTHONDONTWRITEBYTECODE === "1", "environment/source/no-science contract differs");
  const p = b.expected_python;
  demand(path(p.executable) && hash(p.executable_sha256) &&
    typeof p.python_version === "string" && p.python_version.length > 0 &&
    typeof p.platform === "string" && p.platform.length > 0,
    "missing actual Python identity");
  const version = /^(\d+)\.(\d+)\.(\d+)(?:\D|$)/.exec(p.python_version);
  demand(version !== null && (+version[1] > 3 ||
    (+version[1] === 3 && +version[2] >= 10)), "unsupported Python version");
  for (const name of ["executable","executable_sha256","python_version","platform"])
    demand(v[name] === p[name], "actual Python " + name + " differs");
  return Object.freeze({status:"passed",host:b.host,root:b.root,
    science_commit:b.science_commit,source_manifest_sha256:b.source_manifest_sha256,
    adapter_manifest_sha256:b.adapter_manifest_sha256,original_job_id:j.id,
    start_reused:s.reused,stdout:streams.stdout,stderr:streams.stderr,
    scope:"transport-only byte reconciliation; no scientific admission or execution"});
}
