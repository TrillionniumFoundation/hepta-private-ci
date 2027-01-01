function hiaSerialClientV1(W, B, state, clock, J) {
  const api = {
    hia_context: tools.mcp__codex_apps__h_hia_context,
    hia_candidate: tools.mcp__codex_apps__h_hia_candidate,
    hia_verify: tools.mcp__codex_apps__h_hia_verify,
    hia_emit: tools.mcp__codex_apps__h_hia_emit,
    hia_evaluate: tools.mcp__codex_apps__h_hia_evaluate,
    hia_read: tools.mcp__codex_apps__h_hia_read
  };
  const terminal = s => ["succeeded", "failed", "cancelled", "timed_out"].includes(s);
  const integer = (n, hi) => Number.isSafeInteger(n) && n >= 0 && n <= hi;
  async function logs(row, status) {
    const operation = row.operation, pieces = {stdout: [], stderr: []}, offsets = {stdout: 0, stderr: 0};
    let ended = {stdout: false, stderr: false};
    for (let page = 0; page < B.limits.job_pages_per_call; page++) {
      clock.observe();
      W.need(state.counters.process_read_attempts < B.limits.process_read_attempts, "PROCESS_READ_CAP");
      const args = {host: operation.host, job_id: operation.job_id, stdout_offset: offsets.stdout, stderr_offset: offsets.stderr, limit: 16384};
      state.counters.process_read_attempts++;
      const raw = await tools.mcp__codex_apps__h_process_read(args);
      J.keep("call_" + row.index + "_read_" + page, raw);
      await J.raw("worker_log_page", {call: row.index, page, arguments: args, response: raw});
      const got = W.parse(raw);
      W.need(got.job_id === operation.job_id, "WORKER_LOG_JOB");
      let progress = false;
      for (const name of ["stdout", "stderr"]) {
        const p = got[name];
        W.need(W.object(p) && p.offset === offsets[name] && integer(p.size, B.limits.worker_stream_bytes), "WORKER_LOG_OFFSET");
        const bytes = W.fromHex(p.bytes_hex, 16384);
        W.need(p.next_offset === p.offset + bytes.length && p.next_offset <= p.size && typeof p.eof === "boolean", "WORKER_LOG_RANGE");
        W.need(p.eof === (p.next_offset === p.size), "WORKER_LOG_EOF");
        pieces[name].push(bytes); offsets[name] = p.next_offset; ended[name] = p.eof;
        progress = progress || bytes.length > 0;
        W.need(offsets[name] <= B.limits.worker_stream_bytes, "WORKER_STREAM_CAP");
      }
      row.log_prefix = {...offsets, stdout_eof: ended.stdout, stderr_eof: ended.stderr};
      J.keep("state", state);
      if (ended.stdout && ended.stderr) break;
      W.need(progress, "WORKER_LOG_NO_PROGRESS");
    }
    W.need(ended.stdout && ended.stderr, "WORKER_LOG_PAGE_CAP");
    const bytes = {};
    for (const name of ["stdout", "stderr"]) {
      const joined = new Uint8Array(offsets[name]);
      let at = 0;
      for (const part of pieces[name]) { joined.set(part, at); at += part.length; }
      bytes[name] = joined;
      J.keep("call_" + row.index + "_" + name + "_bytes", joined);
    }
    const complete = W.object(status) && terminal(status.state) && status.terminal_publication_confirmed === true &&
      status.output_complete === true && status.output_durable === true;
    for (const name of ["stdout", "stderr"]) {
      W.need(complete && status.log_synced?.[name] === true && status.log_truncated?.[name] === false &&
        status.log_errors?.[name] === null && status.log_bytes?.[name]?.seen === offsets[name] &&
        status.log_bytes?.[name]?.stored === offsets[name], "INCOMPLETE_ORIGINAL_WORKER_LOG");
    }
    W.need(status.state === "succeeded" && status.exit_code === 0, "ORIGINAL_WORKER_FAILED");
    const report = JSON.parse(W.textOf(bytes.stdout));
    J.keep("call_" + row.index + "_worker_report", report);
    await J.append("complete_worker_report", {call: row.index, report, stderr_bytes: bytes.stderr.length, stderr_sha256: W.sha256(bytes.stderr)});
    W.need(report.schema === "hia-agent-worker-report-v1" && report.complete === true &&
      report.tool === row.tool && report.request_sha256 === operation.request_sha256, "WORKER_REPORT_IDENTITY");
    for (const [key, expected] of Object.entries(B.worker)) W.need(report[key] === expected, "WORKER_INSTALLED_" + key);
    W.envelope(report.response);
    W.need(["completed", "rejected"].includes(report.response.status), "WORKER_DOMAIN_NOT_TERMINAL");
    return report.response;
  }
  async function observe(row) {
    const op = row.operation;
    W.need(op.host === B.host && op.report_artifact === null, "ORIGINAL_OPERATION_BINDING");
    let status = null;
    for (let i = 0; i < B.limits.waits_per_call; i++) {
      const seconds = clock.waitSeconds();
      W.need(state.counters.process_wait_attempts < B.limits.process_wait_attempts, "PROCESS_WAIT_CAP");
      const args = {host: op.host, job_id: op.job_id, timeout_seconds: seconds};
      state.counters.process_wait_attempts++;
      const raw = await tools.mcp__codex_apps__h_process_wait(args);
      J.keep("call_" + row.index + "_wait_" + i, raw);
      await J.raw("original_worker_wait", {call: row.index, arguments: args, response: raw});
      status = W.parse(raw);
      W.need(status.job_id === op.job_id && typeof status.state === "string", "ORIGINAL_JOB_STATUS");
      row.observed_state = status.state;
      row.authoritative_terminal = terminal(status.state) && status.terminal_publication_confirmed === true;
      J.keep("state", state);
      if (terminal(status.state) || ["unknown", "owner_unknown", "lost"].includes(status.state)) break;
    }
    // Capture available original bytes even for a failed/unconfirmed terminal.
    // They become evidence only after all authoritative gates in logs().
    return await logs(row, status);
  }
  async function call(tool, args, changing) {
    W.need(Object.prototype.hasOwnProperty.call(api, tool), "TOOL_ALLOWLIST");
    W.need(typeof api[tool] === "function", "TOOL_UNAVAILABLE");
    W.need(state.calls.length < B.limits.hia_initial_calls, "HIA_CALL_CAP");
    if (changing) clock.science(); else clock.observe();
    const frozen = JSON.parse(JSON.stringify(args));
    const row = {index: state.calls.length, tool, arguments: frozen, changing, phase: "intent",
      operation: null, authoritative_terminal: false, recovery_attempts: 0, returned_before_science_deadline: false};
    state.calls.push(row);
    J.keep("call_" + row.index + "_intent", row);
    await J.append("hia_call_intent", row, changing);
    if (changing) {
      clock.science();
      W.need(state.counters.effect_attempts < 5 && typeof frozen.request_key === "string" &&
        frozen.request_key.startsWith(B.request_prefix + "-"), "EFFECT_BOUND");
    } else {
      clock.observe();
      W.need(tool === "hia_read" && state.counters.artifact_read_attempts < B.limits.artifact_pages, "ARTIFACT_READ_CAP");
    }
    row.phase = "dispatching"; row.dispatch_ms = state.clock.last_ms;
    if (changing) state.counters.effect_attempts++; else state.counters.artifact_read_attempts++;
    J.keep("state", state);
    let raw;
    try { raw = await api[tool](frozen); }
    catch (primary) {
      row.phase = "unknown_no_response";
      J.first(primary, "dispatch");
      try { J.keep("call_" + row.index + "_dispatch_exception", primary); }
      catch (secondary) { J.first(secondary, "dispatch_exception_cache"); }
      throw primary;
    }
    row.first_response_received = true;
    let response, firstProblem, failed = false;
    const remember = (primary, where) => {
      if (!failed) { firstProblem = primary; failed = true; }
      J.first(primary, where);
    };
    // The response is already local. Bind its operation before any fallible store.
    try {
      response = W.envelope(W.parse(raw));
      row.first_status = response.status;
      if (response.operation !== undefined) {
        row.operation = JSON.parse(JSON.stringify(response.operation));
        row.phase = "original_operation_pending_observation";
      }
    } catch (primary) { remember(primary, "first_response_parse"); }
    try { J.keep("call_" + row.index + "_first_response", raw); row.raw_cache_retained = true; }
    catch (primary) { row.raw_cache_retained = false; remember(primary, "first_response_cache"); }
    try {
      if (row.operation) J.keep("call_" + row.index + "_original_operation", row.operation);
      J.keep("state", state);
    } catch (primary) { remember(primary, "first_operation_cache"); }
    if (failed) {
      row.phase = row.operation ? "unresolved_original_after_local_retention_failure" : "first_response_unresolved";
      row.observation_deferred = row.operation !== null;
      row.remote_termination_not_inferred = true;
      throw firstProblem;
    }
    try { await J.raw("hia_first_response", {call: row.index, response: raw}, changing); }
    catch (primary) {
      row.phase = row.operation ? "unresolved_original_after_local_retention_failure" : "local_retention_failure";
      row.observation_deferred = row.operation !== null;
      row.remote_termination_not_inferred = true;
      throw primary;
    }
    if (response.status === "accepted" || response.status === "unknown") {
      row.phase = "observing_original";
      const workerResponse = await observe(row);
      clock.observe();
      row.recovery_attempts++;
      if (changing) {
        W.need(state.counters.effect_terminal_recovery_attempts < 5, "EFFECT_RECOVERY_CAP");
        state.counters.effect_terminal_recovery_attempts++;
      } else state.counters.read_terminal_recovery_attempts++;
      J.keep("state", state);
      // Exactly one call with the already bound key and byte-equivalent arguments.
      // Existing provider code observes the same durable operation; it cannot relaunch.
      const recovered = await api[tool](frozen);
      J.keep("call_" + row.index + "_typed_terminal_response", recovered);
      await J.raw("hia_original_key_terminal_recovery", {call: row.index, response: recovered}, changing);
      response = W.envelope(W.parse(recovered));
      W.need(W.equal(response, workerResponse), "TYPED_TERMINAL_WORKER_MISMATCH");
    }
    J.keep("call_" + row.index + "_domain_response", response);
    row.phase = response.status;
    if (changing && response.status === "completed") state.results[tool.slice(4)] = response.result;
    W.need(response.status === "completed", "HIA_DOMAIN_" + response.status);
    if (changing) { clock.returned(); row.returned_before_science_deadline = true; }
    else clock.observe();
    J.keep("state", state);
    return response.result;
  }
  return {call};
}
