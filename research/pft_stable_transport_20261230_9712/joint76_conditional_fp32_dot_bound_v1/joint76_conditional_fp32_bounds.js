// Source-only preparation. No call is made by evaluating this declaration.
function createJoint76ConditionalFP32BoundsV8() {
  "use strict";
  const VERSION = "pft.joint76.conditional-fp32-dot-bound.v1";
  const COMMIT = "5bc7574808480b593d7b2584a34b828c21eee427";
  const LIMITS = Object.freeze({
    rows: 3, features: 128, columns: 76, inputCharacters: 150000,
    outputBytes: 262144, majorArithmetic: 200000, integerBits: 1024,
    residualBits: 563, f32Words: 10496, absoluteProducts: 58368
  });
  const PINS = {
  "files": {
    "affine_input": {
      "bytes": 86463,
      "sha256": "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"
    },
    "diagnostics": {
      "bytes": 51695,
      "sha256": "e1acaaf4e9193d930f92e12e420e7fdd3242e1501168e1b609c7f1f3da8b0269"
    },
    "storage_receipt": {
      "bytes": 4271,
      "sha256": "7ca2dfebaa4e37a65b968540cedf535cdfac1a6b23ea8932d8e247bae9064bde"
    },
    "storage_outer": {
      "bytes": 3505,
      "sha256": "b1df00d747a8adb2ebe1bf89485bcb80cfb7878162608e318d35cb66f3b4a07b"
    },
    "candidate": {
      "bytes": 1536,
      "sha256": "3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"
    },
    "capsule": {
      "bytes": 42008,
      "sha256": "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"
    }
  },
  "segments": [
    {
      "name": "teacher_hidden",
      "offset": 0,
      "bytes": 6144,
      "sha256": "5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0",
      "dtype": "float32",
      "shape": [
        12,
        128
      ],
      "npz": "KL_TEACHER.npz",
      "npy": "hidden.npy"
    },
    {
      "name": "protect_hidden",
      "offset": 6144,
      "bytes": 16384,
      "sha256": "669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b",
      "dtype": "float32",
      "shape": [
        32,
        128
      ],
      "npz": "KL_PROTECT.npz",
      "npy": "hidden.npy"
    },
    {
      "name": "original_rows",
      "offset": 22528,
      "bytes": 1536,
      "sha256": "c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab",
      "dtype": "float32",
      "shape": [
        3,
        128
      ],
      "npz": "KL_PATCH.npz",
      "npy": "original_rows.npy"
    },
    {
      "name": "rows",
      "offset": 24064,
      "bytes": 1536,
      "sha256": "ec4d3bcfa142c962a25308b1be9b8300083116e91c099b88a556a1d6aeba978e",
      "dtype": "float32",
      "shape": [
        3,
        128
      ],
      "npz": "KL_PATCH.npz",
      "npy": "rows.npy"
    },
    {
      "name": "row_ids",
      "offset": 25600,
      "bytes": 24,
      "sha256": "63590eff9d42e916dfa709c74533bffac52436044056dafcb230a98096266da4",
      "dtype": "int64",
      "shape": [
        3
      ],
      "npz": "KL_PATCH.npz",
      "npy": "row_ids.npy"
    },
    {
      "name": "parent_new32_hidden",
      "offset": 25624,
      "bytes": 16384,
      "sha256": "24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9",
      "dtype": "float32",
      "shape": [
        32,
        128
      ],
      "npz": "PARENT_NEW32.npz",
      "npy": "hidden.npy"
    }
  ],
  "checkpoint": {
    "bytes": 28143920,
    "sha256": "116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"
  },
  "head": {
    "bytes": 25755648,
    "dtype": "float32",
    "sha256": "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6",
    "shape": [
      50304,
      128
    ]
  }
};
function sha256Bytes(bytes) {
const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
let H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
const n=bytes.length, total=Math.ceil((n+9)/64)*64, a=new Uint8Array(total); a.set(bytes);a[n]=128;
let bits=BigInt(n)*8n;for(let j=0;j<8;j++){a[total-1-j]=Number(bits&255n);bits>>=8n;}
const R=(x,n)=>(x>>>n)|(x<<(32-n));
for(let offset=0;offset<total;offset+=64){const w=new Int32Array(64);for(let i=0;i<16;i++)w[i]=(a[offset+4*i]<<24)|(a[offset+4*i+1]<<16)|(a[offset+4*i+2]<<8)|a[offset+4*i+3];for(let i=16;i<64;i++){const s0=R(w[i-15],7)^R(w[i-15],18)^(w[i-15]>>>3),s1=R(w[i-2],17)^R(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0;}let [a0,b,c,d,e,f,g,h]=H;for(let i=0;i<64;i++){const s1=R(e,6)^R(e,11)^R(e,25),ch=(e&f)^((~e)&g),t1=(h+s1+ch+K[i]+w[i])|0,s0=R(a0,2)^R(a0,13)^R(a0,22),maj=(a0&b)^(a0&c)^(b&c),t2=(s0+maj)|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a0;a0=(t1+t2)|0;}H=H.map((v,i)=>(v+[a0,b,c,d,e,f,g,h][i])|0);}
return H.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
function utf8(s) { const out=[];for(const ch of s){const c=ch.codePointAt(0);if(c<128)out.push(c);else if(c<2048)out.push(192|(c>>6),128|(c&63));else if(c<65536)out.push(224|(c>>12),128|((c>>6)&63),128|(c&63));else out.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));}return Uint8Array.from(out);}


  class Rejected extends Error {
    constructor(code) { super(code); this.name = "InputRejected"; this.code = code; }
  }
  class BudgetFailure extends Error {
    constructor(code) { super(code); this.name = "ArithmeticBudgetExceeded"; this.code = code; }
  }
  const must = (ok, code) => { if (!ok) throw new Rejected(code); };
  const plain = x => x !== null && typeof x === "object" &&
    !Array.isArray(x) && Object.getPrototypeOf(x) === Object.prototype;
  const same = (x, y, code) => must(JSON.stringify(x) === JSON.stringify(y), code);
  const abs = x => x < 0n ? -x : x;
  const bits = x => x === 0n ? 0 : abs(x).toString(2).length;
  const hx = x => x.toString(16);
  function checked(x) {
    if (typeof x !== "bigint" || bits(x) > LIMITS.integerBits)
      throw new BudgetFailure("INTEGER_BIT_CAP");
    return x;
  }
  function arith(t, kind, fn) {
    const a = t.arithmetic;
    a.attempted++;
    if (a.admitted >= LIMITS.majorArithmetic)
      throw new BudgetFailure("MAJOR_ARITHMETIC_CAP");
    a.admitted++;
    a.by_kind[kind] = (a.by_kind[kind] || 0) + 1;
    const value = fn();
    a.returned++;
    checked(value);
    a.validated++;
    return value;
  }
  function hashMatch(bytes, pin, label, t) {
    must(bytes instanceof Uint8Array, label + "_BYTES_TYPE");
    t.hash_attempted++;
    t.hash_bytes_attempted += bytes.length;
    const actual = sha256Bytes(bytes);
    t.hash_returned++;
    t.hash_bytes_returned += bytes.length;
    must(bytes.length === pin.bytes && actual === pin.sha256, label + "_IDENTITY");
    t.hash_validated++;
  }
  function boundJSON(raw, pin, label, t) {
    must(typeof raw === "string" && raw.length <= pin.bytes, label + "_TEXT_CAP");
    for (const ch of raw) {
      const c = ch.codePointAt(0);
      must(c < 0xd800 || c > 0xdfff, label + "_UNPAIRED_SURROGATE");
    }
    hashMatch(utf8(raw), pin, label, t);
    t.json_attempted++;
    const value = JSON.parse(raw);
    t.json_returned++;
    must(plain(value), label + "_OBJECT");
    t.json_validated++;
    return value;
  }
  function decode64(text, size, label, t) {
    t.base64_attempted++;
    must(typeof text === "string" && text.length === 4 * Math.ceil(size / 3),
         label + "_BASE64_LENGTH");
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const pad = (3 - (size % 3)) % 3;
    const out = new Uint8Array(size);
    let pos = 0;
    for (let i = 0; i < text.length; i += 4) {
      const v = [];
      for (let j = 0; j < 4; j++) {
        const padding = i === text.length - 4 && j >= 4 - pad;
        if (padding) {
          must(text[i + j] === "=", label + "_BASE64_PADDING");
          v.push(0);
        } else {
          const q = alphabet.indexOf(text[i + j]);
          must(q >= 0, label + "_BASE64_ALPHABET");
          v.push(q);
        }
      }
      if (i === text.length - 4) {
        must(pad !== 1 || (v[2] & 3) === 0, label + "_BASE64_UNUSED_BITS");
        must(pad !== 2 || (v[1] & 15) === 0, label + "_BASE64_UNUSED_BITS");
      }
      const word = (v[0] << 18) | (v[1] << 12) | (v[2] << 6) | v[3];
      for (const shift of [16, 8, 0]) if (pos < size) out[pos++] = (word >>> shift) & 255;
    }
    t.base64_returned++;
    t.base64_bytes_returned += out.length;
    must(pos === size, label + "_BASE64_DECODE_SIZE");
    t.base64_validated++;
    return out;
  }
  function f32Rows(bytes, rows, label, t) {
    must(bytes.length === rows * 128 * 4, label + "_F32_SHAPE");
    const result = [];
    const stats = {words: 0, positive_zero: 0, negative_zero: 0, nonzero_subnormal: 0};
    t.f32_by_group[label] = stats;
    for (let r = 0; r < rows; r++) {
      const row = [];
      for (let c = 0; c < 128; c++) {
        t.f32_attempted++;
        const o = (r * 128 + c) * 4;
        const w = (bytes[o] | (bytes[o + 1] << 8) |
          (bytes[o + 2] << 16) | (bytes[o + 3] << 24)) >>> 0;
        const e = (w >>> 23) & 255, m = w & 0x7fffff, negative = (w >>> 31) === 1;
        must(e !== 255, label + "_NONFINITE_F32");
        let v = e === 0 ? BigInt(m) : BigInt(0x800000 + m) << BigInt(e - 1);
        if (negative) v = -v;
        t.f32_returned++;
        must(bits(v) <= 277, label + "_F32_INTEGER_BOUND");
        t.f32_validated++; stats.words++;
        if (e === 0 && m !== 0) { stats.nonzero_subnormal++; t.nonzero_subnormal_inputs++; }
        if (e === 0 && m === 0) stats[negative ? "negative_zero" : "positive_zero"]++;
        row.push(v);
      }
      result.push(row);
    }
    return result;
  }
  function residual(s, t) {
    t.inherited_residuals_attempted++;
    must(typeof s === "string" && s.length <= 142 &&
      /^-?(0|[1-9a-f][0-9a-f]*)$/.test(s) && s !== "-0", "RESIDUAL_CANONICAL_HEX");
    const negative = s[0] === "-", body = negative ? s.slice(1) : s;
    const value = BigInt("0x" + body) * (negative ? -1n : 1n);
    t.inherited_residuals_returned++;
    must(value.toString(16) === s && bits(value) <= LIMITS.residualBits, "RESIDUAL_BIT_CAP");
    t.inherited_residuals_validated++;
    return value;
  }

  function identity(value, pin, code) {
    must(plain(value) && value.bytes === pin.bytes && value.sha256 === pin.sha256, code);
  }
  function bindSources(input, diagnostic, receipt, outer, t) {
    must(input.schema === "pft.exact-affine.actual-reuse-input.v1", "AFFINE_SCHEMA");
    same(input.head_row_ids, [0, 2502, 4797], "AFFINE_HEAD_ROWS");
    must(input.dimensions.d === 128 && input.dimensions.m === 44 &&
      input.dimensions.k === 3 && input.dimensions.protected === 32 &&
      input.dimensions.targets === 12, "AFFINE_DIMENSIONS");
    same(input.parent_checkpoint_metadata, PINS.checkpoint, "PARENT_CHECKPOINT_METADATA");
    same(input.parent_head_metadata, PINS.head, "PARENT_HEAD_METADATA");
    must(input.source_audit_accepted === true, "INHERITED_AUDIT_STATUS");
    must(diagnostic.schema === "pft.joint76.storage-draft-result.v1" &&
      diagnostic.dtype === "ieee754-binary32-little-endian" &&
      diagnostic.integer_matrix_encoding === "canonical_signed_hex" &&
      diagnostic.residual_unit_power === -298, "DIAGNOSTIC_SCOPE");
    same(diagnostic.shape, [3, 128], "DIAGNOSTIC_SHAPE");
    same(diagnostic.head_row_ids, [0, 2502, 4797], "DIAGNOSTIC_HEAD_ROWS");
    must(diagnostic.column_order === "old protect32, original teacher12, exposed parent32",
         "DIAGNOSTIC_COLUMN_ORDER");
    must(diagnostic.adapter_feature_words === 9728 && diagnostic.core_parent_words === 384 &&
      diagnostic.new_rne_words === 384 && diagnostic.oldY_numeric_decodes === 0 &&
      diagnostic.old_witness_member_reads === 0, "INHERITED_COUNTS");
    must(receipt.schema === "pft.joint76.storage-receipt.v1" && receipt.completed === true &&
      Array.isArray(receipt.errors) && receipt.errors.length === 0, "STORAGE_COMPLETION");
    same(receipt.source_before, receipt.source_after, "STORAGE_SOURCE_BEFORE_AFTER");
    same(diagnostic.input_identities, receipt.input_identities, "STORAGE_INPUT_CONTEXT");
    identity(receipt.outputs["STORAGE_DIAGNOSTICS.private.json"], PINS.files.diagnostics,
             "STORAGE_DIAGNOSTICS_BINDING");
    identity(receipt.outputs["JOINT_ROWS_F32_LE.private.bin"], PINS.files.candidate,
             "STORAGE_CANDIDATE_BINDING");
    must(outer.schema === "pft.joint76.storage-outer.v1" && outer.completed === true &&
      outer.child_start_attempts === 1 && outer.child_exit_code === 0 &&
      outer.child_terminal_received === true && outer.terminal_unknown === false &&
      Array.isArray(outer.errors) && outer.errors.length === 0, "STORAGE_TERMINAL");
    same(outer.source_before, outer.source_after, "OUTER_SOURCE_BEFORE_AFTER");
    identity(outer.child_receipt_identity, PINS.files.storage_receipt, "OUTER_RECEIPT_BINDING");
    same(outer.child_result_outputs, receipt.outputs, "OUTER_OUTPUTS_BINDING");
    t.lineage_metadata_validated = true;
  }
  function capsuleViews(input, t) {
    const c = input.capsule;
    must(plain(c) && c.schema === "pft.kl.exact-lift-reuse-capsule.v1", "CAPSULE_SCHEMA");
    same(c.row_ids, [0, 2502, 4797], "CAPSULE_HEAD_ROWS");
    identity(c.data_identity, PINS.files.capsule, "CAPSULE_DECLARED_IDENTITY");
    must(Array.isArray(c.segments) && c.segments.length === 6, "CAPSULE_SEGMENT_COUNT");
    const bytes = decode64(c.data_base64, 42008, "CAPSULE", t);
    hashMatch(bytes, PINS.files.capsule, "CAPSULE", t);
    const views = {}, metadata = {};
    for (let j = 0; j < 6; j++) {
      const s = c.segments[j], pin = PINS.segments[j];
      must(s.name === pin.name && s.offset === pin.offset && s.bytes === pin.bytes &&
        s.npz === pin.npz && s.npy === pin.npy, "CAPSULE_SEGMENT_LAYOUT");
      identity(s.array, pin, "CAPSULE_ARRAY_IDENTITY");
      same(s.array.shape, pin.shape, "CAPSULE_ARRAY_SHAPE");
      must(s.array.dtype === pin.dtype, "CAPSULE_ARRAY_DTYPE");
      const view = bytes.subarray(pin.offset, pin.offset + pin.bytes);
      hashMatch(view, pin, "CAPSULE_" + pin.name, t);
      const rows = pin.dtype === "int64" ? 1 : pin.shape[0];
      const width = pin.bytes / rows;
      must(Array.isArray(s.row_payload_sha256) && s.row_payload_sha256.length === rows,
           "CAPSULE_ROW_HASH_COUNT");
      for (let r = 0; r < rows; r++)
        hashMatch(view.subarray(r * width, (r + 1) * width),
          {bytes: width, sha256: s.row_payload_sha256[r]}, "CAPSULE_ROW_HASH", t);
      views[pin.name] = view; metadata[pin.name] = s;
    }
    for (let j = 0; j < 3; j++) {
      let value = 0n;
      for (let b = 7; b >= 0; b--) value = (value << 8n) | BigInt(views.row_ids[j * 8 + b]);
      must(value === BigInt([0, 2502, 4797][j]), "CAPSULE_ROW_ID_WORD");
      t.row_id_words_validated++;
    }
    must(Array.isArray(input.constraint_order) && input.constraint_order.length === 44,
         "ORIGINAL_CONSTRAINT_COUNT");
    must(Array.isArray(c.protect_call_ids) && c.protect_call_ids.length === 32 &&
      Array.isArray(c.teacher_call_ids) && c.teacher_call_ids.length === 12 &&
      Array.isArray(c.parent_new32_call_ids) && c.parent_new32_call_ids.length === 32,
      "CAPSULE_CALL_ID_COUNTS");
    for (let j = 0; j < 44; j++) {
      const protect = j < 32, index = protect ? j : j - 32;
      const row = input.constraint_order[j], role = protect ? "kl_protect" : "kl_teacher";
      const call = protect ? 77 + index : 65 + index;
      const list = protect ? c.protect_call_ids : c.teacher_call_ids;
      const meta = metadata[protect ? "protect_hidden" : "teacher_hidden"];
      must(row.role === role && row.index_within_role === index &&
        row.call_id === call && list[index] === call &&
        row.hidden_sha256 === meta.row_payload_sha256[index], "ORIGINAL_CONSTRAINT_ORDER");
    }
    for (let j = 0; j < 32; j++)
      must(c.parent_new32_call_ids[j] === j + 1, "EXPOSED_NEW32_CALL_ORDER");
    must(c.parent_new32_role ===
      "already exposed development/calibration features; never a fresh holdout",
      "EXPOSED_NEW32_ROLE");
    must(Array.isArray(input.wanted_delta_f64) && input.wanted_delta_f64.length === 12 &&
      input.wanted_delta_f64.every(row => Array.isArray(row) && row.length === 3 &&
        row.every(x => typeof x === "string")), "INHERITED_TEACHER_RHS_SHAPE");
    t.capsule_metadata_validated = true;
    return views;
  }

  function check(packet, trace) {
    must(plain(trace) && Object.keys(trace).length === 0, "EMPTY_PLAIN_TRACE_REQUIRED");
    Object.assign(trace, {
      schema: VERSION + ".trace", attempted: 1, returned: 0, validated: 0,
      status: "entered", phase: "input",
      hash_attempted: 0, hash_returned: 0, hash_validated: 0,
      hash_bytes_attempted: 0, hash_bytes_returned: 0,
      json_attempted: 0, json_returned: 0, json_validated: 0,
      base64_attempted: 0, base64_returned: 0, base64_validated: 0,
      base64_bytes_returned: 0, row_id_words_validated: 0,
      f32_attempted: 0, f32_returned: 0, f32_validated: 0,
      f32_by_group: {}, nonzero_subnormal_inputs: 0,
      inherited_residuals_attempted: 0, inherited_residuals_returned: 0,
      inherited_residuals_validated: 0,
      arithmetic: {attempted: 0, admitted: 0, returned: 0, validated: 0, by_kind: {}},
      overflow_comparisons: 0, protection_comparisons: 0, maximum_comparisons: 0,
      oldY_numeric_decodes: 0, residual_dot_recomputations: 0, rne_calls: 0,
      solver_calls: 0, model_calls: 0, npz_decodes: 0, file_reads: 0,
      cpu_seconds: null, peak_rss_bytes: null
    });
    try {
      must(plain(packet), "PACKET_OBJECT");
      const keys = ["affine_input_json", "candidate_base64", "diagnostics_json",
        "storage_outer_json", "storage_receipt_json"];
      same(Object.keys(packet).sort(), keys, "PACKET_KEYS");
      let characters = 0;
      for (const key of keys) {
        must(typeof packet[key] === "string", "PACKET_STRING_FIELDS");
        characters += packet[key].length;
      }
      must(characters <= LIMITS.inputCharacters, "TOTAL_INPUT_CHARACTER_CAP");
      const input = boundJSON(packet.affine_input_json, PINS.files.affine_input, "AFFINE", trace);
      const diagnostic = boundJSON(packet.diagnostics_json, PINS.files.diagnostics, "DIAGNOSTICS", trace);
      const receipt = boundJSON(packet.storage_receipt_json, PINS.files.storage_receipt, "RECEIPT", trace);
      const outer = boundJSON(packet.storage_outer_json, PINS.files.storage_outer, "OUTER", trace);
      bindSources(input, diagnostic, receipt, outer, trace);
      const views = capsuleViews(input, trace);
      const candidateBytes = decode64(packet.candidate_base64, 1536, "CANDIDATE", trace);
      hashMatch(candidateBytes, PINS.files.candidate, "CANDIDATE", trace);
      trace.phase = "finite_f32_and_inherited_residuals";
      const parent = f32Rows(views.original_rows, 3, "parent_rows", trace);
      const candidate = f32Rows(candidateBytes, 3, "joint76_candidate_rows", trace);
      const oldProtect = f32Rows(views.protect_hidden, 32, "old32_fit_hidden", trace);
      const teacher = f32Rows(views.teacher_hidden, 12, "teacher12_hidden", trace);
      const newProtect = f32Rows(views.parent_new32_hidden, 32, "exposed32_calibration_hidden", trace);
      const hidden = oldProtect.concat(teacher, newProtect);
      const rawR = diagnostic.all_228_residual_numerators;
      must(Array.isArray(rawR) && rawR.length === 3 &&
        rawR.every(row => Array.isArray(row) && row.length === 76), "RESIDUAL_MATRIX_SHAPE");
      const R = rawR.map(row => row.map(s => residual(s, trace)));
      must(trace.f32_validated === 10496 && trace.inherited_residuals_validated === 228,
           "FINITE_DECODE_COMPLETION");
      trace.phase = "conditional_absolute_product_bounds";
      const coefficient = arith(trace, "constant_multiply", () => 255n * 131072n);
      const C1 = arith(trace, "constant_shift", () => coefficient << 172n);
      const C2 = arith(trace, "constant_multiply", () => 2n * C1);
      const denominator = arith(trace, "constant_shift", () => 131071n << 298n);
      const overflowRHS = arith(trace, "constant_shift", () => 131071n << 425n);
      const SP = [], SC = [], N = [], safeP = [], safeC = [], protection = [];
      let maxProtect = 0n, maxTeacher = 0n, protectedPass = 0;
      let allOverflow = true;
      for (let row = 0; row < 3; row++) {
        const spRow = [], scRow = [], nRow = [], pSafeRow = [], cSafeRow = [], protectRow = [];
        for (let col = 0; col < 76; col++) {
          let sp = 0n, sc = 0n;
          for (let j = 0; j < 128; j++) {
            const pp = arith(trace, "absolute_product", () => abs(parent[row][j]) * abs(hidden[col][j]));
            sp = arith(trace, "absolute_sum", () => sp + pp);
            const pc = arith(trace, "absolute_product", () => abs(candidate[row][j]) * abs(hidden[col][j]));
            sc = arith(trace, "absolute_sum", () => sc + pc);
          }
          const pScaled = arith(trace, "overflow_scale", () => 131072n * sp);
          const pLHS = arith(trace, "overflow_add", () => pScaled + C1);
          const cScaled = arith(trace, "overflow_scale", () => 131072n * sc);
          const cLHS = arith(trace, "overflow_add", () => cScaled + C1);
          const pSafe = pLHS < overflowRHS, cSafe = cLHS < overflowRHS;
          trace.overflow_comparisons += 2;
          if (!pSafe || !cSafe) allOverflow = false;
          let numerator = arith(trace, "residual_weight", () => 131071n * abs(R[row][col]));
          numerator = arith(trace, "bound_add", () => numerator + sp);
          numerator = arith(trace, "bound_add", () => numerator + sc);
          numerator = arith(trace, "bound_add", () => numerator + C2);
          const isProtect = col < 32 || col >= 44;
          if (isProtect) {
            const lhs = arith(trace, "protection_threshold", () => 5000n * numerator);
            const pass = lhs <= denominator;
            trace.protection_comparisons++;
            protectRow.push(pass);
            if (pass) protectedPass++;
            if (numerator > maxProtect) maxProtect = numerator;
          } else if (numerator > maxTeacher) maxTeacher = numerator;
          trace.maximum_comparisons++;
          spRow.push(hx(sp)); scRow.push(hx(sc)); nRow.push(hx(numerator));
          pSafeRow.push(pSafe); cSafeRow.push(cSafe);
        }
        SP.push(spRow); SC.push(scRow); N.push(nRow);
        safeP.push(pSafeRow); safeC.push(cSafeRow); protection.push(protectRow);
      }

      must(trace.arithmetic.by_kind.absolute_product === 58368 &&
        trace.arithmetic.by_kind.absolute_sum === 58368 &&
        trace.arithmetic.attempted === 118757 &&
        trace.arithmetic.returned === 118757 && trace.arithmetic.validated === 118757 &&
        trace.overflow_comparisons === 456 && trace.protection_comparisons === 192 &&
        trace.maximum_comparisons === 228, "FIXED_WORK_COMPLETION");
      const noDAZInputLoss = trace.nonzero_subnormal_inputs === 0;
      const numericalProtection = protectedPass === 192;
      const reasons = [];
      if (!noDAZInputLoss) reasons.push("ORIGINAL_NONZERO_SUBNORMAL_INPUTS");
      if (!allOverflow) reasons.push("JOINT_NO_OVERFLOW_SUFFICIENT_GUARD_FAILED");
      if (!numericalProtection) reasons.push("PROTECTION_SUFFICIENT_BOUND_EXCEEDS_1_OVER_5000");
      const result = {
        schema: VERSION + ".result",
        status: reasons.length === 0 ? "conditional_sufficient_bounds_established" : "not_established",
        sufficient_gate_reasons: reasons,
        source_commit: COMMIT,
        input_identities: JSON.parse(JSON.stringify(PINS.files)),
        head_row_ids: [0, 2502, 4797],
        shape: [3, 76], feature_dimension: 128,
        column_order: "old protect32, original teacher12, exposed parent32",
        protection_matrix_order: "old protect32 followed by exposed parent32",
        data_role: "all 64 protection features are already exposed development/calibration; not fresh holdout",
        inherited_residual_unit_power: -298,
        inherited_residual_source: "fixed STORAGE_DIAGNOSTICS.private.json; not recomputed",
        inherited_teacher_rhs_source: "fixed AFFINE_INPUT_V1.json wanted_delta_f64; no new numeric conversion",
        inherited_lineage_scope: "fixed prior input/diagnostic/receipt/terminal identities; no new ideal-solver audit",
        product_sum_unit_power: -298,
        numerator_encoding: "canonical nonnegative lower-case hexadecimal, no 0x prefix",
        all_increment_error_denominator: {odd_integer: "131071", power_of_two: 298},
        single_dot_underflow_numerator: hx(C1),
        two_dot_underflow_numerator: hx(C2),
        parent_abs_product_sums: SP,
        candidate_abs_product_sums: SC,
        all_increment_error_numerators: N,
        parent_no_overflow_sufficient: safeP,
        candidate_no_overflow_sufficient: safeC,
        no_overflow_sufficient_all_456: allOverflow,
        original_nonzero_subnormal_count: trace.nonzero_subnormal_inputs,
        daz_original_input_gate: noDAZInputLoss,
        protection_bound_pass_matrix: protection,
        protection_bound_pass_count: protectedPass,
        protection_bound_total: 192,
        protection_threshold: {numerator: "1", denominator: "5000"},
        maximum_protection_error_numerator: hx(maxProtect),
        maximum_teacher_increment_error_numerator: hx(maxTeacher),
        teacher_increment_bounds: {matrix: "all_increment_error_numerators", columns_start: 32, columns_end_exclusive: 44, entries: 36},
        required_external_contract: {
          same_finite_binary32_hidden_for_parent_and_candidate: true,
          exact_same_fixed_parent_and_candidate_words: true,
          full_precision_binary32_round_to_nearest: true,
          expression_is_one_use_product_binary_sum_tree_with_optional_fma: true,
          no_extra_arithmetic_scaling_quantization_or_tf32: true,
          original_inputs_no_nonzero_subnormal_for_daz: true,
          optional_gradual_underflow_or_output_ftz: true,
          finite_logits_compared_as_exact_stored_real_values: true,
          no_bias_in_the_contracted_dot: true
        },
        external_contract_verified_here: false,
        torch_kernel_qualified: false,
        model_calls: 0, solver_calls: 0, rne_calls: 0, residual_dot_recomputations: 0,
        body_or_hidden_equality_proven: false,
        outside_logits_unchanged_proven: false,
        teacher_margin_or_argmax_proven: false,
        eos_or_generation_proven: false,
        native_protection_verified: false,
        scientific_scope: "conditional head-only roundoff inequalities; not native model acceptance"
      };
      trace.phase = "output";
      trace.status = "returned"; trace.returned = 1; trace.validated = 1;
      const envelope = {result, trace};
      const wire = JSON.stringify(envelope);
      must(utf8(wire).length <= LIMITS.outputBytes, "OUTPUT_BYTE_CAP");
      return envelope;
    } catch (error) {
      trace.returned = 0; trace.validated = 0; trace.status = "failed";
      trace.error = {
        name: String(error && error.name || "Error").slice(0, 80),
        code: String(error && error.code || error && error.name || "Error").slice(0, 120)
      };
      throw error;
    }
  }
  return Object.freeze({version: VERSION, limits: LIMITS, check});
}
