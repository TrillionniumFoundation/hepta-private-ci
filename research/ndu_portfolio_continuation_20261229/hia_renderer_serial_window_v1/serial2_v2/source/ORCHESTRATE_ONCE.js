// @exec: {"yield_time_ms": 1000, "max_output_tokens": 2000}
// Frozen source-only assembly. Runtime may invoke only after the specific ROOT gate.
// Executable source generation: bf5d6c1297431e7a31fe227fbe1b11fe80b0b032115e84aa2bd702f13a8e6a58
function hiaSerialWireV1() {
  const HASH = /^[0-9a-f]{64}$/;
  const NAME = /^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,191}$/;
  const need = (ok, code) => { if (!ok) throw new Error(code); };
  const object = x => x !== null && typeof x === "object" && !Array.isArray(x);
  function canonical(x, depth = 0) {
    need(depth <= 32, "JSON_DEPTH");
    if (x === null || typeof x === "boolean" || typeof x === "string") return JSON.stringify(x);
    if (typeof x === "number") { need(Number.isFinite(x), "JSON_NUMBER"); return JSON.stringify(x); }
    if (Array.isArray(x)) return "[" + x.map(v => canonical(v, depth + 1)).join(",") + "]";
    need(object(x), "JSON_TYPE");
    return "{" + Object.keys(x).sort().map(k => JSON.stringify(k) + ":" + canonical(x[k], depth + 1)).join(",") + "}";
  }
  const equal = (a, b) => canonical(a) === canonical(b);
  function utf8(text) {
    need(typeof text === "string" && text.length <= 8388608, "TEXT_BOUND");
    const out = [];
    for (const ch of text) {
      const c = ch.codePointAt(0);
      need(c < 0xd800 || c > 0xdfff, "UTF8_SURROGATE");
      if (c < 128) out.push(c);
      else if (c < 2048) out.push(192 | (c >>> 6), 128 | (c & 63));
      else if (c < 65536) out.push(224 | (c >>> 12), 128 | ((c >>> 6) & 63), 128 | (c & 63));
      else out.push(240 | (c >>> 18), 128 | ((c >>> 12) & 63), 128 | ((c >>> 6) & 63), 128 | (c & 63));
    }
    return new Uint8Array(out);
  }
  function textOf(bytes) {
    need(bytes instanceof Uint8Array && bytes.length <= 8388608, "UTF8_BYTE_BOUND");
    let encoded = "";
    for (const b of bytes) encoded += "%" + b.toString(16).padStart(2, "0");
    return decodeURIComponent(encoded);
  }
  function fromHex(text, maximum) {
    need(typeof text === "string" && text.length <= 2 * maximum && /^(?:[0-9a-f]{2})*$/.test(text), "HEX_BOUND");
    const out = new Uint8Array(text.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(text.slice(2 * i, 2 * i + 2), 16);
    return out;
  }
  function base64(bytes) {
    const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let out = "";
    for (let i = 0; i < bytes.length; i += 3) {
      const a = bytes[i], b = bytes[i + 1] ?? 0, c = bytes[i + 2] ?? 0;
      out += abc[a >>> 2] + abc[((a & 3) << 4) | (b >>> 4)];
      out += i + 1 < bytes.length ? abc[((b & 15) << 2) | (c >>> 6)] : "=";
      out += i + 2 < bytes.length ? abc[c & 63] : "=";
    }
    return out;
  }
  function unbase64(text, maximum) {
    need(typeof text === "string" && text.length <= 4 * Math.ceil(maximum / 3), "BASE64_BOUND");
    need(/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(text), "BASE64_FORM");
    const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const size = text.length / 4 * 3 - (text.endsWith("==") ? 2 : text.endsWith("=") ? 1 : 0);
    need(size <= maximum, "BASE64_SIZE");
    const out = new Uint8Array(size);
    let at = 0;
    for (let i = 0; i < text.length; i += 4) {
      const n = (abc.indexOf(text[i]) << 18) | (abc.indexOf(text[i + 1]) << 12) |
        ((text[i + 2] === "=" ? 0 : abc.indexOf(text[i + 2])) << 6) |
        (text[i + 3] === "=" ? 0 : abc.indexOf(text[i + 3]));
      for (const shift of [16, 8, 0]) if (at < size) out[at++] = (n >>> shift) & 255;
    }
    need(base64(out) === text, "BASE64_CANONICAL");
    return out;
  }
  function sha256(input) {
    need(input instanceof Uint8Array && input.length <= 8388608, "HASH_BOUND");
    const length = input.length, bytes = new Uint8Array(Math.ceil((length + 9) / 64) * 64);
    bytes.set(input); bytes[length] = 128;
    const bits = length * 8;
    for (let s = 0; s < 4; s++) bytes[bytes.length - 1 - s] = (bits >>> (8 * s)) & 255;
    const k = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
      0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
      0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
      0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
      0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
      0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
      0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
      0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
    const h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
    const r = (v, n) => (v >>> n) | (v << (32 - n)), w = new Int32Array(64);
    for (let o = 0; o < bytes.length; o += 64) {
      for (let i = 0; i < 16; i++) { const j = o + 4 * i; w[i] = (bytes[j] << 24) | (bytes[j + 1] << 16) | (bytes[j + 2] << 8) | bytes[j + 3]; }
      for (let i = 16; i < 64; i++) { const a = w[i - 15], b = w[i - 2]; w[i] = (w[i - 16] + (r(a, 7) ^ r(a, 18) ^ (a >>> 3)) + w[i - 7] + (r(b, 17) ^ r(b, 19) ^ (b >>> 10))) | 0; }
      let [a, b, c, d, e, f, g, j] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (j + (r(e, 6) ^ r(e, 11) ^ r(e, 25)) + ((e & f) ^ (~e & g)) + k[i] + w[i]) | 0;
        const t2 = ((r(a, 2) ^ r(a, 13) ^ r(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        j = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      for (const [i, v] of [a, b, c, d, e, f, g, j].entries()) h[i] = (h[i] + v) | 0;
    }
    return h.map(v => (v >>> 0).toString(16).padStart(8, "0")).join("");
  }
  function parse(raw) {
    need(object(raw) && raw.isError !== true, "MCP_ERROR");
    if (raw.structuredContent !== undefined && raw.structuredContent !== null) {
      need(object(raw.structuredContent), "MCP_STRUCTURED_OBJECT");
      return raw.structuredContent;
    }
    need(Array.isArray(raw.content), "MCP_CONTENT");
    const parts = raw.content.filter(x => object(x) && x.type === "text");
    need(parts.length > 0 && parts.every(x => typeof x.text === "string"), "MCP_TEXT_CONTENT");
    const value = JSON.parse(parts.map(x => x.text).join("\n"));
    need(object(value), "MCP_OBJECT");
    return value;
  }
  function named(x) {
    need(object(x) && typeof x.id === "string" && NAME.test(x.id) && typeof x.sha256 === "string" && HASH.test(x.sha256), "NAMED_ID");
    return x;
  }
  function reference(x) {
    named(x);
    need(Object.keys(x).length === 3 && typeof x.uri === "string" && /^hia:\/\/artifacts\/[A-Za-z0-9][A-Za-z0-9._~-]{0,191}$/.test(x.uri), "ARTIFACT_REF");
    return x;
  }
  function envelope(x) {
    need(object(x) && x.contract_version === "hepta.hia.agent-native.v1" && typeof x.request_id === "string", "HIA_ENVELOPE");
    need(["accepted", "completed", "unknown", "rejected"].includes(x.status), "HIA_STATUS");
    if (x.status === "completed") need(object(x.result) && x.operation === undefined && x.error === undefined, "HIA_COMPLETED");
    if (x.status === "accepted" || x.status === "unknown") {
      need(object(x.operation) && Object.keys(x.operation).length === 4 &&
        Object.prototype.hasOwnProperty.call(x.operation, "report_artifact") && typeof x.operation.host === "string" && typeof x.operation.job_id === "string" && NAME.test(x.operation.job_id), "HIA_OPERATION");
      need(typeof x.operation.request_sha256 === "string" && HASH.test(x.operation.request_sha256) && x.result === undefined, "HIA_REQUEST_BINDING");
    }
    if (x.status === "unknown" || x.status === "rejected") need(object(x.error) && typeof x.error.code === "string", "HIA_ERROR");
    return x;
  }
  function publicCopy(raw) {
    const value = JSON.parse(JSON.stringify(raw)), redactions = [];
    function visit(x, path, depth) {
      need(depth <= 64, "REDACTION_DEPTH");
      if (!x || typeof x !== "object") return;
      if (Object.prototype.hasOwnProperty.call(x, "launch_nonce")) { delete x.launch_nonce; redactions.push(path + ".launch_nonce"); }
      if (x.type === "text" && typeof x.text === "string") {
        const original = x.text;
        let parsed, valid = false;
        try { parsed = JSON.parse(original); valid = object(parsed) || Array.isArray(parsed); } catch (_) {}
        if (valid) {
          const count = redactions.length;
          visit(parsed, path + ".text::json", depth + 1);
          if (redactions.length !== count) {
            const bytes = utf8(original);
            x.text = JSON.stringify(parsed);
            x.public_text_projection = {kind: "nonce-redacted-json-reserialization",
              original_bytes: bytes.length, original_sha256: sha256(bytes)};
          }
        } else {
          const bytes = utf8(original);
          x.text = "[private non-JSON MCP text retained in original caller response]";
          x.public_text_projection = {kind: "non-json-text-withheld",
            original_bytes: bytes.length, original_sha256: sha256(bytes)};
          redactions.push(path + ".text");
        }
      }
      for (const [k, v] of Object.entries(x)) visit(v, path + "." + k, depth + 1);
    }
    visit(value, "$", 0);
    return {value, redactions};
  }
  return {need, object, canonical, equal, utf8, textOf, fromHex, base64, unbase64, sha256, parse, named, reference, envelope, publicCopy};
}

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

function hiaSerialArtifactsV1(W, B, state, clock, J, client) {
  const cap = {
    context_manifest: 65536, candidate_core: 1048576, candidate_diagnostics: 1048576,
    verification_receipt: 1048576, assumptions: 1048576, evidence: 2097152,
    native_image: 8388608, build_receipt: 1048576, build_object: 8388608,
    evaluation: 1048576, measurements: 8388608, ledger: 4194304, rejection_details: 1048576
  };
  function enroll(role, reference) {
    W.need(Object.prototype.hasOwnProperty.call(cap, role), "ARTIFACT_ROLE");
    W.reference(reference);
    const existing = state.artifacts.find(x => x.reference.id === reference.id);
    if (existing) {
      W.need(W.equal(existing.reference, reference), "ARTIFACT_ID_CHANGED");
      if (!existing.roles.includes(role)) existing.roles.push(role);
      existing.maximum_bytes = Math.min(existing.maximum_bytes, cap[role]);
      return existing;
    }
    W.need(state.artifacts.length < B.limits.artifacts, "ARTIFACT_COUNT_CAP");
    const item = {index: state.artifacts.length, roles: [role], reference: JSON.parse(JSON.stringify(reference)),
      maximum_bytes: cap[role], bytes: 0, pages: 0, complete: false, cursors: []};
    state.artifacts.push(item);
    return item;
  }
  function fromCall(row) {
    if (!row.changing) return;
    const response = load(B.cache_prefix + "call_" + row.index + "_domain_response");
    if (!response) return;
    if (response.error?.details_artifact) enroll("rejection_details", response.error.details_artifact);
    if (response.status !== "completed") return;
    const r = response.result;
    if (row.tool === "hia_context") enroll("context_manifest", r.manifest);
    if (row.tool === "hia_candidate") { enroll("candidate_core", r.candidate); enroll("candidate_diagnostics", r.diagnostics); }
    if (row.tool === "hia_verify") {
      enroll("verification_receipt", r.verification_receipt);
      W.need(Array.isArray(r.checks) && r.checks.length <= 8, "PROOF_CHECK_COUNT");
      for (const check of r.checks) { enroll("assumptions", check.assumptions_artifact); enroll("evidence", check.evidence_artifact); }
    }
    if (row.tool === "hia_emit") { enroll("native_image", r.native_artifact); enroll("build_receipt", r.build_receipt); }
    if (row.tool === "hia_evaluate") {
      enroll("evaluation", r.evaluation_receipt); enroll("measurements", r.measurements); enroll("ledger", r.full_cost_ledger);
    }
  }
  async function readOne(item) {
    let cursor = null, total = 0;
    const parts = [];
    J.keep("artifact_" + item.index + "_parts", parts);
    for (let page = 0; page < B.limits.artifact_pages; page++) {
      clock.observe();
      const args = {catalog_sha256: B.catalog_sha256, artifact: item.reference, max_bytes: 65536};
      if (cursor !== null) args.cursor = cursor;
      const r = await client.call("hia_read", args, false);
      W.need(W.equal(r.artifact, item.reference), "ARTIFACT_PAGE_IDENTITY");
      const bytes = r.encoding === "utf8" ? W.utf8(r.content) :
        r.encoding === "base64" ? W.unbase64(r.content, 65536) : null;
      W.need(bytes !== null && bytes.length <= 65536, "ARTIFACT_PAGE_ENCODING");
      W.need(r.next_cursor === null || typeof r.next_cursor === "string" &&
        r.next_cursor.length > 0 && r.next_cursor.length <= 512, "ARTIFACT_CURSOR_TYPE");
      W.need(r.next_cursor === null || bytes.length > 0, "ARTIFACT_PAGE_NO_PROGRESS");
      W.need(total + bytes.length <= item.maximum_bytes &&
        state.collected_artifact_bytes + bytes.length <= B.limits.collected_artifact_bytes, "ARTIFACT_BYTE_CAP");
      const part = {page, offset: total, bytes: bytes.length, sha256: W.sha256(bytes), data_base64: W.base64(bytes)};
      parts.push(part); item.pages++; item.bytes += bytes.length;
      state.collected_artifact_bytes += bytes.length; total += bytes.length;
      J.keep("artifact_" + item.index + "_parts", parts);
      await J.append("artifact_bytes", {artifact: item.index, reference: item.reference, ...part});
      if (r.next_cursor === null) { cursor = null; break; }
      W.need(!item.cursors.includes(r.next_cursor), "ARTIFACT_CURSOR_CYCLE");
      item.cursors.push(r.next_cursor); cursor = r.next_cursor;
    }
    W.need(cursor === null, "ARTIFACT_PAGE_LIMIT");
    const bytes = new Uint8Array(total);
    let at = 0;
    for (const part of parts) {
      const data = W.unbase64(part.data_base64, 65536);
      W.need(part.offset === at && data.length === part.bytes, "ARTIFACT_PART_ORDER");
      bytes.set(data, at); at += data.length;
    }
    W.need(at === total && W.sha256(bytes) === item.reference.sha256, "ARTIFACT_COMPLETE_SHA256");
    item.complete = true;
    J.keep("artifact_" + item.index + "_complete", {reference: item.reference, bytes: total, data_base64: W.base64(bytes)});
    await J.append("artifact_complete", item);
    if (item.roles.includes("build_receipt")) {
      const document = JSON.parse(W.textOf(bytes));
      J.keep("build_receipt_document", document);
      W.need(document.schema === "hepta.hia.agent.build.v1", "BUILD_RECEIPT_SCHEMA");
      W.need(W.equal(document.context, state.results.context.context) &&
        W.equal(document.candidate, state.results.candidate.candidate) &&
        W.equal(document.native_artifact, state.results.emit.native_artifact), "BUILD_RECEIPT_SUBJECT");
      W.need(document.output_kind === "shared" && document.codegen?.kind === "canonical" &&
        W.equal(document.codegen.lowering_profile, B.profiles.lowering), "BUILD_RECEIPT_CODEGEN");
      W.need(document.core_sha256 === B.core_sha256 && document.object_artifact?.sha256 === document.object_sha256 &&
        W.equal(document.object_artifact, document.native_build?.object_artifact), "BUILD_OBJECT_BINDING");
      enroll("build_object", document.object_artifact);
    }
    if (item.roles.includes("context_manifest")) {
      const document = JSON.parse(W.textOf(bytes));
      J.keep("context_manifest_document", document);
      W.need(document.schema === "hepta.hia.agent.context.v1" && document.catalog_sha256 === B.catalog_sha256 &&
        W.equal(document.installation, B.installation) && W.equal(document.workload, B.artifacts.workload) &&
        W.equal(document.objective, B.artifacts.objective), "CONTEXT_MANIFEST_BINDING");
      W.need(W.equal(document.budget, state.calls[0].arguments.budget), "CONTEXT_BUDGET_BINDING");
    }
    clock.observe();
  }
  async function collect() {
    const originalCalls = state.calls.filter(x => x.changing);
    for (const row of originalCalls) fromCall(row);
    for (let i = 0; i < state.artifacts.length; i++) {
      try { await readOne(state.artifacts[i]); }
      catch (primary) { J.first(primary, "artifact_" + i); state.artifacts[i].failed = true; break; }
    }
  }
  function checkBinding() {
    const result = state.results, native = state.artifacts.find(x => x.roles.includes("native_image"));
    W.need(result.context && result.emit && result.evaluate && native?.complete && native.bytes > 0, "POSTCHECK_INPUT_GAP");
    const needed = ["context_manifest", "candidate_core", "candidate_diagnostics", "verification_receipt",
      "assumptions", "evidence", "native_image", "build_receipt", "build_object", "evaluation", "measurements", "ledger"];
    W.need(needed.every(role => state.artifacts.some(x => x.complete && x.roles.includes(role))), "POSTCHECK_ARTIFACT_GAP");
    return {
      context: result.context.context, native_artifact: result.emit.native_artifact, native_artifact_bytes: native.bytes,
      workload_artifact: B.artifacts.workload, objective_artifact: B.artifacts.objective, core_sha256: B.core_sha256,
      preparation_sha256: B.preparation.sha256, measurements_artifact: result.evaluate.measurements,
      evaluation_artifact: result.evaluate.evaluation_receipt, ledger_artifact: result.evaluate.full_cost_ledger
    };
  }
  return {collect, checkBinding};
}

async function hiaRendererSerialWindowV1(B) {
  const W = hiaSerialWireV1();
  W.need(B.schema === "hepta.hia-renderer.serial-window-binding.v1" &&
    B.run_id === "ndu-hia-renderer12-ca8ebade3ce1-v3-serial2", "FROZEN_BINDING");
  W.need(load(B.cache_prefix + "submitted") === undefined, "SERIAL_WINDOW_ALREADY_ATTEMPTED");
  const t0 = Date.now();
  W.need(Number.isSafeInteger(t0), "CLOCK_TYPE");
  const state = {
    schema: "hepta.hia-renderer.serial-window-state.v1", binding: B,
    clock: {kind: "orchestrator_wall_clock", start_ms: t0, last_ms: t0,
      science_deadline_ms: t0 + B.limits.science_ms, science_closed: false,
      collection_start_ms: null, collection_deadline_ms: null},
    counters: {effect_attempts: 0, effect_terminal_recovery_attempts: 0,
      artifact_read_attempts: 0, read_terminal_recovery_attempts: 0,
      process_wait_attempts: 0, process_read_attempts: 0,
      git_create_attempts: 0, git_readback_attempts: 0},
    journal: {frames: 0, raw_records: 0, serialized_bytes: 0, flushed_bytes: 0, blobs: [], unverified_blob: null,
      private_records: [], private_bytes: 0, private_incomplete: false},
    calls: [], results: {}, artifacts: [], collected_artifact_bytes: 0,
    primary: null, secondary: [], secondary_lost: 0, postcheck_binding: null,
    scientific_pass: false, independent_postcheck_executed: false, Library_complete: false
  };
  store(B.cache_prefix + "submitted", {run_id: B.run_id, start_ms: t0, maximum_windows: 1});
  store(B.cache_prefix + "state", state);
  const clock = hiaSerialClockV1(W, B, state), J = hiaSerialJournalV1(W, B, state, clock);
  const client = hiaSerialClientV1(W, B, state, clock, J);
  const artifacts = hiaSerialArtifactsV1(W, B, state, clock, J, client);
  const args = suffix => ({catalog_sha256: B.catalog_sha256, request_key: B.request_prefix + "-" + suffix});
  try {
    await J.append("independent_window_original_intent", {binding: B, original_window_unchanged: true}, true);
    const remaining = clock.science();
    const context = await client.call("hia_context", {
      ...args("context"), compiler_profile: B.profiles.compiler, target_profile: B.profiles.target,
      baseline_program: null, workload: B.artifacts.workload, objective: B.artifacts.objective,
      budget: {cost_policy: B.artifacts.cost_policy, max_candidates: 1, max_memory_bytes: "536870912",
        max_model_tokens: 0, max_native_wall_ms: 60000, max_total_wall_ms: remaining}
    }, true);
    state.results.context = context;
    W.named(context.context); W.reference(context.manifest);
    W.need(Object.keys(context.context).length === 2 && context.context.id !== B.old_context.id &&
      context.context.sha256 === context.manifest.sha256, "NEW_CONTEXT_BINDING");
    W.need(W.equal(context.compiler_profile, B.profiles.compiler) && W.equal(context.target_profile, B.profiles.target) &&
      context.resource_reservation_held === false && context.context_is_execution_authority === false, "CONTEXT_SCOPE");

    const candidate = await client.call("hia_candidate", {
      ...args("candidate"), context: context.context,
      change: {kind: "import", format: "hia-asm.v1", source: B.artifacts.source}
    }, true);
    state.results.candidate = candidate; W.reference(candidate.candidate); W.reference(candidate.diagnostics);
    W.need(candidate.candidate.id !== B.old_candidate.id && candidate.candidate.sha256 === B.core_sha256 &&
      candidate.base_program === null && candidate.core_admitted === true &&
      candidate.behavior_equivalence_proved === false && candidate.adopted === false, "EXACT_NEW_CANDIDATE");

    const verified = await client.call("hia_verify", {
      ...args("verify"), context: context.context, candidate: candidate.candidate, base_program: null,
      validation_profile: B.profiles.validation, subject: {kind: "core"}, claims: ["core_admission"]
    }, true);
    state.results.verify = verified; W.reference(verified.verification_receipt);
    W.need(W.equal(verified.candidate, candidate.candidate) && W.equal(verified.subject, {kind: "core"}) &&
      verified.adopted === false && Array.isArray(verified.checks) && verified.checks.length === 1, "CORE_CHECK_SCOPE");
    const proof = verified.checks[0];
    W.need(proof.claim === "core_admission" && proof.status === "proved" &&
      W.equal(proof.profile, B.profiles.validation) && W.equal(proof.checker?.installation, B.installation), "CORE_CHECK_IDENTITY");
    W.need(proof.subject?.kind === "core" && W.equal(proof.subject.context, context.context) &&
      W.equal(proof.subject.target_profile, B.profiles.target) && W.equal(proof.subject.candidate, candidate.candidate) &&
      proof.subject.candidate_core_sha256 === B.core_sha256 && proof.subject.base_program === null &&
      proof.subject.base_core_sha256 === null && proof.global_safety_proved === false &&
      proof.execution_authority_granted === false, "CORE_CHECK_SUBJECT");

    const emitted = await client.call("hia_emit", {
      ...args("emit"), context: context.context, candidate: candidate.candidate,
      backend_profile: B.profiles.backend, output_kind: "shared",
      codegen: {kind: "canonical", lowering_profile: B.profiles.lowering},
      verification_receipts: [verified.verification_receipt]
    }, true);
    state.results.emit = emitted; W.reference(emitted.native_artifact); W.reference(emitted.build_receipt);
    W.need(W.equal(emitted.candidate, candidate.candidate) && W.equal(emitted.backend_profile, B.profiles.backend) &&
      W.equal(emitted.target_profile, B.profiles.target) && emitted.codegen_backend === "hia-direct" &&
      emitted.llvm_codegen_used === false && emitted.external_assembler_used === false &&
      emitted.linker_used === true && emitted.native_execution_observed === false && emitted.adopted === false, "DIRECT_EMISSION_SCOPE");

    const evaluated = await client.call("hia_evaluate", {
      ...args("evaluate"), context: context.context,
      baseline_artifact: emitted.native_artifact, candidate_artifact: emitted.native_artifact,
      build_receipt: emitted.build_receipt, verification_receipts: [verified.verification_receipt]
    }, true);
    state.results.evaluate = evaluated;
    W.need(W.equal(evaluated.baseline_artifact, emitted.native_artifact) &&
      W.equal(evaluated.candidate_artifact, emitted.native_artifact) &&
      evaluated.report_complete === true && evaluated.termination_confirmed === true &&
      evaluated.adopted === false, "EVALUATION_BINDING");
    W.need(evaluated.planned_workload_complete === true && evaluated.outcome === "unchanged", "FINITE_WORKLOAD_NOT_COMPLETE");
  } catch (primary) { J.first(primary, "science_prefix"); }

  try {
    clock.collection();
    await artifacts.collect();
    if (state.primary === null) {
      state.postcheck_binding = artifacts.checkBinding();
      await J.append("unchanged_checker_input_binding", {
        checker_blob: B.original_checker_blob, binding: state.postcheck_binding,
        original_preparation: B.preparation, original_workload: B.workload_original,
        source_zip: B.prior.complete_prepare_zip_carrier,
        old_clock_must_not_be_reused_or_modified: true,
        checkpoint_deadline_ms: state.clock.collection_deadline_ms,
        checker_executed: false
      }, true);
    }
    clock.observe();
  } catch (primary) { J.first(primary, "original_collection"); }

  const scienceRows = state.calls.filter(row => row.changing);
  const timely = scienceRows.length === 5 && scienceRows.every(row => row.returned_before_science_deadline);
  const provisional = {
    schema: "hepta.hia-renderer.serial-original-carrier.v1", run_id: B.run_id, binding: B,
    status: state.primary === null && timely && state.postcheck_binding !== null ?
      "READY_FOR_UNCHANGED_INDEPENDENT_POSTCHECK" : "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS",
    original_window_retained: B.prior, old_actual_counts: B.prior_actual_counts,
    clock: state.clock, new_actual_tool_attempts: state.counters, calls: state.calls, results: state.results,
    artifacts: state.artifacts, collected_artifact_bytes: state.collected_artifact_bytes,
    raw_frames: {schema: "ordered public-projection NDJSON frames, exact concatenation in blob order", ...state.journal},
    first_failure: state.primary, secondary_failures: state.secondary, secondary_lost: state.secondary_lost,
    failure_retention_gaps: {primary_cache: state.primary_cache_lost === true,
      primary_diagnostic: state.primary_diagnostic_lost === true, state_cache: state.state_cache_lost === true},
    science_responses_all_returned_before_deadline: timely, postcheck_binding: state.postcheck_binding,
    planned_new_reference_entry_calls: 24, planned_new_native_entry_calls: 24,
    actual_new_reference_entry_calls: null, actual_new_native_entry_calls: null,
    new_preparation_calls: 0, new_oracle_calls: 0, new_hia_artifact_calls: 0, new_adoption_calls: 0,
    scientific_pass: false, independent_postcheck_executed: false,
    actual_native_raw_buffers_archived: false, external_costs_complete: false,
    Library_status: "NOT_YET_SAVED", provisional_delivery: true,
    client_timeout_is_worker_termination: false, automatic_scientific_retries: 0
  };
  try { J.keep("provisional_carrier", provisional); }
  catch (primary) {
    J.first(primary, "provisional_cache");
    provisional.first_failure = state.primary;
    provisional.status = "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS";
  }
  let receipt = null;
  try { receipt = await J.finish(provisional); clock.observe(); }
  catch (primary) { J.first(primary, "final_retention"); }
  try { J.keep("state", state); } catch (primary) { J.first(primary, "final_state_cache"); }
  const outcome = {run_id: B.run_id, complete_git_carrier: receipt,
    status: state.primary === null ? provisional.status : "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS",
    first_failure: state.primary, scientific_pass: false, independent_postcheck_executed: false,
    Library_complete: false, private_originals_complete: false,
    private_originals: provisional.private_originals ?? null, original_job_ids: state.calls.filter(row => row.changing && row.operation).map(row => row.operation),
    original_read_jobs: state.calls.filter(row => !row.changing && row.operation).length,
    actual_tool_attempts: state.counters, collection_deadline_ms: state.clock.collection_deadline_ms};
  try { J.keep("outcome", outcome); }
  catch (primary) {
    J.first(primary, "outcome_cache");
    outcome.first_failure = state.primary;
    outcome.status = "PRESERVED_PREFIX_NOT_SCIENTIFIC_PASS";
  }
  return outcome;
}

const HIA_SERIAL_BINDING_V1 = {"schema":"hepta.hia-renderer.serial-window-binding.v1","run_id":"ndu-hia-renderer12-ca8ebade3ce1-v3-serial2","repository":"TrillionniumFoundation/hepta-private-ci","request_prefix":"ndu-hia-renderer12-ca8ebade3ce1-v3-serial2","cache_prefix":"runtime_hia_renderer12_v3_serial2_","host":"x230","catalog_sha256":"e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9","profiles":{"artifact":{"id":"hia-artifact-v1","sha256":"446331ac5e87a161a49a3df0330aabf3d38273b481c4637ebc15ff28635c1d1a"},"compiler":{"id":"hia-compiler-v1","sha256":"d182764194579f7a23cb78f88c245dfe15dd5f3fe993ff237dc5cc95b23ff31f"},"target":{"id":"hia-target-v1","sha256":"1b899b87637db6848c49d31e6df0b66cde994ee3d2a5a426141bc2468d080dd7"},"backend":{"id":"hia-backend-v1","sha256":"18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76"},"lowering":{"id":"hia-lowering-v1","sha256":"863aec21c079762f40f6d77bf4bda1b05a7e4b5c0a90893b82044f7cc5a8723a"},"validation":{"id":"hia-validation-v1","sha256":"df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b"}},"installation":{"backend_sha256":"b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98","catalog_sha256":"e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9","native_helpers_sha256":"7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc","worker_sha256":"66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498"},"worker":{"backend_sha256":"b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98","catalog_sha256":"e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9","native_helpers_sha256":"7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc","worker_sha256":"66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498","profile_sha256":"8c194a7fd3477bed2a3f8e42a7ef0db41cb6e1eade0210541812311d51cc8e8c"},"artifacts":{"source":{"id":"a-b40a14cfae6447b7846d51bacaf3464b","sha256":"8b7dc8c5647f6c8e45099a73ed574ad0cda301de48d7fa6513d2dd9f4951339a","uri":"hia://artifacts/d77e3c142a3848b99b621b3a9c479ed2"},"workload":{"id":"a-459083084e7b49bcaff3d241b3e0d3a4","sha256":"90b9276220ecdca0f3c8d6cfcd0eb9f2f924eacf9eb4630f90c83161ea9bda41","uri":"hia://artifacts/e46c2ce9ecf446899817c327b7cbfecc"},"objective":{"id":"a-7f2541f2959244b38189799cfe2dc926","sha256":"b8b1541b217f68c236ab5e814d778216fb431a5857d2247e94ca56a558be30b1","uri":"hia://artifacts/c4d7b5f8ddb549afa651728922acb828"},"cost_policy":{"id":"a-692ca0f1e305408181862721cdfc8cec","sha256":"4d4163dce701abe840ffbddafe5926809f71476a9276b55f9c0d80e432a1f93f","uri":"hia://artifacts/f2a24cc4818840beb4c45b20f8710c79"}},"core_sha256":"e04c6d8017e90860a813429a97a67d6f23e3c9583e68232dbf9fe09eae9f34cb","old_context":{"id":"ctx-a34f54ad04d44f638c9874ff76514ddd","sha256":"99b7e7ae3762b6709d9b45708836999cdafc4441c942c2865f7d8c5184164ba1"},"old_candidate":{"id":"a-33fa5cd289c5422d886b8af634f2e704","sha256":"e04c6d8017e90860a813429a97a67d6f23e3c9583e68232dbf9fe09eae9f34cb","uri":"hia://artifacts/f801bf68e8894c16a4177ffa9ccb7198"},"preparation":{"path":"actual/data/PREPARATION.json","bytes":30046,"sha256":"1056aeea1085ada580eb5b4f64c328919f21d78f3552c17281d7969fe6e67f9e"},"workload_original":{"path":"actual/data/WORKLOAD.json","bytes":717778,"sha256":"90b9276220ecdca0f3c8d6cfcd0eb9f2f924eacf9eb4630f90c83161ea9bda41"},"original_checker_blob":"8f57dd30cd3f63f82064cb9a1663ed285b0830e8","prior":{"original_prefix_terminal":"d542b4d2a6b3f2597d1f779ad98ac782a04e7101","readonly_binding":"644af2544c01d46cb54768db0f866cef71a73724","finite52_source":"99d5580b571bb0feb459ba5ed98ede48ebae443c","complete_prepare_zip_carrier":"112f502e376320b8ed44c5f9f3fc22f3fffd994a","prepare_first_response":"2adc2112b8b20d5b5c0d9a6089cf33ec21f8f0fe","original_ROOT_acceptance":"b32c1199f8d18f67bc9b225ea93abcb9718fd18c","source_ROOT_acceptance":"cb8ec6f979c2ffda7cea892a350311e7052b704b","zip_bytes":1431733,"zip_sha256":"d9512416891aeb9e7b69965f801b4ca74fae20bddd983bbd55f938516bf91c3e","original_members":115,"original_expanded_bytes":3488452,"old_science_deadline_elapsed":true,"old_emit":0,"old_evaluate":0,"serial1":{"run_id":"ndu-hia-renderer12-ca8ebade3ce1-v3-serial1","source_packet":"d19b2cdd0148d211e7f3ce43b56fa2f2d415a24d","source_generation":"f7cf7a6fdd5b57720114e3c2be0a2f8fc79967751177942498e478772dab57aa","failure_carrier":"c6bb53a8f0da00a77e7a2b72e6a15302cba96264","public_wait":"718b38beaf6ef40a18735ee5bb3653a275beade8","original_job_readback":"e0a34eb3674e80a15477267140c4ffb4aea5a222","original_operation":{"host":"x230","job_id":"1a2d096d654-5600-5c","request_sha256":"1759b4021502b3ab3e75650d80b3048cc26420bba526956b5a75a895ba964ff0"},"context":{"id":"ctx-a34f54ad04d44f638c9874ff76514ddd","sha256":"99b7e7ae3762b6709d9b45708836999cdafc4441c942c2865f7d8c5184164ba1"},"window_closed_by_parser_failure":true,"science_clock_not_reused":true,"worker_context_completed":true,"context_is_execution_authority":false,"resource_reservation_held":false,"initial_effect_attempts":1,"recorded_tool_attempts_at_failed_carrier":{"effect_attempts":1,"effect_terminal_recovery_attempts":0,"artifact_read_attempts":0,"read_terminal_recovery_attempts":0,"process_wait_attempts":1,"process_read_attempts":0,"git_create_attempts":4,"git_readback_attempts":4},"later_original_job_read_attempts":1,"candidate":0,"core_verify":0,"emit":0,"evaluate":0,"VM":0,"native":0,"postcheck":0,"adopt":0,"scientific_pass":false},"original_prefix_context":{"id":"ctx-1426c2fa7ccf403bba20d82115b1b618","sha256":"babf7f3447c083e4d55496397af44b5860029c3e4052246dc04d0cc1e203d3e4"},"prior_actual_counts_before_serial1":{"prepare_calls":1,"oracle_calls":12,"oracle_round_words":19520,"oracle_domain_checks":48800,"oracle_search_comparisons":585424,"h_artifact":4,"context":1,"candidate":1,"core_verify":1,"emit":0,"evaluate":0,"VM":0,"native":0,"postcheck":0,"adopt":0}},"prior_actual_counts":{"prepare_calls":1,"oracle_calls":12,"oracle_round_words":19520,"oracle_domain_checks":48800,"oracle_search_comparisons":585424,"h_artifact":4,"context":2,"candidate":1,"core_verify":1,"emit":0,"evaluate":0,"VM":0,"native":0,"postcheck":0,"adopt":0},"limits":{"science_ms":540000,"collection_ms":900000,"minimum_stage_remaining_ms":120000,"worker_timeout_seconds":120,"context_memory_bytes":536870912,"native_combined_wall_ms":60000,"reference_steps_per_entry":10000000,"reference_heap_bytes":16777216,"reference_call_depth":256,"artifacts":24,"artifact_pages":512,"collected_artifact_bytes":33554432,"waits_per_call":8,"process_wait_attempts":1024,"job_pages_per_call":33,"process_read_attempts":4096,"worker_stream_bytes":524288,"hia_initial_calls":517,"frames":8192,"chunk_bytes":1048576,"original_bytes":62914560,"original_files":124,"single_original_bytes":8388608,"final_reserve_bytes":4194304,"added_execution_source_bytes":262144,"added_execution_source_files":16,"union_expanded_bytes":67108864,"union_files":256,"git_create_attempts":126,"git_readback_attempts":126},"fixed_scientific_counts":{"prepare_new":0,"oracle_new":0,"hia_artifact_new":0,"context_new_max":1,"candidate_new_max":1,"core_verify_new_max":1,"emit_new_max":1,"evaluate_new_max":1,"reference_planned_new":24,"native_planned_new":24,"postcheck_max":1,"adopt":0},"source_contract":{"all_five_effect_calls_serial":true,"one_original_key_terminal_recovery_max_per_call":true,"same_artifact_for_baseline_and_candidate":true,"unknown_only_original_job_observation":true,"client_timeout_terminates_worker":false,"late_science_result_eligible":false,"collection_does_not_extend_science":true,"original_checker_unchanged":true,"old_CLOCK_immutable":true,"full_native_raw_output_available":false,"mcp_structured_content_requires_nonnull_object":true,"mcp_text_fallback_requires_object":true,"new_run_is_not_serial1_retry":true},"installed_scope":{"catalog_complete_input_schemas":9,"installed_catalog_prefix_pages":6,"whole_installed_catalog_read":false,"whole_installed_catalog_hash_recomputed":false,"complete_installed_evaluate_output_schema_retained":false,"static_full_catalog_source_blob":"98504daeb14de9c560091bc0f024bf35867995d0","provider_terminal_protocol_blob":"4d486fe087cfb84c0d8bee3d7d078cf809044161","selected_profile_permits_target_execution":true,"checked_release_available":false,"whole_native_delivery_qualified":false,"independent_buffer_native_refinement":"unsupported"},"history_retention":{"serial1_public_safe_control_refs":["c6bb53a8f0da00a77e7a2b72e6a15302cba96264","718b38beaf6ef40a18735ee5bb3653a275beade8","e0a34eb3674e80a15477267140c4ffb4aea5a222"],"serial1_private_first_responses":"retain separately through Runtime existing raw caller originals; public nonce-redacted copies are not replacements","serial1_cache_prefix":"runtime_hia_renderer12_v3_serial1_","serial1_added_to_current_union":false,"current_union_exact_scope":"original prepare 115 members plus serial2 execution sources and bounded PUBLIC-projection NDJSON/carrier only","whole_history_combined_capacity_proved":false,"private_history_complete_library_delivery_inferred":false,"old_bytes_deleted_or_refunded":false,"serial2_private_set_in_current_union":false,"serial2_private_set_cap":{"bytes":67108864,"files":64},"serial2_two_sets_hard_cap_sum":{"bytes":134217728,"files":320},"serial2_private_cached_is_library_delivered":false},"private_retention":{"schema":"hepta.hia-renderer.private-retention-limits.v1","records":6154,"single_bytes":8388608,"data_bytes":62914560,"manifest_bytes":3145728,"chunk_bytes":1048576,"files":64,"total_bytes":67108864,"included_in_public_union":false,"window":"same collection_deadline_ms; no new clock","destination":"Runtime private Library originals; no launch_nonce in Git","completion_requires":"actual complete Library receipts, byte/hash/offset reconciliation, original deadline","delivery_receipt_bytes":1048576,"layout":"up to 60 one-MiB data chunks plus bounded manifest and actual delivery receipt; at most 62 normal files"}};
const HIA_SERIAL_OUTCOME_V1 = await hiaRendererSerialWindowV1(HIA_SERIAL_BINDING_V1);
text(HIA_SERIAL_OUTCOME_V1);
