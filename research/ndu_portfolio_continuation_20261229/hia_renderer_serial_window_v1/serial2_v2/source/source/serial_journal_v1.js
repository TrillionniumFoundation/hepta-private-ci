function hiaSerialClockV1(W, B, state) {
  const now = () => {
    const n = Date.now();
    W.need(Number.isSafeInteger(n) && n >= state.clock.last_ms, "ORCHESTRATOR_CLOCK_REGRESSION");
    state.clock.last_ms = n;
    return n;
  };
  const startCollection = n => {
    if (state.clock.collection_start_ms === null) {
      state.clock.collection_start_ms = Math.min(n, state.clock.science_deadline_ms);
      state.clock.collection_deadline_ms = state.clock.collection_start_ms + B.limits.collection_ms;
    }
    state.clock.science_closed = true;
  };
  function observe() {
    const n = now();
    if (n >= state.clock.science_deadline_ms) startCollection(n);
    if (state.clock.science_closed) W.need(n < state.clock.collection_deadline_ms, "COLLECTION_DEADLINE");
    return n;
  }
  function science() {
    const n = observe();
    W.need(!state.clock.science_closed, "SCIENCE_CLOSED");
    const remaining = state.clock.science_deadline_ms - n;
    W.need(remaining >= B.limits.minimum_stage_remaining_ms, "INSUFFICIENT_SCIENCE_WINDOW");
    return remaining;
  }
  function returned() {
    const n = observe();
    W.need(!state.clock.science_closed && n < state.clock.science_deadline_ms, "LATE_SCIENCE_RESULT");
    return n;
  }
  function collection() { const n = now(); startCollection(n); observe(); return n; }
  function waitSeconds() {
    const n = observe();
    const end = state.clock.science_closed ? state.clock.collection_deadline_ms : state.clock.science_deadline_ms;
    return Math.max(0, Math.min(30, Math.floor((end - n) / 1000)));
  }
  return {observe, science, returned, collection, waitSeconds};
}

function hiaSerialJournalV1(W, B, state, clock) {
  const prefix = B.cache_prefix;
  const keep = (key, value) => { store(prefix + key, value); return prefix + key; };
  let pending = "", pendingBytes = 0;
  function exception(error) {
    const out = {fields: {}, lost_fields: []};
    for (const name of ["name", "message", "stack"]) {
      try { out.fields[name] = String(error?.[name] ?? ""); }
      catch (secondary) { out.lost_fields.push(name); keep("exception_secondary_" + name, secondary); }
    }
    return out;
  }
  async function blob(text, kind, final = false) {
    const bytes = W.utf8(text);
    W.need(bytes.length <= B.limits.single_original_bytes, "SINGLE_ORIGINAL_CAP");
    W.need(state.journal.blobs.length < B.limits.original_files - (final ? 0 : 1), "ORIGINAL_MEMBER_CAP");
    clock.observe();
    const index = state.journal.blobs.length, expected = W.sha256(bytes);
    W.need(state.counters.git_create_attempts < B.limits.git_create_attempts, "GIT_CREATE_CAP");
    state.counters.git_create_attempts++;
    const created = await tools.mcp__codex_apps__github_create_blob({repository_full_name: B.repository, content: text, encoding: "utf-8"});
    keep("git_create_" + index, created);
    const ref = W.parse(created);
    W.need(typeof ref.sha === "string" && /^[0-9a-f]{40}$/.test(ref.sha), "GIT_CREATE_ID");
    state.journal.unverified_blob = {git_blob: ref.sha, bytes: bytes.length, sha256: expected, kind};
    clock.observe();
    W.need(state.counters.git_readback_attempts < B.limits.git_readback_attempts, "GIT_READBACK_CAP");
    state.counters.git_readback_attempts++;
    const fetched = await tools.mcp__codex_apps__github_fetch_blob({repository_full_name: B.repository, blob_sha: ref.sha});
    keep("git_readback_" + index, fetched);
    W.need(W.parse(fetched).content === text, "GIT_EXACT_READBACK");
    const receipt = {git_blob: ref.sha, bytes: bytes.length, sha256: expected, kind};
    state.journal.blobs.push(receipt); state.journal.unverified_blob = null;
    keep("state", state);
    clock.observe();
    return receipt;
  }
  async function flush() {
    if (!pending) return;
    keep("pending_ndjson", pending);
    await blob(pending, "ordered_ndjson");
    state.journal.flushed_bytes += pendingBytes;
    pending = ""; pendingBytes = 0; keep("pending_ndjson", "");
  }
  async function append(kind, value, force = false) {
    W.need(state.journal.frames < B.limits.frames, "FRAME_CAP");
    const line = JSON.stringify({sequence: state.journal.frames, kind, value}) + "\n";
    const bytes = W.utf8(line);
    W.need(bytes.length <= B.limits.single_original_bytes, "FRAME_BYTE_CAP");
    W.need(state.journal.serialized_bytes + bytes.length <= B.limits.original_bytes - B.limits.final_reserve_bytes, "ORIGINAL_TOTAL_CAP");
    keep("frame_" + state.journal.frames, line);
    state.journal.frames++; state.journal.serialized_bytes += bytes.length;
    let part = "", partBytes = 0;
    for (const ch of line) {
      const n = ch.codePointAt(0), size = n < 128 ? 1 : n < 2048 ? 2 : n < 65536 ? 3 : 4;
      if (pendingBytes + partBytes + size > B.limits.chunk_bytes) {
        pending += part; pendingBytes += partBytes; part = ""; partBytes = 0;
        await flush();
      }
      part += ch; partBytes += size;
    }
    pending += part; pendingBytes += partBytes; keep("pending_ndjson", pending);
    if (force) await flush();
  }
  async function raw(kind, value, force = false) {
    const key = keep("raw_" + state.journal.raw_records, value);
    state.journal.raw_records++;
    let privateReceipt;
    try {
      W.need(state.journal.private_records.length < B.private_retention.records, "PRIVATE_RECORD_CAP");
      const original = JSON.stringify(value), bytes = W.utf8(original);
      W.need(bytes.length <= B.private_retention.single_bytes, "PRIVATE_SINGLE_CAP");
      W.need(state.journal.private_bytes + bytes.length <= B.private_retention.data_bytes, "PRIVATE_TOTAL_CAP");
      const serializedKey = prefix + "private_raw_" + (state.journal.raw_records - 1);
      privateReceipt = {sequence: state.journal.raw_records - 1, kind, raw_cache_key: key,
        serialized_cache_key: serializedKey, offset: state.journal.private_bytes,
        bytes: bytes.length, sha256: W.sha256(bytes)};
      store(serializedKey, original);
      state.journal.private_records.push(privateReceipt);
      state.journal.private_bytes += bytes.length;
    } catch (primary) { state.journal.private_incomplete = true; throw primary; }
    const copy = W.publicCopy(value);
    await append(kind, {raw_cache_key: key, private_original: privateReceipt,
      raw_public_value: copy.value, redactions: copy.redactions}, force);
    return key;
  }
  function first(error, where) {
    if (state.primary === null) {
      state.primary = {where, diagnostic: null};
      try { keep("primary_exception", error); } catch (_) { state.primary_cache_lost = true; }
      try { state.primary.diagnostic = exception(error); } catch (_) { state.primary_diagnostic_lost = true; }
    } else {
      try { keep("secondary_exception_" + state.secondary.length, error); } catch (_) { state.secondary_lost++; }
      try {
        if (state.secondary.length < 32) state.secondary.push({where, diagnostic: exception(error)});
        else state.secondary_lost++;
      } catch (_) { state.secondary_lost++; }
    }
    try { keep("state", state); } catch (_) { state.state_cache_lost = true; }
  }
  async function finish(report) {
    const c = state.counters, expected = c.effect_attempts + c.artifact_read_attempts +
      c.effect_terminal_recovery_attempts + c.read_terminal_recovery_attempts +
      c.process_wait_attempts + c.process_read_attempts;
    const covered = !state.journal.private_incomplete &&
      state.journal.private_records.length === state.journal.raw_records &&
      state.journal.raw_records === expected;
    const manifest = {schema: "hepta.hia-renderer.private-original-manifest.v1", run_id: B.run_id,
      encoding: "UTF-8 JSON.stringify of each complete Journal.raw value; no field redaction",
      layout: "concatenate records in sequence; split bytes at chunk_bytes; offsets refer to this concatenation",
      limits: B.private_retention, records: state.journal.private_records,
      data_bytes: state.journal.private_bytes, expected_response_attempts: expected,
      all_attempts_have_registered_response: covered, collection_deadline_ms: state.clock.collection_deadline_ms,
      cache_is_persistent_delivery: false, Library_complete: false};
    const privateText = JSON.stringify(manifest, null, 2) + "\n", privateBytes = W.utf8(privateText);
    W.need(privateBytes.length <= B.private_retention.manifest_bytes, "PRIVATE_MANIFEST_CAP");
    W.need(state.journal.private_bytes + privateBytes.length + B.private_retention.delivery_receipt_bytes <= B.private_retention.total_bytes, "PRIVATE_SET_CAP");
    W.need(Math.ceil(state.journal.private_bytes / B.private_retention.chunk_bytes) + 2 <= B.private_retention.files, "PRIVATE_FILE_CAP");
    const privateKey = keep("private_manifest", privateText);
    report.private_originals = {manifest_cache_key: privateKey, bytes: privateBytes.length,
      sha256: W.sha256(privateBytes), data_bytes: state.journal.private_bytes,
      registered_records: state.journal.private_records.length, all_attempts_have_registered_response: covered,
      collection_deadline_ms: state.clock.collection_deadline_ms, included_in_public_union: false,
      Library_complete: false, cache_is_persistent_delivery: false};
    if (state.primary === null) W.need(covered, "PRIVATE_RESPONSE_COVERAGE");
    await flush();
    report.raw_frames.flushed_bytes = state.journal.flushed_bytes;
    report.raw_frames.complete = state.journal.flushed_bytes === state.journal.serialized_bytes;
    if (state.primary === null) W.need(report.raw_frames.complete, "FRAME_STREAM_GAP");
    const text = JSON.stringify(report, null, 2) + "\n", bytes = W.utf8(text).length;
    W.need(bytes <= B.limits.final_reserve_bytes && state.journal.serialized_bytes + bytes <= B.limits.original_bytes, "FINAL_RETENTION_CAP");
    const receipt = await blob(text, "final_carrier", true);
    state.journal.serialized_bytes += bytes;
    keep("final_carrier", {text, receipt});
    return receipt;
  }
  return {keep, append, raw, flush, first, finish};
}
