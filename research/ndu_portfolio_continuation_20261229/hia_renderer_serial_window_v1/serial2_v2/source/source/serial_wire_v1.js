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
