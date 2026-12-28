function runQ56ExactReference() {
  "use strict";
  const cap = Object.freeze({ wall_ms: 3000, raw_operations: 100000,
    raw_bits: 256, recorded_checks: 2000, product_rows: 319,
    interval_rows: 42, output_ascii_bytes: 1048576 });
  const begun = Date.now(), B = 1n << 32n, MASK = B - 1n;
  const WORD = 1n << 64n, U = WORD - 1n, SIGN = 1n << 63n;
  const WHOLE = 1n << 128n, SEED = 1n << 48n, Q32 = 1n << 32n;
  const Q24 = 1n << 24n, POINT = 8n * Q24;
  const stats = { raw_operations: 0, max_raw_bits: 0, max_checked_u64: 0n };
  const out = { schema: "hepta.q56.exact-scalar-reference.v1", status: "started",
    H: 0, Core_VM: 0, solver: 0, emit: 0, native: 0, model: 0, old_entries: 0,
    caps: cap, checks: [], products: [], intervals: [], first_error: null,
    negative_witnesses: { omitted_a_sign: 0, omitted_b_sign: 0,
      naive_combined_middle_overflows: 0 } };
  function time() { if (Date.now() - begun > cap.wall_ms) throw Error("budget:wall"); }
  function bits(x) { return (x < 0n ? -x : x).toString(2).length; }
  function wide(x) {
    time();
    if (typeof x !== "bigint") throw Error("integer:type");
    stats.raw_operations += 1;
    if (stats.raw_operations > cap.raw_operations) throw Error("budget:raw_operations");
    const n = bits(x); stats.max_raw_bits = Math.max(stats.max_raw_bits, n);
    if (n > cap.raw_bits) throw Error("budget:raw_bits");
    return x;
  }
  function word(x) {
    wide(x);
    if (x < 0n || x > U) throw Error("u64:range");
    if (x > stats.max_checked_u64) stats.max_checked_u64 = x;
    return x;
  }
  function add(x, y) { word(x); word(y); return word(x + y); }
  function sub(x, y) { word(x); word(y); return word(x - y); }
  function mul(x, y) { word(x); word(y); return word(x * y); }
  function shr(x, n) {
    word(x); word(n); if (n >= 64n) throw Error("shift:range");
    return word(x >> n);
  }
  function shl(x, n) {
    word(x); word(n); if (n >= 64n) throw Error("shift:range");
    return word(x << n);
  }
  function wrapSub(x, y) {
    word(x); word(y);
    return x >= y ? sub(x, y) : add(add(sub(U, y), x), 1n);
  }
  function parseWord(text) {
    if (typeof text !== "string" || !/^(0|[1-9][0-9]{0,19})$/.test(text)) throw Error("wire:u64");
    const x = BigInt(text);
    if (x > U) throw Error("wire:u64");
    return word(x);
  }
  function signed64(x) { word(x); return wide(x < SIGN ? x : x - WORD); }
  function bits64(x) {
    wide(x);
    if (x < -SIGN || x >= SIGN) throw Error("signed64:range");
    return word(x >= 0n ? x : x + WORD);
  }
  function decode128(lo, hi) {
    word(lo); word(hi);
    const x = wide(lo + hi * WORD);
    return wide(hi < SIGN ? x : x - WHOLE);
  }
  function oracle(a, b) {
    // Independent full signed multiplication, never used by the u64 model.
    const product = wide(signed64(a) * signed64(b));
    const encoded = wide(product < 0n ? product + WHOLE : product);
    return { product, lo: word(encoded & U), hi: word(encoded >> 64n),
      unsigned_hi: word(wide(a * b) >> 64n) };
  }
  function model(a, b) {
    word(a); word(b);
    const a0 = word(a & MASK), a1 = shr(a, 32n);
    const b0 = word(b & MASK), b1 = shr(b, 32n);
    const p00 = mul(a0, b0), carry00 = shr(p00, 32n);
    const p10 = mul(a1, b0), t10 = add(p10, carry00);
    const middle10 = word(t10 & MASK);
    const p01 = mul(a0, b1), t01 = add(p01, middle10);
    const middle01 = word(t01 & MASK);
    const low_high = shl(middle01, 32n), low_low = word(p00 & MASK);
    const lo = word(low_high | low_low);
    const carry10 = shr(t10, 32n), carry01 = shr(t01, 32n);
    const p11 = mul(a1, b1), high_partial = add(p11, carry10);
    const high_unsigned = add(high_partial, carry01);
    const a_correction = shr(a, 63n) !== 0n ? b : 0n;
    const b_correction = shr(b, 63n) !== 0n ? a : 0n;
    const high_corrected_a = wrapSub(high_unsigned, a_correction);
    const hi = wrapSub(high_corrected_a, b_correction);
    const trace = { a0, a1, b0, b1, p00, carry00, p10, t10, middle10,
      p01, t01, middle01, low_high, low_low, lo, carry10, carry01,
      p11, high_partial, high_unsigned, a_correction, b_correction,
      high_corrected_a, hi };
    return { lo, hi, high_unsigned, trace };
  }
  function check(id, passed) {
    time();
    if (out.checks.length >= cap.recorded_checks) throw Error("budget:checks");
    out.checks.push({ id, passed: !!passed });
    if (!passed) throw Error("assertion:" + id);
  }
  function rejected(id, action, code) {
    let ok = false;
    try { action(); } catch (e) { if (e.message !== code) throw e; ok = true; }
    check(id, ok);
  }
  function affine(lo, hi, point) {
    if (typeof lo !== "bigint" || typeof hi !== "bigint" || typeof point !== "bigint"
      || lo < -SEED || hi > SEED || lo > hi || point <= -POINT || point >= POINT) {
      throw Error("affine:domain");
    }
  }
  const byInput = new Map();
  function record(aText, bText, group) {
    time();
    if (out.products.length >= cap.product_rows) throw Error("budget:products");
    const id = group + ":" + out.products.length;
    const row = { id, group, a_bits: aText, b_bits: bText, complete: false };
    out.products.push(row);
    const a = parseWord(aText), b = parseWord(bText), got = model(a, b), want = oracle(a, b);
    row.lo = got.lo.toString(); row.hi = got.hi.toString();
    row.expected_lo = want.lo.toString(); row.expected_hi = want.hi.toString();
    row.expected_signed_product = want.product.toString();
    row.trace = Object.fromEntries(Object.entries(got.trace).map(([k, v]) => [k, v.toString()]));
    check(id + ":lo", got.lo === want.lo);
    check(id + ":hi", got.hi === want.hi);
    check(id + ":signed128", decode128(got.lo, got.hi) === want.product);
    check(id + ":unsigned_high", got.high_unsigned === want.unsigned_hi);
    check(id + ":all_checked_words", Object.values(got.trace).every(x => x >= 0n && x <= U));
    const withoutA = wrapSub(got.high_unsigned, b >= SIGN ? a : 0n);
    const withoutB = wrapSub(got.high_unsigned, a >= SIGN ? b : 0n);
    if (withoutA !== want.hi) out.negative_witnesses.omitted_a_sign += 1;
    if (withoutB !== want.hi) out.negative_witnesses.omitted_b_sign += 1;
    const naive = wide((a >> 32n) * (b & MASK) + (a & MASK) * (b >> 32n)
      + ((a & MASK) * (b & MASK) >> 32n));
    if (naive > U) out.negative_witnesses.naive_combined_middle_overflows += 1;
    row.complete = true;
    byInput.set(aText + ":" + bText, { got, want });
  }
  try {
    const words = [
      "0", "1", "2", "3", "65535", "65536",
      "4294967295", "4294967296", "4294967297",
      "9223372036854775807", "9223372036854775808", "9223372036854775809",
      "18446744069414584320", "18446744073709551613",
      "18446744073709551614", "18446744073709551615"
    ];
    for (const a of words) for (const b of words) record(a, b, "full-i64-bits");
    const seeds = [-SEED, -SEED + 1n, -Q32, -1n, 0n, 1n, Q32, SEED - 1n, SEED];
    const points = [-POINT + 1n, -Q24, -1n, 0n, 1n, Q24, POINT - 1n];
    for (const s of seeds) for (const point of points) {
      affine(s, s, point);
      record(bits64(s).toString(), bits64(point).toString(), "original-Q32-Q24-domain");
    }
    const intervals = [
      [-SEED, SEED], [-1n, 1n], [0n, 0n], [SEED, SEED], [-SEED, -SEED], [-Q32, Q32]
    ];
    for (let i = 0; i < intervals.length; i++) {
      for (let j = 0; j < points.length; j++) {
        time();
        if (out.intervals.length >= cap.interval_rows) throw Error("budget:intervals");
        const [lower, upper] = intervals[i], point = points[j];
        affine(lower, upper, point);
        const id = "interval:" + i + ":" + j;
        const row = { id, lower: lower.toString(), upper: upper.toString(),
          point: point.toString(), complete: false };
        out.intervals.push(row);
        const l = byInput.get(bits64(lower).toString() + ":" + bits64(point).toString());
        const h = byInput.get(bits64(upper).toString() + ":" + bits64(point).toString());
        if (!l || !h) throw Error("fixed_interval_join");
        const left = decode128(l.got.lo, l.got.hi), right = decode128(h.got.lo, h.got.hi);
        const gotLower = left < right ? left : right, gotUpper = left > right ? left : right;
        const wantLeft = wide(lower * point), wantRight = wide(upper * point);
        const expectedLower = wantLeft < wantRight ? wantLeft : wantRight;
        const expectedUpper = wantLeft > wantRight ? wantLeft : wantRight;
        row.q56_lower_numerator = gotLower.toString();
        row.q56_upper_numerator = gotUpper.toString();
        check(id + ":lower", gotLower === expectedLower);
        check(id + ":upper", gotUpper === expectedUpper);
        check(id + ":ordered", gotLower <= gotUpper);
        row.complete = true;
      }
    }
    const badWords = [null, 0, "", "00", "-1", "+1", "18446744073709551616", " 1"];
    for (let i = 0; i < badWords.length; i++) {
      rejected("wire-reject:" + i, () => parseWord(badWords[i]), "wire:u64");
    }
    const badAffine = [
      [-SEED - 1n, 0n, 0n], [0n, SEED + 1n, 0n], [1n, 0n, 0n],
      [0n, 0n, POINT], [0n, 0n, -POINT]
    ];
    for (let i = 0; i < badAffine.length; i++) {
      rejected("affine-reject:" + i, () => affine(...badAffine[i]), "affine:domain");
    }
    check("mutation:omit-a-sign", out.negative_witnesses.omitted_a_sign > 0);
    check("mutation:omit-b-sign", out.negative_witnesses.omitted_b_sign > 0);
    check("mutation:naive-middle-overflow", out.negative_witnesses.naive_combined_middle_overflows > 0);
    if (out.products.length !== 319 || out.intervals.length !== 42 || out.checks.length !== 1737) {
      throw Error("fixed_layout");
    }
    out.status = "passed";
  } catch (error) {
    out.status = "failed";
    out.first_error = { name: String(error.name).slice(0, 80), message: String(error.message).slice(0, 512) };
  }
  out.stats = { ...stats, max_checked_u64: stats.max_checked_u64.toString() };
  out.elapsed_ms = Date.now() - begun;
  out.passed = out.status === "passed";
  out.actual_recorded_checks = out.checks.length;
  out.complete_products = out.products.filter(x => x.complete).length;
  out.complete_intervals = out.intervals.filter(x => x.complete).length;
  // The fixed ASCII layout has a separate conservative byte bound in the contract.
  const bytes = JSON.stringify(out).length;
  out.serialized_bytes_before_count = bytes;
  if (bytes > cap.output_ascii_bytes - 1024) {
    out.status = "failed"; out.passed = false;
    out.first_error = out.first_error || { name: "Error", message: "budget:output" };
  }
  return out;
}


// Proposed one-shot reference entry: source-only until Root reviews this cell.
const referenceKey = "q56_exact_scalar_reference_v1/46174c7e8d7532f2f1e136a2d6db46208f579d9277a31944f20706afd28ceeba/";
if (load(referenceKey + "RUN_STARTED") !== undefined) throw Error("reference_already_started");
store(referenceKey + "RUN_STARTED", { schema: "hepta.q56.exact-start.v1",
  started_unix_ms: Date.now(), body: {"bytes":10578,"sha256":"46174c7e8d7532f2f1e136a2d6db46208f579d9277a31944f20706afd28ceeba"}, core: {"bytes":16250,"sha256":"4a376f53c44dc715792b4c7624606d14f46af5b16cf382be45cccab17bc8dd21"},
  expected_products: 319, expected_intervals: 42, expected_recorded_checks: 1737,
  H: 0, emit: 0, native: 0, Core_VM: 0, old_entries: 0 });
let referenceResult;
try { referenceResult = runQ56ExactReference(); }
catch (error) { referenceResult = { schema: "hepta.q56.exact-unhandled.v1", passed: false,
  first_error: { name: String(error.name).slice(0, 80), message: String(error.message).slice(0, 512) } }; }
store(referenceKey + "RESULT", referenceResult);
text(referenceResult);
